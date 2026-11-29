# Ngăn rò rỉ tài liệu, truy vấn và metadata qua nhật ký hoặc bộ nhớ đệm

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, ứng dụng Spring AI tạo embedding, lưu vector và tìm kiếm dữ liệu theo mức tương đồng ngữ nghĩa thông qua **EmbeddingModel** và **VectorStore**. Quá trình này bao gồm xử lý tài liệu, chia chunk, gắn metadata và filter, tích hợp PGvector, đánh giá chất lượng truy xuất và tối ưu chi phí tìm kiếm. Những thành phần đó cũng tạo ra nhiều bản sao của dữ liệu trong quá trình vận hành: truy vấn được ghi vào log, tài liệu xuất hiện trong trace, metadata đi vào câu lệnh SQL, hoặc kết quả tìm kiếm được lưu trong cache.

Một hệ thống RAG có thể phân quyền đúng ở VectorStore nhưng vẫn làm lộ dữ liệu qua một kênh phụ. Ví dụ, người vận hành có quyền đọc log có thể nhìn thấy nội dung tài liệu nội bộ; một cache dùng chung có thể trả kết quả của tenant A cho tenant B; hoặc một trace lỗi chứa nguyên văn câu hỏi có thông tin cá nhân. Vì vậy, bảo vệ dữ liệu phải bao phủ cả đường đi của dữ liệu và các bản sao được tạo ra khi ghi log, theo dõi, xử lý lỗi và tăng tốc truy vấn.

## 1. Xác định dữ liệu cần bảo vệ

Trong hệ thống embedding và tìm kiếm vector, dữ liệu nhạy cảm không chỉ là văn bản gốc. Cần xem xét ít nhất các nhóm sau:

| Nhóm dữ liệu | Ví dụ | Rủi ro khi bị lộ |
| --- | --- | --- |
| Nội dung tài liệu | Hợp đồng, hồ sơ khách hàng, tài liệu kỹ thuật nội bộ, nội dung từng chunk | Người không có quyền có thể đọc thông tin bí mật hoặc dữ liệu cá nhân |
| Truy vấn | Câu hỏi của người dùng, từ khóa tìm kiếm, câu hỏi chứa mã hồ sơ hoặc thông tin định danh | Có thể tiết lộ nhu cầu, danh tính, sự cố hoặc thông tin mà người dùng đang tra cứu |
| Metadata | tenant ID, user ID, đường dẫn nguồn, tên tệp, nhãn phân loại, ACL, mã hồ sơ | Làm lộ cấu trúc tổ chức, quan hệ truy cập, nguồn dữ liệu hoặc định danh |
| Embedding vector | Vector của tài liệu hoặc truy vấn | Không phải dữ liệu vô hại; vẫn có thể mang thông tin ngữ nghĩa và cần được bảo vệ tương xứng với dữ liệu nguồn |
| Thông tin xác thực | API key, access token, credential kết nối database | Có thể cho phép truy cập trực tiếp vào model provider, cache hoặc VectorStore |
| Dữ liệu vận hành | Filter expression, câu lệnh SQL, exception, request/response body | Có thể vô tình chứa lại nội dung hoặc metadata nhạy cảm |

Hãy phân loại dữ liệu trước khi quyết định trường nào được ghi log hoặc lưu cache. Một trường không chứa nội dung tài liệu vẫn có thể nhạy cảm: tên tệp có thể tiết lộ một vụ việc, đường dẫn có thể lộ tên khách hàng, còn metadata ACL có thể cho biết ai được phép xem tài liệu.

Nguyên tắc thực tế là **mặc định không ghi nội dung và chỉ cho phép một danh sách trường đã được duyệt**. Nếu một trường không có mục đích vận hành rõ ràng, không đưa trường đó vào log hoặc cache.

## 2. Theo dấu các điểm có thể làm lộ dữ liệu

Luồng truy xuất thường bắt đầu từ câu hỏi, tạo embedding, tìm kiếm VectorStore, lấy các Document phù hợp, kiểm tra quyền rồi đưa nội dung cần thiết vào bước tạo câu trả lời. Mỗi bước có thể tạo thêm một bản sao:

