# Bộ nhớ đệm embeddings với khóa gồm nội dung, mô hình và cấu hình

## Bối cảnh

Trong module SPRING_AI_EMBEDDINGS_VECTOR_STORE, Spring AI cung cấp các abstraction như EmbeddingModel để chuyển văn bản thành vector và VectorStore để lưu trữ, tìm kiếm theo mức tương đồng ngữ nghĩa. Khi nạp tài liệu hoặc xử lý truy vấn, cùng một nội dung có thể được đưa qua mô hình embedding nhiều lần. Việc gọi mô hình lặp lại làm tăng độ trễ, chi phí xử lý và số request tới nhà cung cấp.

Bộ nhớ đệm embedding (embedding cache) lưu vector đã tạo để có thể tái sử dụng khi hệ thống gặp lại cùng đầu vào trong cùng điều kiện tạo embedding. Một cache đúng cần nhận diện chính xác khi nào hai lần tính toán có thể dùng chung kết quả. Chỉ dùng văn bản làm khóa là chưa đủ: cùng một văn bản nhưng đổi mô hình, phiên bản mô hình, số chiều hoặc cấu hình tiền xử lý có thể tạo ra vector khác nhau.

Khóa cache vì vậy phải đại diện cho toàn bộ ngữ cảnh có ảnh hưởng đến kết quả: nội dung thực tế được gửi vào mô hình, danh tính mô hình và cấu hình embedding. Bài học này trình bày cách thiết kế khóa, lưu vector, tích hợp cache quanh luồng Spring AI, xử lý đồng thời, bảo vệ dữ liệu và đo hiệu quả.

## 1. Embedding cache giải quyết vấn đề gì?

Giả sử pipeline ingest chia một tài liệu thành 40 chunk. Mỗi chunk được gửi tới mô hình để tạo vector rồi lưu vào VectorStore. Khi một tài liệu được nạp lại do đồng bộ định kỳ, một phần hoặc toàn bộ chunk có thể không thay đổi. Nếu ứng dụng luôn gọi mô hình, hệ thống sẽ trả chi phí và chờ cho những phép tính đã thực hiện trước đó.

Cache cho phép tái sử dụng vector của các đầu vào đã được xử lý. Các tình huống thường có lợi gồm:

- Một tài liệu được ingest lại nhiều lần nhưng nội dung không đổi.
- Nhiều tài liệu chứa cùng một đoạn chuẩn hóa, chẳng hạn điều khoản hoặc hướng dẫn dùng chung.
- Một truy vấn phổ biến được embedding lặp lại bởi nhiều phiên làm việc.
- Một job xử lý bị retry sau lỗi ở bước ghi VectorStore, trong khi embedding trước đó đã được tạo thành công.
- Nhiều worker xử lý các bản sao của cùng một nguồn dữ liệu.

Cache đặc biệt hữu ích khi thời gian hoặc chi phí tạo embedding đáng kể và tỷ lệ đầu vào lặp lại đủ cao. Nếu mọi đầu vào đều khác nhau, cache có thể tăng chi phí vận hành mà ít giảm số lần gọi mô hình. Vì vậy, cần đo tỷ lệ lặp lại và hit rate trên dữ liệu thực tế trước khi mở rộng hạ tầng cache.

Cần phân biệt ba loại dữ liệu được cache:

| Loại cache | Dữ liệu lưu | Khóa thường cần có |
|---|---|---|
| Embedding cache | Vector của một nội dung | Nội dung hiệu lực, mô hình, cấu hình embedding |
| Retrieval cache | Danh sách tài liệu tìm được | Vector hoặc truy vấn, filter, topK, ngưỡng, phiên bản index |
| Response cache | Câu trả lời đã sinh | Truy vấn, ngữ cảnh, prompt, mô hình sinh và các tham số liên quan |

Bài này tập trung vào embedding cache. Cache kết quả truy xuất cần thêm phiên bản dữ liệu/index và điều kiện lọc; cache câu trả lời còn phải xét quyền truy cập và ngữ cảnh hội thoại. Không nên dùng chung một khóa cho ba mục đích.

