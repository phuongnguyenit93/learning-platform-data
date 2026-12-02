# Kiểm soát việc cắt ngắn văn bản và phát hiện mất thông tin đầu vào

Chất lượng embedding phụ thuộc trực tiếp vào văn bản mà mô hình thực sự nhận được. Một tài liệu có thể bị mất phần cuối, mất bảng, rơi tiêu đề hoặc bị cắt giữa một câu trong quá trình trích xuất, làm sạch, chia chunk hay gửi tới nhà cung cấp embedding. Nếu ứng dụng chỉ lưu vector mà không kiểm tra đầu vào, lỗi này có thể âm thầm làm giảm chất lượng tìm kiếm.

Trong Spring AI, **EmbeddingModel** nhận văn bản và tạo vector, còn **VectorStore** lưu vector cùng nội dung và metadata để truy xuất. Hai abstraction này không tự bảo đảm rằng nội dung đã được trích xuất đầy đủ hoặc luôn nằm trong giới hạn token của nhà cung cấp. Ứng dụng cần chủ động kiểm tra dữ liệu trước khi nhúng, ghi nhận kết quả xử lý và xử lý rõ ràng khi đầu vào vượt giới hạn.

## 1. Cắt ngắn văn bản xảy ra ở đâu?

Một pipeline xử lý tài liệu có nhiều bước, và mỗi bước đều có thể làm mất thông tin:

1. **Trích xuất nguồn:** đọc PDF, HTML, DOCX hoặc dữ liệu từ hệ thống khác. Parser có thể bỏ sót trang, bảng, cột, ký tự hoặc nội dung trong ảnh.
2. **Làm sạch:** loại bỏ header, footer, khoảng trắng, ký tự lỗi và phần không liên quan. Quy tắc quá rộng có thể xóa cả nội dung quan trọng.
3. **Chuẩn hóa:** chuyển đổi Unicode, dấu câu, khoảng trắng hoặc định dạng. Thao tác sai có thể làm thay đổi mã, số liệu và ký hiệu.
4. **Chia chunk:** giới hạn độ dài đoạn để phù hợp với mô hình. Chunking thiếu kiểm tra có thể cắt câu, bỏ phần nối giữa các đoạn hoặc làm rơi phần cuối tài liệu.
5. **Tạo embedding:** mô hình hoặc API của nhà cung cấp áp dụng giới hạn đầu vào theo token. Tùy dịch vụ và cấu hình, đầu vào quá dài có thể bị từ chối hoặc xử lý theo chính sách riêng.
6. **Lưu trữ:** ứng dụng có thể lưu nội dung đã xử lý khác với nội dung đã gửi đi nhúng, khiến dữ liệu hiển thị không khớp vector.

Vì vậy, cần phân biệt lỗi mất dữ liệu trong pipeline với giới hạn độ dài của mô hình. Hai lỗi có thể dẫn tới biểu hiện giống nhau: kết quả tìm kiếm không tìm thấy một thông tin vốn có trong tài liệu nguồn.

## 2. Phân biệt ký tự, byte và token

Giới hạn của embedding model thường được quy định theo token, không phải số ký tự hoặc số byte. Token là đơn vị mà tokenizer của mô hình sử dụng để biểu diễn văn bản. Một từ có thể được chia thành nhiều token; dấu câu, chữ số, mã định danh, ký tự Unicode và ngôn ngữ khác nhau cũng có thể tạo ra số token khác nhau.

Ví dụ, hai đoạn có cùng số ký tự chưa chắc có cùng số token:

~~~text
Đoạn A:
The service accepts requests within the configured timeout.

Đoạn B:
Dịch vụ tiếp nhận yêu cầu trong thời hạn đã được cấu hình.
~~~

Không thể dùng một quy tắc cố định như “một token bằng bốn ký tự” để bảo đảm mọi đầu vào đều nằm trong giới hạn. Tỷ lệ token trên ký tự thay đổi theo tokenizer, ngôn ngữ và nội dung. Đặc biệt, văn bản tiếng Việt có dấu, chuỗi mã, URL, bảng và nội dung trích xuất từ PDF cần được đo bằng tokenizer phù hợp.