1. **Ứng dụng và middleware HTTP:** access log, request logging, bộ lọc ghi body hoặc log tham số có thể ghi nguyên văn câu hỏi.
2. **EmbeddingModel và model provider:** instrumentation hoặc log debug của HTTP client có thể ghi payload gửi đi và phản hồi nhận về.
3. **VectorStore và cơ sở dữ liệu:** filter expression, tham số truy vấn, SQL log hoặc công cụ theo dõi JDBC có thể chứa tenant ID, mã tài liệu và nội dung truy vấn.
4. **Đối tượng Document:** nội dung, metadata và các trường định danh có thể bị ghi ra khi log trực tiếp đối tượng hoặc gọi phương thức chuyển đối tượng thành chuỗi.
5. **Tracing và APM:** span attribute, baggage, exception detail và bản ghi sự kiện có thể được chuyển đến một hệ thống quan sát có nhóm người dùng khác với hệ thống dữ liệu chính.
6. **Cache:** query cache, result cache, embedding cache hoặc cache HTTP có thể lưu câu hỏi, vector, metadata và nội dung tài liệu.
7. **Xử lý lỗi và hỗ trợ:** stack trace, báo cáo lỗi, bản dump hoặc ảnh chụp màn hình có thể giữ lại dữ liệu đã xuất hiện trong bộ nhớ.

Không nên chỉ kiểm tra câu lệnh log do nhóm phát triển viết. Cần rà soát cả cấu hình logging của Spring Boot, HTTP client, JDBC, thư viện quan sát, agent APM, proxy và dịch vụ log tập trung. Một cấu hình debug bật trong môi trường production có thể làm lộ payload dù mã nghiệp vụ không chủ động ghi payload.

## 3. Thiết kế log theo danh sách cho phép

Log phục vụ vận hành nên trả lời được các câu hỏi như: yêu cầu nào đã chạy, tenant nào thực hiện, có bao nhiêu kết quả, thời gian xử lý bao lâu và thao tác thành công hay thất bại. Những thông tin này thường đủ để chẩn đoán hiệu năng mà không cần lưu câu hỏi hoặc nội dung tài liệu.

Một sự kiện truy xuất an toàn có thể gồm:

- request ID hoặc trace ID ngẫu nhiên để liên kết các bước trong cùng một yêu cầu;
- mã tenant đã được giả danh hóa nếu cần phân tích theo tenant;
- tên thao tác, trạng thái và mã lỗi đã chuẩn hóa;
- số lượng kết quả, thời gian xử lý và phiên bản pipeline;
- mã tham chiếu tài liệu dạng opaque ID nếu thực sự cần điều tra một tài liệu cụ thể.

Ví dụ sau chỉ ghi metadata vận hành đã chọn:

~~~java
long startedAt = System.nanoTime();
String outcome = "SUCCESS";
int resultCount = 0;

try {
    List<Document> documents = vectorStore.similaritySearch(searchRequest);
    resultCount = documents.size();
    // Tiếp tục kiểm tra quyền và xử lý kết quả trong luồng nghiệp vụ.
} catch (RuntimeException ex) {
    outcome = "FAILED";
    throw ex;
} finally {
    long elapsedMs = (System.nanoTime() - startedAt) / 1_000_000;
    log.info(
        "vector_search requestId={} tenantTag={} resultCount={} elapsedMs={} outcome={}",
        requestId,
        tenantTag,
        resultCount,
        elapsedMs,
        outcome
    );
}
~~~

Trong ví dụ, **tenantTag** phải được tạo từ một cơ chế giả danh hóa có khóa và được quản lý riêng. Không đặt câu hỏi, nội dung Document, metadata map, filter expression hoặc toàn bộ SearchRequest vào câu log. Cũng không nên log trực tiếp đối tượng Document vì cách chuyển đối tượng thành chuỗi có thể bao gồm nội dung và metadata.

### Giả danh hóa mã định danh

Nếu cần nhóm số liệu theo tenant hoặc người dùng, có thể tạo một mã đại diện bằng HMAC thay vì ghi định danh gốc. HMAC dùng khóa bí mật giúp hạn chế việc dò ngược bằng cách thử các giá trị phổ biến như email hoặc mã tenant. Khóa phải được lưu trong secret manager, tách khỏi log và có kế hoạch xoay vòng.

~~~java
static String hmacTag(String value, SecretKey key)
        throws GeneralSecurityException {
    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(key);
    byte[] digest = mac.doFinal(value.getBytes(StandardCharsets.UTF_8));
    return HexFormat.of().formatHex(digest, 0, 12);
}
~~~