## 2. Thiết kế khóa từ nội dung, mô hình và cấu hình

Một khóa có thể được biểu diễn về mặt logic như sau:

~~~text
embedding-cache:v1:
  hash(
    nội_dung_hiệu_lực,
    nhà_cung_cấp,
    model_id,
    model_revision,
    dimensions,
    task_type,
    preprocessing_version,
    instruction_version,
    normalization,
    output_format
  )
~~~

Đây là cấu trúc logic để giải thích các thành phần. Trong hệ thống thật, nên tuần tự hóa các trường theo một định dạng ổn định rồi băm thành một khóa ngắn, không ghép chuỗi tùy tiện bằng dấu phân cách.

### Nội dung phải là nội dung thực sự được embedding

Khóa cần dùng nội dung sau khi ứng dụng đã áp dụng các bước tiền xử lý có ảnh hưởng đến đầu vào mô hình, chẳng hạn:

- Chuẩn hóa Unicode theo quy tắc đã chọn.
- Chuẩn hóa khoảng trắng hoặc xuống dòng nếu pipeline có thực hiện.
- Loại bỏ phần đánh dấu, header hoặc nội dung không được đưa vào embedding.
- Áp dụng template, instruction hoặc prefix theo tác vụ.
- Cắt ngắn đầu vào theo giới hạn token của mô hình.
- Chia tài liệu thành chunk và xác định chính xác nội dung của từng chunk.

Ví dụ, hai chuỗi có thể trông giống nhau với người đọc nhưng khác biểu diễn Unicode; hoặc pipeline có thể thêm instruction vào một chuỗi trước khi gửi đi. Nếu mô hình nhận hai đầu vào khác nhau, cache phải phân biệt chúng. Ngược lại, nếu hai văn bản được chuẩn hóa thành cùng một chuỗi và cùng được gửi vào cùng cấu hình mô hình, chúng có thể dùng chung vector.

Không nên chuẩn hóa mạnh chỉ để tăng hit rate. Việc xóa dấu câu, chuyển chữ hoa thành chữ thường hoặc loại bỏ dấu tiếng Việt có thể thay đổi ý nghĩa và vector. Quy tắc canonicalization phải là một phần có chủ đích của pipeline embedding, được kiểm thử và phiên bản hóa.

Nếu cache ở cấp chunk, nội dung chunk cuối cùng thường đã phản ánh cách chia đoạn. Phiên bản chunker vẫn có thể được đưa vào khóa để chủ động tách cache sau khi thay đổi thuật toán chia đoạn. Tuy nhiên, nếu cùng nội dung cuối cùng và cùng mọi tham số embedding thì khác phiên bản chunker không nhất thiết làm thay đổi vector; đưa trường này vào khóa là một quyết định invalidation bảo thủ, có thể làm giảm hit rate.

### Danh tính mô hình

Cần xác định mô hình đủ cụ thể để tránh tái sử dụng vector được tạo bởi một mô hình khác. Các trường nên cân nhắc gồm:

- Nhà cung cấp hoặc nền tảng triển khai.
- Model ID chính xác.
- Phiên bản hoặc revision bất biến nếu nhà cung cấp hỗ trợ.
- Deployment ID hoặc khu vực triển khai khi chúng có thể trỏ tới cấu hình khác.
- Số chiều vector được yêu cầu hoặc được mô hình trả về.

Tên alias như latest hoặc một tên triển khai có thể được trỏ sang phiên bản mới mà không đổi tên. Nếu nhà cung cấp không cung cấp revision bất biến, ứng dụng nên quản lý một model version riêng trong cấu hình và chủ động tăng phiên bản khi thay đổi mô hình hoặc endpoint. Đổi model version làm cho cache key mới được tạo, tránh dùng vector cũ trong không gian vector mới.

### Cấu hình embedding

Ngoài mô hình, các tham số có thể ảnh hưởng đến vector cũng cần được đưa vào khóa. Tùy API của nhà cung cấp, chúng có thể gồm:

- Task type hoặc mục đích embedding, ví dụ embedding cho tài liệu và embedding cho truy vấn.
- Instruction, prefix hoặc prompt được ghép vào nội dung.
- Kích thước vector được yêu cầu.
- Quy tắc chuẩn hóa vector.
- Kiểu biểu diễn hoặc encoding đầu ra nếu ảnh hưởng đến giá trị được lưu.
- Cách xử lý input dài, truncation và phiên bản tiền xử lý.
- Phiên bản schema/thuật toán tạo khóa.

Một số mô hình dùng cùng không gian vector cho document và query; một số cấu hình hoặc mô hình phân biệt hai tác vụ. Không được giả định chúng tương đương. Nếu tác vụ ảnh hưởng đến đầu ra, task type phải nằm trong khóa.

Có thể định nghĩa một cấu hình bất biến trong ứng dụng:

~~~java
public record EmbeddingSpec(
    String provider,
    String modelId,
    String modelRevision,
    int dimensions,
    String taskType,
    String preprocessingVersion,
    String instructionVersion,
    String normalization,
    String outputFormat
) {
    public List<String> keyFields() {
        return List.of(
            provider,
            modelId,
            modelRevision,
            Integer.toString(dimensions),
            taskType,
            preprocessingVersion,
            instructionVersion,
            normalization,
            outputFormat
        );
    }
}
~~~

Ví dụ này mô tả cấu trúc cấu hình do ứng dụng quản lý. Hãy bảo đảm các giá trị là canonical và không chứa bí mật như API key. Nếu một trường thực sự không áp dụng, hãy biểu diễn bằng một giá trị mặc định rõ ràng thay vì lúc null, lúc chuỗi rỗng.

## 3. Tạo khóa ổn định và tránh lộ nội dung

Không nên lưu nguyên văn tài liệu hoặc truy vấn trong key của Redis. Nội dung có thể chứa dữ liệu cá nhân, thông tin nội bộ hoặc văn bản nhạy cảm; khóa cũng có thể xuất hiện trong log, công cụ giám sát và giao diện quản trị.

Một cách phổ biến là kết hợp các trường theo thứ tự cố định, mã hóa UTF-8, thêm độ dài mỗi trường rồi băm SHA-256. Thêm namespace và phiên bản định dạng để tách cache của các ứng dụng hoặc schema khác nhau.

~~~java
public final class EmbeddingCacheKeyFactory {

    private static final String NAMESPACE = "embedding-cache:v1";

    public String create(String effectiveText, EmbeddingSpec spec) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");

            update(digest, NAMESPACE);
            update(digest, effectiveText);

            for (String field : spec.keyFields()) {
                update(digest, field);
            }

            return NAMESPACE + ":" + HexFormat.of().formatHex(digest.digest());
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    private static void update(MessageDigest digest, String value) {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        digest.update(ByteBuffer.allocate(Integer.BYTES)
            .putInt(bytes.length)
            .array());
        digest.update(bytes);
    }
}
~~~

Đoạn mã minh họa dùng các lớp chuẩn của Java; cần bổ sung import tương ứng và kiểm tra các trường bắt buộc trước khi tạo khóa. Đóng gói độ dài từng trường giúp tránh nhập nhằng khi nội dung chứa ký tự phân cách. Thứ tự trường phải ổn định giữa các phiên bản ứng dụng.

SHA-256 tạo khóa có độ dài cố định và xác suất va chạm thực tế rất thấp. Tuy nhiên, hash không làm cho dữ liệu trở nên vô danh. Với văn bản có thể đoán được, người có quyền đọc cache có thể thử băm các giá trị dự đoán để đối chiếu. Nếu cần giảm nguy cơ dò khóa theo từ điển, có thể dùng HMAC-SHA-256 với secret được quản lý an toàn. Khi xoay secret, cần version hóa key namespace hoặc chấp nhận cache miss trong giai đoạn chuyển đổi.

Không đưa API key, token, mật khẩu hoặc secret của nhà cung cấp vào key. Những giá trị này không phải thuộc tính nội dung của embedding và có thể bị lộ qua cache. Chỉ đưa vào khóa các tham số có ảnh hưởng đến kết quả vector.