| Đại lượng | Dùng để làm gì | Có thể thay thế token count không? |
|---|---|---|
| Số ký tự | Thống kê, giới hạn giao diện hoặc kiểm tra văn bản bất thường | Không |
| Số byte | Ước lượng kích thước truyền tải và lưu trữ | Không |
| Số token | Kiểm tra giới hạn đầu vào theo tokenizer | Là chỉ số phù hợp, nếu tokenizer tương thích |
| Số từ tách theo khoảng trắng | Thống kê đơn giản cho một số ngôn ngữ | Không |

Nên dùng tokenizer tương ứng với mô hình embedding đang chạy. Nếu nhà cung cấp thay đổi tokenizer hoặc mô hình, phải cập nhật cách ước lượng và kiểm tra lại giới hạn.

## 3. Hiểu giới hạn đầu vào của nhà cung cấp

Mỗi mô hình có giới hạn đầu vào riêng, thường được mô tả bằng số token tối đa cho một input. Một số API còn có giới hạn số lượng input trong một request, tổng token của batch hoặc kích thước payload. Các giới hạn này có thể khác nhau giữa mô hình, phiên bản và nhà cung cấp.

Không nên lấy giới hạn của một mô hình rồi áp dụng cho tất cả provider. Ví dụ, **text-embedding-3-small** có giới hạn đầu vào riêng theo tài liệu OpenAI; mô hình embedding chạy qua Ollama hoặc nhà cung cấp khác có thể có context length và hành vi khác. Luôn xác định:

- Tên và phiên bản mô hình đang gọi.
- Số token tối đa cho mỗi input.
- Giới hạn tổng token và số input của một batch, nếu có.
- Nhà cung cấp trả lỗi khi quá giới hạn hay có cơ chế cắt ngắn.
- Tùy chọn truncate, nếu có, đang bật hay tắt.
- API có trả thông tin usage hoặc token count để đối chiếu hay không.

Hành vi khi vượt giới hạn không giống nhau ở mọi dịch vụ. Có API từ chối request bằng lỗi; có SDK hoặc pipeline có thể cắt văn bản trước khi gửi; một số dịch vụ có tùy chọn xử lý đầu vào dài. Không giả định rằng request thành công đồng nghĩa toàn bộ nội dung đã được mô hình sử dụng.

## 4. Chọn chính sách khi đầu vào quá dài

Khi một đoạn vượt giới hạn token, ứng dụng cần có chính sách rõ ràng. Các lựa chọn thường gặp:

| Chính sách | Cách hoạt động | Khi phù hợp |
|---|---|---|
| Từ chối và báo lỗi | Không gửi đầu vào vượt giới hạn; trả lỗi có định danh nguồn | Dữ liệu cần đầy đủ, không được phép mất phần nội dung |
| Chia thành nhiều chunk | Chia văn bản thành các đoạn nhỏ, tạo embedding riêng | Tài liệu dài cần tìm kiếm theo từng phần |
| Cắt theo quy tắc nghiệp vụ | Chỉ giữ phần được xác định là cần thiết | Trường dữ liệu có cấu trúc, giới hạn nội dung có chủ đích |
| Dùng tùy chọn truncate của provider | Để provider xử lý phần vượt giới hạn theo cấu hình | Chỉ khi nghiệp vụ chấp nhận mất nội dung và có cơ chế ghi nhận |

Với hệ thống tri thức hoặc RAG, chia chunk thường là lựa chọn phù hợp hơn vì mỗi vector đại diện cho một đơn vị nội dung cụ thể. Tuy nhiên, chia chunk phải giữ ngữ cảnh và không làm mất các điều kiện quan trọng. Nếu nghiệp vụ yêu cầu mọi nội dung đều được lưu, hãy từ chối hoặc đưa tài liệu vào hàng đợi xử lý lỗi khi không thể chia an toàn.

Không nên âm thầm lấy N ký tự đầu tiên của văn bản để ép vừa giới hạn. Cách đó có thể cắt giữa câu, bỏ mất phần cuối chứa ngoại lệ hoặc điều kiện, và không phản ánh giới hạn token thật của mô hình.