Mã HMAC vẫn là dữ liệu có thể liên kết các sự kiện với nhau, vì vậy cần giới hạn người có quyền đọc log và thời gian lưu. Không dùng hash không khóa cho dữ liệu có miền giá trị nhỏ: kẻ đọc log có thể tạo bảng tra trước để suy ra giá trị ban đầu. Không đưa khóa HMAC vào cấu hình log hoặc source code.

### Làm sạch dữ liệu trước khi ghi log

Ưu tiên thiết kế log allowlist ở nơi tạo sự kiện. Redaction là lớp bảo vệ bổ sung cho các trường hợp không thể kiểm soát hoàn toàn, chẳng hạn exception từ thư viện bên thứ ba.

- Không bật ghi request/response body cho endpoint truy vấn tài liệu trong production.
- Không ghi Authorization header, cookie, API key, token hoặc credential.
- Không ghi nguyên văn exception message nếu thư viện có thể đưa query, URL, tham số hoặc payload vào thông báo lỗi.
- Chuẩn hóa exception thành mã lỗi nội bộ và request ID; lưu stack trace đầy đủ trong hệ thống giới hạn quyền khi thật sự cần.
- Nếu buộc phải giữ một phần dữ liệu để điều tra, chỉ giữ phần tối thiểu, che dữ liệu theo quy tắc đã kiểm thử và áp dụng thời hạn lưu ngắn.
- Kiểm tra cả log debug, trace attribute, baggage và dữ liệu đính kèm trong báo cáo lỗi.

Regex che email hoặc số điện thoại không thể thay thế allowlist. Dữ liệu bí mật có thể xuất hiện dưới dạng mã nội bộ, tên dự án, URL có token hoặc nội dung tự do mà regex không nhận diện được.

## 4. Quản lý metadata trong quá trình truy xuất

Metadata có hai mục đích khác nhau. Metadata phục vụ bảo mật và truy xuất được lưu cùng tài liệu để lọc theo tenant, phân loại, nguồn hoặc quyền truy cập. Metadata phục vụ quan sát chỉ chứa những trường đã được duyệt để thống kê và chẩn đoán. Không nên sao chép toàn bộ metadata của Document sang log.

Ví dụ, VectorStore có thể cần giữ tenant ID, document ID, classification và thông tin ACL để thực thi filter. Những trường đó vẫn cần được bảo vệ trong database. Khi tạo log, ứng dụng chỉ xuất một tập con như loại tài liệu tổng quát, phiên bản pipeline và số lượng chunk; tenant ID có thể được thay bằng HMAC tag. Việc ẩn metadata trong log không có nghĩa là được bỏ metadata kiểm soát truy cập khỏi dữ liệu lưu trữ.

Một cách tiếp cận là tạo projection riêng cho telemetry:

~~~java
private static final Set<String> LOGGABLE_METADATA =
        Set.of("document_type", "language", "pipeline_version");

static Map<String, Object> metadataForTelemetry(
        Map<String, Object> metadata) {
    Map<String, Object> safe = new LinkedHashMap<>();
    for (String key : LOGGABLE_METADATA) {
        Object value = metadata.get(key);
        if (value instanceof String || value instanceof Number
                || value instanceof Boolean) {
            safe.put(key, value);
        }
    }
    return Map.copyOf(safe);
}
~~~

Danh sách trên chỉ là ví dụ; mỗi hệ thống phải phê duyệt trường dựa trên phân loại dữ liệu thực tế. Ngay cả document_type hoặc language cũng có thể nhạy cảm trong một số miền nghiệp vụ. Không cho phép client tự gửi tên trường để ứng dụng log tùy ý.

Với filter của VectorStore, tenant và quyền truy cập phải được lấy từ principal đã xác thực ở phía server. Không tin tenant ID hoặc filter ACL do client gửi lên. Không ghi nguyên văn filter expression nếu nó chứa định danh, và tránh bật log tham số SQL ở production khi tham số có thể mang dữ liệu nhạy cảm.

## 5. Bảo vệ cache khỏi truy cập chéo tenant