## 4. Lưu vector và kiểm tra tính hợp lệ

Giá trị cache thường là mảng số thực đại diện cho embedding. Hệ thống cần thống nhất cách tuần tự hóa và giải tuần tự hóa, ví dụ float32 hoặc định dạng nhị phân đã quy định. Không nên chuyển vector sang chuỗi hiển thị rồi parse lại nếu cách đó làm tăng dung lượng hoặc thay đổi độ chính xác.

Khi đọc cache, cần xác minh tối thiểu:

- Giá trị tồn tại và có thể giải tuần tự hóa.
- Số phần tử đúng với dimensions mong đợi.
- Mọi phần tử là số hữu hạn; loại bỏ NaN và vô cực.
- Phiên bản schema của giá trị tương thích với ứng dụng hiện tại.
- Vector tuân thủ quy tắc chuẩn hóa nếu hợp đồng của mô hình yêu cầu.

Nếu dữ liệu cache không hợp lệ, hãy ghi nhận lỗi, loại bỏ entry lỗi và tính lại từ mô hình khi có thể. Không chuyển một vector sai chiều vào VectorStore vì lỗi có thể xuất hiện muộn hơn ở bước ghi hoặc truy vấn, khiến việc chẩn đoán khó hơn.

Có thể lưu metadata vận hành cùng vector, chẳng hạn schema version, model revision và thời điểm tạo. Metadata giúp quan sát và xử lý migration. Không cần lưu toàn bộ văn bản gốc trong cache nếu key hash đã đủ để tra cứu entry; nếu nghiệp vụ cần lưu nội dung, phải áp dụng chính sách bảo vệ dữ liệu tương ứng.

## 5. Tích hợp cache quanh EmbeddingModel

Một cách tổ chức dễ kiểm soát là đặt cache ở một lớp dịch vụ bao quanh lời gọi EmbeddingModel. Luồng cache-aside gồm các bước:

1. Chuẩn hóa và tạo nội dung hiệu lực sẽ gửi tới mô hình.
2. Tạo cache key từ nội dung, model identity và embedding spec.
3. Tìm vector trong cache.
4. Nếu có entry hợp lệ, trả vector đã lưu.
5. Nếu không có, gọi EmbeddingModel, kiểm tra vector rồi lưu cache.
6. Trả vector cho bước tiếp theo, thường là ghi vào VectorStore hoặc tiếp tục xử lý truy vấn.

Ví dụ sau dùng các interface do ứng dụng định nghĩa để thể hiện ranh giới cache. Phần gọi EmbeddingModel được viết ở mức đơn giản; cần điều chỉnh theo phiên bản Spring AI và kiểu dữ liệu mà adapter đang sử dụng.

~~~java
public interface EmbeddingVectorCache {
    Optional<float[]> get(String key);
    void put(String key, float[] vector);
}

public class CachedEmbeddingService {

    private final EmbeddingModel embeddingModel;
    private final EmbeddingVectorCache cache;
    private final EmbeddingCacheKeyFactory keyFactory;
    private final EmbeddingSpec spec;
    private final TextNormalizer normalizer;

    public CachedEmbeddingService(
            EmbeddingModel embeddingModel,
            EmbeddingVectorCache cache,
            EmbeddingCacheKeyFactory keyFactory,
            EmbeddingSpec spec,
            TextNormalizer normalizer) {
        this.embeddingModel = embeddingModel;
        this.cache = cache;
        this.keyFactory = keyFactory;
        this.spec = spec;
        this.normalizer = normalizer;
    }

    public float[] embed(String text) {
        String effectiveText = normalizer.normalize(text);
        String key = keyFactory.create(effectiveText, spec);

        Optional<float[]> cached = cache.get(key);
        if (cached.isPresent() && isValid(cached.get())) {
            return Arrays.copyOf(cached.get(), cached.get().length);
        }

        float[] vector = embeddingModel.embed(effectiveText);
        validate(vector);

        cache.put(key, Arrays.copyOf(vector, vector.length));
        return vector;
    }