## 5. Đo token trước khi gọi EmbeddingModel

Một bước kiểm tra trước khi gửi giúp phát hiện sớm input vượt giới hạn. Bộ đếm phải dùng tokenizer phù hợp với model. Nếu thư viện tokenizer không có sẵn trong dự án, có thể gọi bộ đếm từ SDK hoặc dịch vụ của provider, hoặc xây dựng adapter riêng.

Ví dụ dưới đây minh họa một cổng kiểm tra độc lập với nhà cung cấp:

~~~java
public interface TokenCounter {
    int countTokens(String text);
}

public record EmbeddingInput(
        String sourceId,
        String text,
        int tokenCount) {
}

public class EmbeddingInputValidator {

    private final TokenCounter tokenCounter;
    private final int maxInputTokens;

    public EmbeddingInputValidator(
            TokenCounter tokenCounter,
            int maxInputTokens) {
        this.tokenCounter = tokenCounter;
        this.maxInputTokens = maxInputTokens;
    }

    public EmbeddingInput validate(String sourceId, String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(
                "Embedding input must not be blank");
        }

        int tokenCount = tokenCounter.countTokens(text);
        if (tokenCount > maxInputTokens) {
            throw new IllegalArgumentException(
                "Input exceeds embedding token limit: "
                    + sourceId + ", tokens=" + tokenCount);
        }

        return new EmbeddingInput(sourceId, text, tokenCount);
    }
}
~~~

**TokenCounter** là abstraction do ứng dụng định nghĩa; cần cài đặt bằng tokenizer tương thích với mô hình thực tế. **maxInputTokens** phải lấy từ cấu hình theo từng model, không dùng một con số cố định cho tất cả nhà cung cấp. Trong môi trường production, exception nên được chuyển thành trạng thái ingest có thể quan sát và xử lý lại, thay vì làm mất cả lô tài liệu.

Khi đã xác thực, ứng dụng mới gửi văn bản tới **EmbeddingModel** hoặc thêm **Document** vào **VectorStore**. Nếu **VectorStore** tự tạo embedding, hãy đặt bước xác thực trước lệnh add để tránh phụ thuộc vào việc backend có tự kiểm tra độ dài hay không.

## 6. Chia chunk theo token và giữ nguyên nguồn

Chunking cần dựa trên số token hoặc một chiến lược có giới hạn token đã được kiểm chứng. Mỗi chunk nên có kích thước thấp hơn giới hạn của model một khoảng dự phòng để dành chỗ cho tiêu đề, nhãn trường hoặc ngữ cảnh được ghép thêm.

Một quy trình chunking an toàn có thể gồm:

1. Chia tài liệu theo cấu trúc tự nhiên như tiêu đề, đoạn văn, mục hoặc hàng bảng.
2. Đếm token từng phần bằng tokenizer của mô hình.
3. Ghép các phần liền kề cho tới khi gần ngưỡng chunk mục tiêu.
4. Nếu một phần riêng lẻ vẫn quá dài, chia nhỏ theo câu hoặc ranh giới phù hợp.
5. Thêm overlap vừa đủ để giữ liên hệ giữa các đoạn khi cần.
6. Đếm lại token sau khi ghép tiêu đề, metadata ngữ nghĩa hoặc prefix.
7. Ghi nhận vị trí chunk trong tài liệu nguồn.

Ví dụ:

~~~text
Tài liệu nguồn: refund-policy.pdf

Chunk 0:
Tiêu đề: Chính sách hoàn tiền
Nội dung: Khách hàng có thể gửi yêu cầu trong vòng bảy ngày...
Metadata: documentId=refund-policy, chunkIndex=0, pageStart=1

Chunk 1:
Tiêu đề: Chính sách hoàn tiền - Điều kiện
Nội dung: Sản phẩm phải còn nguyên trạng và có hóa đơn...
Metadata: documentId=refund-policy, chunkIndex=1, pageStart=1