Cache tăng tốc truy vấn lặp lại nhưng có thể phá vỡ ranh giới bảo mật nếu khóa cache thiếu thông tin phân vùng. Ví dụ, nếu cache chỉ dùng câu hỏi làm key, hai tenant cùng hỏi “chính sách hoàn tiền là gì?” có thể nhận cùng một kết quả dù mỗi tenant có bộ tài liệu khác nhau.

Khóa cache cho kết quả truy xuất cần phản ánh mọi yếu tố làm thay đổi tập kết quả hoặc quyền xem:

- tenant hoặc namespace dữ liệu;
- người dùng hoặc phạm vi quyền nếu kết quả được lọc theo từng người;
- query và filter đã chuẩn hóa theo một quy tắc ổn định;
- collection hoặc index được tìm kiếm;
- topK, ngưỡng tương đồng và các tham số ảnh hưởng đến kết quả;
- phiên bản embedding/model hoặc pipeline khi thay đổi có thể làm kết quả khác;
- phiên bản chính sách hoặc ACL revision để cache cũ không tồn tại sau khi quyền thay đổi.

Không đưa query thô vào tên key nếu key có thể quan sát trong Redis, dashboard hoặc log của cache. Có thể tạo key bằng HMAC từ một biểu diễn canonical của các thành phần:

~~~java
String material = canonicalize(
    tenantId,
    principalScope,
    collection,
    query,
    filterFingerprint,
    topK,
    similarityThreshold,
    modelVersion,
    aclRevision
);

String cacheKey = hmacTag(material, cacheKeySecret);
~~~

Hàm **canonicalize** cần có định dạng không nhập nhằng: cùng một đầu vào tạo cùng một biểu diễn, các trường được phân tách hoặc mã hóa rõ ràng, và thứ tự filter được xử lý nhất quán. Ví dụ trên minh họa thành phần cần đưa vào key; trong ứng dụng thật, kiểu dữ liệu và cách tuần tự hóa phải được định nghĩa rõ. Dùng khóa HMAC riêng cho cache, không tái sử dụng khóa giả danh hóa log.

### Kiểm tra quyền ở cả cache hit

Cache key có tenant hoặc user scope là một lớp cô lập quan trọng, nhưng không nên là cơ chế phân quyền duy nhất. Quyền có thể bị thu hồi trong khi cache vẫn còn hiệu lực. Vì vậy:

1. Xác thực principal và xác định tenant ở server trước khi tra cache.
2. Tạo key từ phạm vi quyền hiện hành, filter, phiên bản ACL và tham số tìm kiếm.
3. Khi cache hit, kiểm tra lại quyền đối với tài liệu trước khi trả nội dung cho caller.
4. Khi quyền thay đổi, tăng ACL revision hoặc xóa các entry liên quan.
5. Nếu cache lưu nội dung tài liệu, áp dụng TTL ngắn và mã hóa phù hợp; cân nhắc chỉ cache ID kết quả rồi tải lại nội dung qua đường truy xuất có kiểm tra quyền.

Không đặt annotation cache bao quanh một phương thức mà phần thân phương thức mới thực hiện xác thực hoặc kiểm tra ACL, vì cache hit có thể trả kết quả mà không chạy phần thân đó. Hãy đặt kiểm tra xác thực và phạm vi quyền ở lớp bao ngoài trước khi truy cập cache; sau đó vẫn xác minh quyền tài liệu trước khi trả dữ liệu.

### TTL, invalidation và nội dung cache

TTL cần dựa trên độ nhạy cảm, tần suất thay đổi tài liệu và yêu cầu thu hồi quyền. TTL dài làm tăng thời gian một kết quả cũ có thể tồn tại sau khi tài liệu bị sửa hoặc quyền bị thu hồi. Invalidation nên được kích hoạt khi:

- tài liệu hoặc chunk được cập nhật, xóa hay nạp lại;
- metadata phân loại, tenant hoặc ACL thay đổi;
- người dùng bị gỡ khỏi nhóm hoặc vai trò;
- collection, embedding model, filter policy hoặc pipeline version thay đổi.

Với Redis hoặc cache phân tán, cần bật TLS, xác thực, ACL theo ứng dụng, giới hạn mạng, phân vùng key và mã hóa dữ liệu lưu trữ theo yêu cầu của hệ thống. Không để cache dùng chung một credential rộng quyền cho nhiều dịch vụ nếu có thể cấp credential riêng. Không ghi giá trị cache vào log khi xử lý lỗi.