    private boolean isValid(float[] vector) {
        return vector != null
            && vector.length == spec.dimensions()
            && Arrays.stream(toDoubleArray(vector))
                .allMatch(Double::isFinite);
    }

    private void validate(float[] vector) {
        if (!isValid(vector)) {
            throw new IllegalStateException("Embedding vector is invalid");
        }
    }

    private double[] toDoubleArray(float[] vector) {
        double[] values = new double[vector.length];
        for (int i = 0; i < vector.length; i++) {
            values[i] = vector[i];
        }
        return values;
    }
}
~~~

Đây là skeleton để minh họa luồng, không phải một cấu hình Spring hoàn chỉnh. Trong mã sản phẩm, nên tránh chuyển toàn bộ mảng float sang double chỉ để kiểm tra tính hữu hạn; có thể duyệt trực tiếp từng phần tử float. Cũng cần xác định rõ cách adapter cache trả về bản sao để mã gọi không thể sửa mảng đang được lưu. Nếu EmbeddingModel trả về một kiểu vector khác trong phiên bản Spring AI đang dùng, hãy chuyển đổi tại adapter ở một ranh giới duy nhất.

Có thể đăng ký CachedEmbeddingService như một bean riêng và để các thành phần ingest/query gọi dịch vụ này. Nếu nhiều nơi trong ứng dụng gọi EmbeddingModel trực tiếp, một số luồng sẽ bỏ qua cache. Hãy thống nhất một điểm gọi trong kiến trúc hoặc bọc adapter tại ranh giới thích hợp để tránh việc mỗi nhóm tự triển khai cache theo cách khác nhau.

Với batch embedding, cần tạo key riêng cho từng nội dung hiệu lực và giữ đúng thứ tự ánh xạ kết quả về đầu vào. Có thể lấy các cache hit trước, gom các miss thành batch gọi mô hình, sau đó lưu từng vector theo key tương ứng. Khi batch trả về thiếu phần tử hoặc thứ tự không rõ ràng, phải xử lý theo định danh của request nếu API cung cấp, không ghép vector theo giả định không được bảo đảm.

## 6. Cache cục bộ, Redis và lựa chọn TTL

Cache trong bộ nhớ của một tiến trình có độ trễ thấp, dễ triển khai và phù hợp khi dữ liệu có vòng đời ngắn hoặc ứng dụng chạy một instance. Nhược điểm là cache mất khi tiến trình khởi động lại và không được chia sẻ giữa các replica.

Redis hoặc một cache phân tán phù hợp khi nhiều worker cần dùng chung embedding đã tạo. Cần cân nhắc thêm độ trễ mạng, chi phí vận hành, giới hạn bộ nhớ, chính sách eviction, serialization và khả năng cache bị gián đoạn.

| Tiêu chí | Cache cục bộ | Cache phân tán |
|---|---|---|
| Độ trễ đọc | Thường thấp | Phụ thuộc mạng và máy chủ cache |
| Chia sẻ giữa replica | Không tự động | Có |
| Vòng đời | Theo tiến trình | Độc lập với tiến trình ứng dụng |
| Vận hành | Đơn giản hơn | Cần giám sát, phân quyền và quản lý dung lượng |
| Phù hợp | Cache nhỏ, dữ liệu nóng của một instance | Nhiều worker hoặc cần tái sử dụng chéo replica |

TTL không nhất thiết là cơ chế làm mới tính đúng đắn của embedding. Nếu model revision và toàn bộ cấu hình là bất biến, cùng nội dung hiệu lực sẽ cho kết quả có thể tái sử dụng trong thời gian dài theo hợp đồng của mô hình. TTL vẫn hữu ích để giới hạn dung lượng, đáp ứng chính sách lưu giữ dữ liệu, giảm thời gian tồn tại của dữ liệu nhạy cảm hoặc loại bỏ entry của cấu hình cũ.