Chunk 2:
Tiêu đề: Chính sách hoàn tiền - Cách gửi yêu cầu
Nội dung: Khách hàng gửi yêu cầu qua...
Metadata: documentId=refund-policy, chunkIndex=2, pageStart=2
~~~

Các chunk có thể có phần overlap để giữ ngữ cảnh, nhưng không nên lặp quá nhiều vì sẽ tăng số lần tạo embedding, dung lượng lưu trữ và nguy cơ kết quả tìm kiếm trả về nhiều đoạn gần trùng nhau.

### 6.1. Lưu dấu vết vị trí

Mỗi chunk nên lưu metadata như **documentId**, **chunkIndex**, **pageStart**, **pageEnd**, **startOffset**, **endOffset** hoặc định danh tương ứng với định dạng nguồn. Nhờ đó, hệ thống có thể xác định đoạn nào đã được xử lý, phát hiện khoảng trống trong chuỗi chunk và trích dẫn đúng phần tài liệu.

Offset phải dùng cùng quy ước với pipeline tạo văn bản, chẳng hạn chỉ số ký tự Unicode trong chuỗi đã chuẩn hóa hoặc vị trí byte trong nội dung nguồn. Không trộn offset trước và sau khi chuẩn hóa mà không ghi rõ quy ước.

## 7. Phát hiện mất thông tin trước và sau khi tạo embedding

Vector là biểu diễn số có tính nén ngữ nghĩa; không thể nhìn vào một vector đơn lẻ để khôi phục nguyên văn hoặc chứng minh rằng mọi câu trong nguồn đã được nhúng. Do đó, phát hiện mất thông tin cần dựa vào kiểm tra văn bản và dấu vết xử lý, không dựa vào việc quan sát vài thành phần của vector.

### 7.1. Kiểm tra ngay sau trích xuất

Đối chiếu kết quả trích xuất với nguồn:

- Số trang hoặc số bản ghi đã đọc có khớp với nguồn không?
- Có trang rỗng bất thường, đoạn bị lặp hoặc phần văn bản đột ngột kết thúc không?
- Tiêu đề, bảng, danh sách và chú thích có được giữ lại không?
- Có ký tự thay thế, lỗi mã hóa hoặc chuỗi bất thường không?
- Với tài liệu có cấu trúc, số mục hoặc số hàng quan trọng có giảm bất thường không?

Với PDF dạng scan, parser chỉ trích xuất text có thể không lấy được nội dung ảnh. Cần OCR hoặc bước xử lý riêng nếu phần thông tin đó thuộc phạm vi tìm kiếm.

### 7.2. Kiểm tra sau làm sạch và chunking

Ghi lại kích thước và số token ở các giai đoạn:

| Giai đoạn | Thông tin nên ghi |
|---|---|
| Nguồn | Định danh, số trang, số byte hoặc checksum |
| Sau trích xuất | Số ký tự, số đoạn, số trang có text |
| Sau làm sạch | Số ký tự/token, số mục bị loại theo quy tắc |
| Sau chunking | Số chunk, token từng chunk, vị trí bắt đầu/kết thúc |
| Trước khi gửi provider | Model, tokenizer, token count và giới hạn áp dụng |
| Sau khi gửi | Trạng thái request, lỗi, usage nếu provider trả về, số vector nhận được |

Nếu văn bản sau làm sạch ngắn bất thường so với đầu vào, hoặc có khoảng trống lớn giữa các offset chunk, hãy đánh dấu để kiểm tra. Một số phép đo như tỷ lệ ký tự giữ lại hoặc số token trên mỗi trang có thể giúp phát hiện bất thường, nhưng không tự chứng minh nội dung nào đã bị mất. Cần đặt ngưỡng theo từng loại tài liệu và điều tra các trường hợp lệch.

### 7.3. Kiểm tra kết quả từ provider

Nếu API hoặc SDK trả số token đã xử lý, hãy lưu usage và so sánh với số token dự kiến. Nếu provider trả lỗi do input quá dài, ghi nhận lỗi cùng model, sourceId và token count để đưa tài liệu vào quy trình xử lý lại.