Đối với response HTTP có chứa nội dung truy xuất riêng tư, cấu hình chính sách cache phù hợp, thường là **Cache-Control: no-store**, để trình duyệt hoặc proxy trung gian không lưu bản sao ngoài dự kiến. Nếu một endpoint được phép cache, phải chứng minh cache đó phân tách đúng người dùng và tenant.

## 6. Bảo vệ dữ liệu xuyên suốt pipeline Spring AI

Các biện pháp log và cache cần được đặt đúng vị trí trong luồng Spring AI:

**Khi nạp tài liệu:** chỉ đưa vào metadata các trường cần cho tìm kiếm, phân vùng và kiểm soát truy cập. Xác thực nguồn tài liệu, tenant và nhãn phân loại trước khi ghi vào VectorStore. Không log toàn bộ Document hoặc nội dung chunk trong quá trình ingest.

**Khi tạo embedding:** coi văn bản gửi tới EmbeddingModel là dữ liệu nhạy cảm. Kiểm tra log của HTTP client, instrumentation và model provider; xác định rõ dữ liệu nào được gửi ra ngoài hệ thống, mục đích xử lý và chính sách lưu giữ tương ứng.

**Khi tìm kiếm:** tạo SearchRequest từ query đã được kiểm soát và filter do server xây dựng. Dùng tenant context từ principal đã xác thực. Không xem filter phía client là bằng chứng phân quyền.

**Khi nhận kết quả:** kiểm tra quyền trên từng tài liệu trước khi đưa nội dung vào response hoặc prompt. Chỉ chuyển metadata cần thiết sang bước tiếp theo. Ghi log số lượng và thời gian xử lý, không ghi danh sách Document.

**Khi tạo câu trả lời:** nội dung truy xuất có thể được gửi tới chat model và xuất hiện trong trace của model client. Áp dụng cùng chính sách bảo vệ cho prompt, response và telemetry; giới hạn quyền truy cập vào lịch sử hội thoại và dữ liệu quan sát.

Với PGvector, bảo vệ cả bảng vector, metadata, backup, bản sao phục hồi và tài khoản database. Filter theo tenant ở tầng ứng dụng phải được kiểm tra cùng với cơ chế phân quyền database phù hợp. Không bật ghi tham số truy vấn hoặc proxy JDBC logging một cách mặc định nếu các tham số có thể chứa query hay định danh nhạy cảm.

## 7. Kiểm thử để phát hiện rò rỉ

Kiểm thử bảo mật cần xác minh hành vi quan sát được ở log và cache, không chỉ xác minh rằng ứng dụng trả về kết quả đúng.

| Kiểm thử | Cách thực hiện | Kết quả mong đợi |
| --- | --- | --- |
| Rò rỉ nội dung qua log | Nạp một tài liệu thử có chuỗi bí mật dễ nhận diện, thực hiện truy vấn rồi tìm chuỗi đó trong log ứng dụng, trace và log JDBC | Không có nội dung bí mật trong các kênh log được kiểm tra |
| Rò rỉ truy vấn | Gửi câu hỏi chứa email hoặc mã hồ sơ giả lập rồi kiểm tra log, exception và telemetry | Không xuất hiện query thô hoặc định danh nhạy cảm |
| Lộ metadata | Tạo tài liệu có metadata nhạy cảm như đường dẫn nguồn và ACL rồi kiểm tra sự kiện log | Chỉ các trường allowlist đã duyệt xuất hiện |
| Cache chéo tenant | Hai tenant gửi cùng query nhưng có tài liệu và quyền khác nhau; chạy lần lượt để tạo cache hit | Mỗi tenant chỉ nhận kết quả được phép xem |
| Thu hồi quyền | Tạo cache entry, thu hồi quyền đọc tài liệu, sau đó gửi lại cùng truy vấn | Kết quả bị chặn hoặc cache được invalidation trước khi trả nội dung |
| Cache cũ sau cập nhật | Sửa hoặc xóa chunk rồi thực hiện lại truy vấn | Không trả nội dung cũ ngoài chính sách nhất quán đã định |
| Rò rỉ khi lỗi | Làm VectorStore hoặc model client phát sinh lỗi với dữ liệu thử | Log có request ID và mã lỗi; không có payload hoặc credential |