Chọn TTL dựa trên tần suất lặp lại, chi phí tái tạo, yêu cầu lưu giữ và dung lượng. TTL quá ngắn làm tăng cache miss; TTL quá dài có thể giữ dữ liệu lâu hơn chính sách cho phép. Với cache phân tán, cần đặt giới hạn bộ nhớ và chọn eviction policy phù hợp. Hệ thống cũng nên có khả năng xóa entry theo namespace, model revision hoặc tenant khi cần.

Không nên đặt TTL thành lý do duy nhất để cập nhật mô hình. Khi model revision thay đổi, key mới tự tách không gian cache. Các entry cũ có thể được dọn dẹp theo TTL hoặc quy trình quản trị riêng.

## 7. Xử lý truy cập đồng thời và cache stampede

Khi nhiều worker cùng nhận một nội dung chưa có trong cache, tất cả có thể cùng gọi mô hình trước khi worker đầu tiên ghi kết quả. Hiện tượng này gọi là cache stampede hoặc thundering herd. Nó làm mất phần lớn lợi ích cache tại thời điểm tải tăng cao và có thể khiến hệ thống vượt giới hạn request của nhà cung cấp.

Một số cách xử lý:

- **Single-flight trong một tiến trình:** các request có cùng key dùng chung một tác vụ đang chạy. Chỉ một request gọi mô hình, các request còn lại chờ kết quả.
- **Khóa phân tán có thời hạn:** với nhiều replica, dùng lease/lock theo key để giảm khả năng nhiều worker cùng tính một vector. Lock phải có timeout và cơ chế giải phóng an toàn.
- **Ghi theo kiểu an toàn khi cạnh tranh:** nếu không dùng lock, cho phép nhiều worker tính cùng vector chỉ khi phép tính có thể lặp lại an toàn và chi phí trùng lặp chấp nhận được; thao tác ghi cache nên idempotent.
- **Giới hạn đồng thời và batch:** điều tiết số request tới mô hình, gom các miss phù hợp để giảm overhead.
- **Timeout và retry có kiểm soát:** giới hạn thời gian chờ lock, số lần retry và backoff để không khuếch đại tải.

Không giữ distributed lock vô thời hạn. Nếu worker giữ lock bị dừng, lease cần tự hết hạn. Khi worker chờ thấy lock đã hết hạn, nó có thể thử lấy lock và tính lại. Nếu hai worker vẫn cùng tạo vector, kết quả ghi cuối cùng cần được kiểm tra theo model spec và schema; không ghi một kết quả có chiều hoặc cấu hình không tương thích.

Lỗi từ nhà cung cấp như timeout, rate limit hoặc lỗi xác thực không nên được lưu như một vector hợp lệ. Tránh cache lỗi tạm thời trong thời gian dài. Nếu có negative caching cho đầu vào chắc chắn không hợp lệ, phải phân biệt lỗi xác thực dữ liệu với lỗi hạ tầng và đặt thời gian lưu ngắn, có chủ đích.

## 8. Phạm vi tenant, quyền riêng tư và bảo mật

Vector cache chứa biểu diễn số của nội dung. Dù key chỉ là hash, bản thân vector vẫn có thể tiết lộ thông tin ngữ nghĩa và phải được xem là dữ liệu cần bảo vệ theo chính sách của hệ thống.

Cần quyết định cache được chia sẻ ở phạm vi nào:

- Nếu dữ liệu được phép dùng chung và chính sách cho phép tái sử dụng chéo tenant, có thể dùng chung namespace theo nội dung và model spec.
- Nếu tenant có ranh giới dữ liệu nghiêm ngặt, đưa tenant scope vào key hoặc tách namespace/cache riêng.
- Nếu cùng một nội dung có thể có quyền truy cập khác nhau theo người dùng hoặc tổ chức, việc dùng chung cache không được làm bỏ qua bước kiểm tra quyền.
- Khi xóa tài liệu theo yêu cầu nghiệp vụ hoặc chính sách lưu giữ, xác định cả entry cache liên quan nếu cache được xem là bản sao dữ liệu cần xóa.

Hash key không thay thế mã hóa, phân quyền hay kiểm soát truy cập. Với cache phân tán, dùng TLS cho kết nối, xác thực client, giới hạn quyền theo namespace, mã hóa lưu trữ khi cần và quản lý secret qua hệ thống chuyên dụng. Không ghi văn bản gốc, vector đầy đủ hoặc key có thể suy ngược vào log ứng dụng.