Không phải mọi abstraction hoặc provider đều trả usage chi tiết qua cùng một API. Nếu **EmbeddingModel** đang dùng không cung cấp thông tin đó, có thể ghi nhận số token ước lượng trước request, trạng thái thành công/thất bại và số vector trả về. Không được diễn giải một request thành công là bằng chứng tuyệt đối rằng provider đã sử dụng toàn bộ văn bản nếu hành vi cắt ngắn chưa được xác minh.

## 8. Ghi nhận và xử lý trường hợp đầu vào bị cắt

Mỗi lần ingest nên có trạng thái đủ rõ để nhóm vận hành phân biệt:

- **ACCEPTED:** nội dung hợp lệ và nằm trong giới hạn.
- **CHUNKED:** tài liệu dài đã được chia thành các chunk hợp lệ.
- **REJECTED_TOO_LONG:** đầu vào vượt giới hạn và chưa được xử lý.
- **EXTRACTION_INCOMPLETE:** quá trình trích xuất có dấu hiệu thiếu nội dung.
- **PROVIDER_ERROR:** nhà cung cấp từ chối hoặc gặp lỗi khi tạo embedding.
- **EMBEDDED:** đã nhận đủ vector dự kiến và lưu thành công.

Tên trạng thái trên là ví dụ cho mô hình trạng thái nghiệp vụ của ứng dụng, không phải enum có sẵn của Spring AI.

Một bản ghi theo dõi có thể chứa:

~~~json
{
  "sourceId": "refund-policy.pdf",
  "model": "text-embedding-3-small",
  "tokenizer": "provider-compatible-tokenizer",
  "inputTokenCount": 2140,
  "maxInputTokens": 8191,
  "chunkCount": 3,
  "embeddedChunkCount": 3,
  "status": "EMBEDDED",
  "pipelineVersion": "v2"
}
~~~

Các giá trị số trong ví dụ chỉ minh họa cấu trúc log. Giới hạn phải lấy từ tài liệu của model đang dùng. Không ghi toàn bộ văn bản nhạy cảm vào log để điều tra lỗi; ưu tiên source ID, checksum, số liệu, offset và mã lỗi.

Nếu chỉ một chunk thất bại, có thể retry chunk đó theo chính sách retry có giới hạn. Nếu provider báo input quá dài, chia nhỏ lại thay vì retry nguyên văn nhiều lần. Với lỗi xác thực, cấu hình hoặc quota, retry liên tục thường không giải quyết được nguyên nhân.

## 9. Kiểm thử hành vi cắt ngắn của provider

Trước khi đưa một embedding provider vào production, tạo bộ kiểm thử với các input có độ dài tăng dần:

1. Input ngắn hơn nhiều so với giới hạn.
2. Input gần giới hạn.
3. Input vừa vượt giới hạn.
4. Input có tiếng Việt, mã định danh, URL, dấu câu và ký tự Unicode.
5. Input có thông tin quan trọng ở phần đầu, giữa và cuối.

Ghi lại mã trạng thái, loại lỗi, token usage nếu có và số vector trả về. Xác minh provider từ chối, cắt ngắn hay xử lý theo tùy chọn nào. Thực hiện lại khi đổi model, phiên bản SDK, starter hoặc cấu hình.

Để kiểm tra pipeline nội bộ, có thể chèn các dấu mốc nội dung ở đầu, giữa và cuối tài liệu trong môi trường thử nghiệm, sau đó xác minh văn bản sau trích xuất và chunking vẫn chứa đủ các mốc. Cách này giúp phát hiện lỗi ở pipeline văn bản; nó không chứng minh trực tiếp mô hình đã dùng từng token, nên vẫn cần kiểm tra hành vi provider bằng tài liệu và usage mà dịch vụ cung cấp.

## 10. Tối ưu chi phí mà vẫn giữ đủ thông tin

Cắt ngắn đầu vào làm giảm token nhưng có thể loại bỏ thông tin quan trọng. Tăng chunk overlap hoặc thêm quá nhiều tiêu đề cũng làm số token và số vector tăng. Tối ưu cần cân bằng chất lượng truy xuất, chi phí và độ trễ.