Có thể dùng chuỗi canary giả lập, chẳng hạn một giá trị như **CANARY-PRIVATE-DOC-7F31**, trong nội dung tài liệu và query thử. Sau khi chạy kiểm thử, tìm canary trong mọi sink đã cấu hình: file log, log tập trung, trace, APM, cache và bản ghi lỗi. Canary phải là dữ liệu giả, không dùng thông tin thật.

Với cache, cần kiểm thử cả cache miss và cache hit. Một kiểm thử chỉ chạy từng tenant riêng lẻ có thể bỏ sót lỗi vì không tạo ra tình huống hai tenant dùng chung một key. Hãy thay đổi ACL giữa hai lần gọi để xác minh cache không giữ quyền cũ.

## 8. Xử lý khi phát hiện dữ liệu đã bị ghi lộ

Khi phát hiện query, tài liệu hoặc metadata nhạy cảm xuất hiện trong log hay cache:

1. Xác định loại dữ liệu, khoảng thời gian, các hệ thống nhận bản sao và nhóm tài khoản có thể truy cập.
2. Tắt hoặc giảm mức ghi log gây lộ dữ liệu; vô hiệu hóa instrumentation ghi payload nếu nó đang hoạt động.
3. Thu hồi hoặc xoay vòng credential nếu log có chứa token, API key hay thông tin xác thực.
4. Xóa hoặc cô lập cache liên quan, thu hồi quyền truy cập vào bản ghi log và xử lý các bản sao theo quy trình lưu giữ của tổ chức.
5. Kiểm tra backup, bản export, trace, cảnh báo và hệ thống log tập trung vì dữ liệu có thể đã được nhân bản.
6. Đánh giá phạm vi người dùng hoặc tenant bị ảnh hưởng, ghi nhận bằng chứng cần thiết và thực hiện quy trình ứng phó sự cố của tổ chức.
7. Sửa nguồn phát sinh, bổ sung kiểm thử hồi quy và xác minh lại tất cả sink trước khi bật cấu hình vận hành bình thường.

Không xóa log một cách tùy tiện nếu log đang thuộc diện phải lưu giữ hoặc cần bảo toàn bằng chứng. Việc cô lập, hạn chế truy cập và xử lý bản sao phải theo quy trình quản trị sự cố và yêu cầu pháp lý áp dụng.

## 9. Checklist triển khai

- [ ] Đã phân loại nội dung tài liệu, query, metadata, embedding, định danh và credential.
- [ ] Log dùng allowlist; không ghi trực tiếp Document, SearchRequest, filter expression hoặc request/response body.
- [ ] Exception, trace, APM và log JDBC không làm lộ payload hoặc tham số nhạy cảm.
- [ ] Định danh cần dùng để thống kê được giả danh hóa bằng HMAC với khóa được quản lý riêng.
- [ ] Metadata phục vụ phân quyền được bảo vệ trong VectorStore; telemetry chỉ nhận projection đã duyệt.
- [ ] Tenant và ACL filter được xây dựng từ principal đã xác thực ở phía server.
- [ ] Cache key bao gồm tenant, phạm vi quyền, filter và các tham số ảnh hưởng đến kết quả.
- [ ] Cache hit vẫn chịu kiểm tra quyền; ACL revision, TTL và invalidation được thiết kế rõ.
- [ ] Cache phân tán được bảo vệ bằng TLS, xác thực, ACL, giới hạn mạng và chính sách lưu giữ.
- [ ] Đã kiểm thử canary trên log, trace, APM, JDBC log và cache; đã kiểm thử truy cập chéo tenant và thu hồi quyền.

## Kết luận

Bảo vệ log và cache là một phần của bảo mật dữ liệu trong hệ thống embedding và tìm kiếm vector. Log nên cung cấp đủ thông tin để vận hành mà không lưu nội dung truy vấn hoặc tài liệu. Metadata phải được tách theo mục đích sử dụng, còn cache phải phản ánh tenant và quyền truy cập hiện hành. Khi các quy tắc này được áp dụng xuyên suốt từ ingest, embedding, truy xuất đến tạo câu trả lời, hệ thống Spring AI có thể hỗ trợ tìm kiếm ngữ nghĩa mà vẫn kiểm soát được các bản sao dữ liệu phát sinh trong vận hành.