Nếu dùng HMAC cho key, secret phải được quản lý và xoay vòng có kế hoạch. HMAC ngăn người chỉ đọc cache tự tạo bảng đối chiếu đơn giản nếu không có secret, nhưng không bảo vệ vector value và không thay thế việc phân quyền đọc cache.

## 9. Đo hiệu quả và vận hành

Không nên đánh giá cache chỉ bằng việc số entry tăng. Các chỉ số cần theo dõi gồm:

| Chỉ số | Ý nghĩa |
|---|---|
| Hit count / miss count | Số lần đọc trúng và không tìm thấy entry |
| Hit rate | Hits chia cho tổng lượt tra cứu |
| Model invocation count | Số lần thực tế gọi mô hình |
| Embedding latency | Độ trễ tạo embedding, tách theo hit và miss |
| Cache read/write latency | Chi phí truy cập cache |
| Bytes stored / eviction count | Dung lượng và tốc độ loại bỏ entry |
| Serialization/validation failures | Entry không thể giải mã hoặc vector không hợp lệ |
| Duplicate computation count | Số lần nhiều worker cùng tính một key |
| Provider throttling/errors | Tác động lên hạn mức và độ ổn định của nhà cung cấp |

Hit rate được tính:

~~~text
hit_rate = hits / (hits + misses)
~~~

Ví dụ, trong 10.000 lượt tra cứu có 7.500 hit và 2.500 miss thì hit rate là 75%. Điều này không có nghĩa chi phí giảm chính xác 75% trong mọi trường hợp: batch request, giá theo token, chi phí cache, retry và các đầu vào có độ dài khác nhau đều ảnh hưởng. Hãy đo số lần gọi mô hình và token/đơn vị tính phí thực tế để ước lượng tiết kiệm.

Để bảo vệ quyền riêng tư, metric label chỉ nên dùng các giá trị có cardinality thấp như provider, model revision hoặc môi trường. Không đưa nội dung truy vấn, cache key, tenant ID hoặc document ID làm label vì có thể làm lộ dữ liệu và khiến hệ thống metrics tăng cardinality quá lớn.

Nên có dashboard hoặc cảnh báo cho hit rate giảm bất thường, cache latency tăng, eviction tăng nhanh, số lần gọi mô hình vượt baseline, lỗi giải tuần tự hóa và lỗi nhà cung cấp. Một đợt triển khai thay đổi preprocessing hoặc model revision có thể khiến miss tăng đột ngột; cần ghi nhận phiên bản cấu hình để giải thích thay đổi này.

## 10. Kiểm thử cache

Kiểm thử cần xác minh cả tính đúng đắn của khóa và hành vi khi cache được dùng trong pipeline:

1. Cùng nội dung hiệu lực và cùng model spec tạo cùng key qua nhiều lần chạy.
2. Đổi nội dung làm key thay đổi.
3. Đổi provider, model ID, revision, dimensions, task type hoặc cấu hình có ảnh hưởng làm key thay đổi.
4. Thay đổi cách viết nhưng canonicalization được định nghĩa là tương đương thì tạo cùng nội dung hiệu lực; thay đổi có ý nghĩa phải tạo key khác.
5. Cache hit trả vector đã lưu và không gọi EmbeddingModel.
6. Cache miss gọi mô hình đúng số lần cần thiết, kiểm tra vector rồi ghi cache.
7. Vector sai chiều, chứa NaN/vô cực hoặc không giải tuần tự hóa được không được trả về như kết quả hợp lệ.
8. Hai request đồng thời cùng key không tạo số lần gọi mô hình vượt quá chính sách single-flight/lock đã chọn.
9. Entry hết TTL hoặc bị eviction được tính lại an toàn.
10. Cache không truy cập được thì hệ thống thực hiện hành vi fallback đã định nghĩa và ghi nhận metric phù hợp.
11. Phạm vi tenant và quyền truy cập không bị vượt qua do cache dùng chung.
12. Việc tăng model revision hoặc đổi schema key khiến entry cũ không được đọc nhầm như vector mới.