Các cách thường hữu ích:

- Loại bỏ header/footer lặp, menu điều hướng và phần boilerplate sau khi xác nhận chúng không mang thông tin cần tìm.
- Giữ tiêu đề và ngữ cảnh ngắn, thay vì ghép toàn bộ cây mục lục vào mọi chunk.
- Chia theo ranh giới câu, đoạn, mục hoặc bảng để hạn chế cắt giữa ý.
- Chọn chunk size và overlap bằng tập truy vấn đại diện.
- Xử lý theo batch trong giới hạn số input và tổng token của provider.
- Không tạo lại embedding nếu nội dung và phiên bản pipeline không thay đổi.
- Lưu checksum hoặc hash nội dung đã chuẩn hóa để phát hiện tài liệu không đổi.
- Theo dõi token trung bình, token tối đa, tỷ lệ lỗi quá giới hạn và chi phí theo nguồn.

Không nên xóa các điều kiện, ngoại lệ, ngày hiệu lực hoặc con số chỉ để giảm token. Trong tài liệu chính sách, hợp đồng hay hướng dẫn kỹ thuật, một câu ngắn ở cuối có thể thay đổi ý nghĩa của toàn bộ quy tắc.

## 11. Quy trình kiểm soát đầu vào đề xuất

Một luồng ingest có thể được tổ chức như sau:

~~~mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Trích xuất văn bản"]
    B --> C["Kiểm tra tính đầy đủ"]
    C -->|Thiếu hoặc lỗi| X["Đánh dấu cần xử lý lại"]
    C -->|Hợp lệ| D["Làm sạch có kiểm soát"]
    D --> E["Chia đoạn theo cấu trúc"]
    E --> F["Đếm token từng chunk"]
    F --> G{"Tất cả chunk trong giới hạn?"}
    G -->|Không| H["Chia nhỏ hoặc từ chối"]
    H --> F
    G -->|Có| I["Tạo embedding"]
    I --> J{"Provider thành công?"}
    J -->|Không| K["Ghi lỗi và retry phù hợp"]
    J -->|Có| L["Lưu vector, text và metadata"]
    L --> M["Đối chiếu số chunk và dấu vết nguồn"]
    M --> N["Đánh dấu hoàn tất"]
~~~

Ở mỗi bước, giữ lại định danh nguồn và phiên bản pipeline. Khi có lỗi, hệ thống có thể xử lý lại đúng tài liệu hoặc chunk mà không phải nạp lại toàn bộ kho tri thức.

## 12. Nguyên tắc triển khai với Spring AI

Khi dùng **EmbeddingModel** và **VectorStore**, nên duy trì các nguyên tắc sau:

1. Lấy giới hạn token theo đúng model và provider; không suy ra từ số ký tự.
2. Dùng tokenizer tương thích để kiểm tra trước khi gửi request.
3. Chia tài liệu dài thành chunk có ranh giới ngữ nghĩa và có khoảng dự phòng dưới giới hạn.
4. Lưu định danh nguồn, vị trí chunk và phiên bản pipeline để truy vết.
5. Kiểm tra văn bản sau trích xuất, làm sạch và chunking để phát hiện mất nội dung.
6. Ghi nhận lỗi provider, usage và số vector nhận được khi thông tin đó khả dụng.
7. Không dùng vector để kết luận rằng văn bản nguồn đã được nhúng đầy đủ; kiểm tra văn bản và dấu vết xử lý.
8. Retry theo nguyên nhân lỗi; chia nhỏ input quá dài thay vì gửi lại cùng input.
9. Đo chất lượng truy xuất sau khi thay đổi tokenizer, model, chunk size hoặc quy tắc làm sạch.

Embedding chỉ có thể đại diện cho nội dung mà pipeline thực sự chuyển tới mô hình. Khi kiểm soát được độ dài theo token, bảo toàn ranh giới chunk và ghi lại dấu vết xử lý, ứng dụng Spring AI có thể phát hiện sớm dữ liệu bị thiếu, xử lý đầu vào vượt giới hạn có chủ đích và giữ chất lượng truy xuất ổn định.