Nên dùng mô hình embedding giả lập trả về vector xác định trong unit test để kiểm tra cache hit/miss mà không gọi dịch vụ ngoài. Kiểm thử tích hợp với Redis hoặc cache thật xác minh serialization, TTL, eviction và hành vi khi kết nối bị ngắt. Với luồng đồng thời, cần kiểm tra số lần gọi mô hình thực tế thay vì chỉ xác minh giá trị cuối cùng trong cache.

## 11. Những lỗi thiết kế thường gặp

- **Chỉ dùng nội dung làm key:** cùng văn bản ở hai model revision hoặc hai số chiều có thể nhận nhầm vector.
- **Dùng tên alias không ổn định:** alias có thể được nhà cung cấp chuyển sang phiên bản mới mà key không đổi.
- **Băm nội dung trước khi tiền xử lý:** cache không đại diện cho chuỗi thật sự được gửi tới mô hình.
- **Chuẩn hóa quá mức:** tăng hit rate bằng cách xóa dấu câu hoặc dấu tiếng Việt có thể làm thay đổi ngữ nghĩa đầu vào.
- **Ghép trường bằng dấu phân cách tùy tiện:** các tổ hợp giá trị khác nhau có thể tạo cùng chuỗi biểu diễn; dùng encoding có độ dài hoặc serialization canonical.
- **Lưu vector mà không kiểm tra dimensions:** entry lỗi chỉ bộc lộ khi ghi hoặc truy vấn VectorStore.
- **Không xử lý cache stampede:** nhiều worker đồng loạt gọi mô hình cho cùng một nội dung.
- **Dùng TTL để che việc quản lý phiên bản:** model revision và cấu hình phải được thể hiện trong key.
- **Xem hash là biện pháp ẩn danh:** key hash không bảo vệ vector và không thay thế kiểm soát truy cập.
- **Không đo chi phí thực:** hit rate cao chưa chắc đem lại lợi ích nếu cache chậm, dữ liệu ít lặp hoặc chi phí vận hành lớn.

## 12. Quy trình triển khai đề xuất

Khi bổ sung embedding cache cho một pipeline Spring AI hiện có, có thể triển khai theo thứ tự sau:

1. Xác định ranh giới gọi EmbeddingModel và thống kê loại đầu vào, tần suất lặp lại, độ dài, model spec.
2. Chuẩn hóa cách tạo nội dung hiệu lực và định nghĩa EmbeddingSpec bất biến.
3. Xây dựng key factory có namespace, phiên bản schema và hash/HMAC ổn định.
4. Tạo interface cache độc lập với backend, kèm kiểm tra dimensions và định dạng vector.
5. Bọc lời gọi embedding bằng cache-aside; hỗ trợ cả một nội dung và batch nếu pipeline cần.
6. Bổ sung TTL, eviction, giới hạn dung lượng, bảo vệ tenant và chính sách xóa dữ liệu.
7. Xử lý request đồng thời bằng single-flight hoặc cơ chế lease phù hợp với số replica.
8. Thêm metric hit/miss, model call, latency, lỗi và chi phí; không ghi dữ liệu nhạy cảm vào log.
9. Chạy unit test, integration test và thử nghiệm trên tập dữ liệu đại diện; so sánh chi phí, độ trễ và chất lượng truy xuất trước/sau.
10. Mở rộng theo từng nhóm luồng, theo dõi cache miss và rollback được nếu backend cache gây lỗi.

Cache chỉ nên được bật rộng khi đã xác minh vector được tái sử dụng đúng cấu hình và chất lượng truy xuất không bị suy giảm. Việc đổi mô hình hoặc preprocessing cần có quy trình version hóa rõ ràng để hệ thống tạo key mới và tái lập chỉ mục khi cần. Khi được thiết kế theo nội dung hiệu lực, model identity và embedding spec, embedding cache giảm phép tính lặp lại mà vẫn giữ được tính nhất quán của không gian vector.

