# Giới hạn của chuyển đổi đối tượng khi JSON chưa được nhận đủ

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích vì sao một chunk streaming thường chưa phải JSON hoàn chỉnh.
- Phân biệt ranh giới chunk, ranh giới token và ranh giới của một tài liệu JSON.
- Chuyển nội dung streaming thành đối tượng Java sau khi luồng hoàn tất.
- Giới hạn kích thước dữ liệu tích lũy và xử lý luồng bị lỗi hoặc bị hủy.
- Nhận biết khi nào cần parser tăng dần hoặc định dạng record có framing.
- Validate object sau khi parse và tránh sử dụng dữ liệu chưa hoàn chỉnh trong nghiệp vụ.

## Vấn đề: JSON được sinh dần nhưng object cần đầy đủ

Structured output thường được dùng khi ứng dụng cần một object có các trường rõ ràng, chẳng hạn thông tin hóa đơn, phân loại ticket hoặc kết quả trích xuất tài liệu. Với lời gọi đồng bộ, ứng dụng nhận phản hồi sau khi model hoàn tất, rồi có thể chuyển nội dung thành kiểu Java.

Streaming hoạt động khác. Model phát nội dung thành nhiều phần theo thời gian. Một JSON object có thể được chia qua nhiều chunk: chunk đầu chỉ chứa dấu mở và một trường, chunk tiếp theo chứa một phần chuỗi, chunk sau nữa mới đóng object. Tại thời điểm nhận chunk đầu, dữ liệu chưa đủ để deserialize thành object hoàn chỉnh.

Ví dụ model dự định tạo:

```json
{
  "invoiceNumber": "INV-2026-015",
  "currency": "VND",
  "totalAmount": 1250000,
  "needsReview": false
}
```

Nhưng stream có thể phát các phần như sau:

```text
Chunk 1: { "invoiceNumber": "INV-
Chunk 2: 2026-015", "currency": "V
Chunk 3: ND", "totalAmount": 1250
Chunk 4: 000, "needsReview": false
Chunk 5: }
```

Đây chỉ là ví dụ minh họa. Ranh giới chunk thực tế do provider, giao thức truyền tải và adapter quyết định. Chunk không nhất thiết tương ứng với một token, một trường JSON, một dòng hoặc một ký tự hoàn chỉnh.

Nếu gọi JSON parser với từng chunk riêng lẻ, phần lớn lần gọi sẽ thất bại vì dữ liệu chưa tạo thành một tài liệu JSON hợp lệ. Nếu cố chuyển đổi ngay khi thấy một vài trường, ứng dụng có thể nhận object thiếu dữ liệu và vô tình coi đó là kết quả hoàn chỉnh.

## Vì sao không thể parse từng chunk như một JSON độc lập?

JSON là một định dạng tài liệu có cấu trúc lồng nhau. Một object chỉ hoàn chỉnh khi tất cả dấu ngoặc, chuỗi, giá trị và dấu phân cách cần thiết đã được nhận đủ.

Các trường hợp chunk có thể bị chia ở vị trí bất kỳ:

- Giữa tên trường, ví dụ `"invoiceN` và `umber"`.
- Giữa hai ký tự của một chuỗi, kể cả chuỗi escape như `\\u` và các chữ số tiếp theo.
- Giữa phần nguyên và phần thập phân của một số.
- Giữa một giá trị boolean, ví dụ `tru` và `e`.
- Giữa dấu mở và dấu đóng của object hoặc array lồng nhau.
- Ngay trước dấu phẩy hoặc dấu đóng cuối cùng.

Vì vậy, những cách làm sau không an toàn:

- Gọi `ObjectMapper.readValue(chunk, Dto.class)` cho từng chunk.
- Ghép object bằng cách nối các trường theo vị trí chuỗi.
- Dùng regex để tìm tên trường và giá trị trong đoạn text chưa hoàn chỉnh.
- Coi `}` đầu tiên là dấu kết thúc toàn bộ JSON; dấu này có thể đóng một object lồng nhau hoặc xuất hiện trong chuỗi.
- Giả định một chunk tương ứng với một token hoặc một dòng.

Đợi đến khi luồng hoàn tất bình thường rồi parse toàn bộ JSON là cách đơn giản và an toàn hơn cho một JSON document duy nhất.

## Phân biệt các mốc hoàn tất

Có một số mốc khác nhau cần phân biệt:

| Mốc | Ý nghĩa | Có thể deserialize object chưa? |
|---|---|---|
| Nhận được chunk đầu | Model bắt đầu phát nội dung. | Chưa, trừ khi giao thức có record độc lập đã hoàn chỉnh. |
| Nhận được một trường JSON | Một phần dữ liệu có thể đã đọc được. | Chưa nên tạo object nghiệp vụ hoàn chỉnh. |
| Nhận dấu đóng object | Có thể đã thấy dấu đóng, nhưng chưa chắc toàn bộ stream đã kết thúc hợp lệ hoặc không có nội dung thừa. | Cần chờ và kiểm tra tài liệu đầy đủ theo hợp đồng. |
| Stream hoàn tất bình thường | Publisher phát `onComplete` sau toàn bộ dữ liệu. | Có thể parse toàn bộ tài liệu rồi validate. |
| Stream lỗi hoặc bị cancel | Không nhận được một kết quả hoàn chỉnh theo luồng bình thường. | Không được coi phần đã nhận là object hoàn chỉnh. |

Việc nhìn thấy dấu `}` không đủ để chứng minh request đã hoàn tất. Có thể còn dữ liệu thừa, nhiều object ngoài dự kiến hoặc lỗi xảy ra ngay sau đó. Với một JSON object duy nhất, hãy đợi stream hoàn tất, sau đó parse và xác minh chỉ có đúng nội dung theo hợp đồng.

## Phân biệt `call().entity(...)` và streaming

Với lời gọi đầy đủ, Spring AI có thể chuyển phản hồi thành kiểu Java sau khi model trả kết quả:

```java
InvoiceExtraction invoice = chatClient.prompt()
    .system("Trích xuất thông tin hóa đơn theo cấu trúc InvoiceExtraction.")
    .user(invoiceText)
    .call()
    .entity(InvoiceExtraction.class);
```

`call()` chờ kết quả hoàn chỉnh; `entity(...)` chuyển output thành kiểu Java theo converter của Spring AI. Ứng dụng vẫn cần validate object sau khi chuyển đổi.

Với streaming, API thường được dùng để nhận text hoặc response event theo từng phần:

```java
Flux<String> chunks = chatClient.prompt()
    .system("Chỉ trả về một JSON object theo schema đã mô tả.")
    .user(invoiceText)
    .stream()
    .content();
```

`Flux<String>` chứa các đoạn nội dung, không phải một chuỗi JSON hoàn chỉnh ở từng phần tử. Không nên giả định có thể gọi `entity(InvoiceExtraction.class)` trên từng chunk. Hãy chọn rõ mục tiêu: hiển thị text dần dần, hoặc tích lũy rồi chuyển đổi thành object khi hoàn tất.

## Cách đơn giản: tích lũy chunk rồi deserialize

Với một JSON object có kích thước giới hạn, có thể tích lũy các chunk vào buffer trong một subscription. Khi publisher hoàn tất, chuyển toàn bộ chuỗi thành kiểu Java.

Ví dụ định nghĩa DTO:

```java
public record InvoiceExtraction(
    @NotBlank String invoiceNumber,
    @NotNull LocalDate invoiceDate,
    @NotBlank String currency,
    @NotNull @DecimalMin("0.00") BigDecimal totalAmount,
    boolean needsReview
) {}
```

Service thu thập toàn bộ text:

```java
@Service
public class InvoiceExtractionService {

    private static final int MAX_JSON_CHARS = 20_000;

    private final ChatClient chatClient;
    private final ObjectMapper objectMapper;
    private final Validator validator;

    public InvoiceExtractionService(
        ChatClient chatClient,
        ObjectMapper objectMapper,
        Validator validator
    ) {
        this.chatClient = chatClient;
        this.objectMapper = objectMapper;
        this.validator = validator;
    }

    public Mono<InvoiceExtraction> extract(String invoiceText) {
        return chatClient.prompt()
            .system("""
                Trích xuất thông tin hóa đơn.
                Chỉ trả về một JSON object hợp lệ, không dùng Markdown fence.
                Không tự suy đoán trường không đọc được; đặt needsReview=true.
                """)
            .user(invoiceText)
            .stream()
            .content()
            .collect(
                StringBuilder::new,
                (buffer, chunk) -> {
                    if (buffer.length() + chunk.length() > MAX_JSON_CHARS) {
                        throw new IllegalStateException("JSON output vượt giới hạn");
                    }
                    buffer.append(chunk);
                }
            )
            .map(StringBuilder::toString)
            .map(this::parseAndValidate);
    }

    private InvoiceExtraction parseAndValidate(String json) {
        try {
            InvoiceExtraction value = objectMapper
                .readerFor(InvoiceExtraction.class)
                .with(DeserializationFeature.FAIL_ON_TRAILING_TOKENS)
                .readValue(json);

            Set<ConstraintViolation<InvoiceExtraction>> violations =
                validator.validate(value);

            if (!violations.isEmpty()) {
                throw new InvalidAiOutputException("Invoice data không hợp lệ");
            }
            return value;
        } catch (JsonProcessingException ex) {
            throw new InvalidAiOutputException("Model trả về JSON không hợp lệ", ex);
        }
    }
}
```

Ví dụ giả định ứng dụng đã cấu hình Jackson `ObjectMapper`, Bean Validation `Validator` và exception `InvalidAiOutputException`. Cần import các kiểu Java, Reactor, Spring AI, Jackson và Validation tương ứng.

Điểm quan trọng trong pipeline:

1. `.stream().content()` phát các phần text.
2. `collect(...)` tích lũy chunk trong một buffer riêng cho subscription.
3. Publisher chỉ phát giá trị tổng hợp khi stream hoàn tất bình thường.
4. `.map(this::parseAndValidate)` parse toàn bộ JSON và kiểm tra object.
5. Nếu upstream lỗi hoặc bị cancel, bước parse không được chạy như một lần hoàn tất thành công.

Giới hạn `MAX_JSON_CHARS` bảo vệ ứng dụng khỏi tích lũy một response quá lớn. Đây là giới hạn ký tự của ứng dụng, không phải giới hạn token của model. Nên cấu hình thêm giới hạn đầu ra ở provider nếu có hỗ trợ.

## Vì sao phải đợi stream hoàn tất bình thường?

`collect(...)` của Reactor phát kết quả khi upstream hoàn tất. Nếu upstream phát lỗi, `Mono` tổng hợp cũng lỗi và không phát chuỗi đã tích lũy như một kết quả thành công. Nếu subscription bị hủy, pipeline dừng và không tạo object hoàn chỉnh.

Điều này giúp phân biệt ba trạng thái:

- **Hoàn tất:** có đủ nội dung để thử parse.
- **Lỗi:** request không tạo ra tài liệu hoàn chỉnh; chuyển sang xử lý lỗi.
- **Cancel:** người dùng hoặc hệ thống đã dừng luồng; phần dữ liệu đã nhận chỉ là nội dung dở dang.

Không nên bắt lỗi rồi parse phần buffer còn lại như thể đó là kết quả thành công. Nếu nghiệp vụ muốn giữ dữ liệu một phần để debug, hãy lưu nó với trạng thái `INCOMPLETE` và áp dụng chính sách bảo mật, thời hạn lưu phù hợp.

## Kiểm tra JSON có đúng một tài liệu hay không

Ngay cả khi parse thành công, ứng dụng nên bảo đảm response phù hợp hợp đồng:

- Không có Markdown code fence ngoài JSON nếu API mong đợi JSON thuần.
- Không có lời dẫn hoặc giải thích trước/sau object.
- Không có nhiều object nối tiếp khi chỉ mong đợi một object.
- Không có trường bắt buộc bị thiếu hoặc giá trị null ngoài dự kiến.
- Không có giá trị enum, số, ngày hoặc tiền tệ ngoài miền cho phép.

Jackson thường báo lỗi khi nội dung không thể ánh xạ đúng kiểu. Nếu cấu hình parser cho phép bỏ qua trailing token, hãy cân nhắc bật chế độ từ chối nội dung thừa cho hợp đồng một object. Không tự cắt chuỗi từ ký tự `{` đầu tiên đến `}` cuối cùng để “sửa” output; cách đó có thể che giấu dữ liệu thừa hoặc nội dung không an toàn.

## JSON parse được chưa chắc dữ liệu đúng

Chuyển đổi thành object chỉ xác nhận rằng nội dung có thể được ánh xạ vào kiểu Java ở mức converter. Cần kiểm tra thêm:

| Lớp kiểm tra | Ví dụ |
|---|---|
| Cú pháp | JSON parse thành công. |
| Cấu trúc | Có `invoiceNumber`, `currency`, `totalAmount` và các trường cần thiết. |
| Kiểu dữ liệu | Ngày parse thành `LocalDate`, số tiền thành `BigDecimal`. |
| Miền giá trị | Số tiền không âm; currency thuộc danh sách mã được hỗ trợ. |
| Nhất quán | Ngày hóa đơn hợp lệ; tổng tiền khớp dữ liệu nguồn nếu có thể đối chiếu. |
| Căn cứ | Model không tự bịa số hóa đơn hoặc số tiền không đọc được. |
| Quyền nghiệp vụ | Không tự động thanh toán hoặc ghi sổ chỉ dựa trên kết quả model. |

Có thể dùng `@NotBlank`, `@NotNull`, `@PositiveOrZero`, `@Size` và các validator tùy chỉnh. Những kiểm tra cần dữ liệu có thẩm quyền, như xác minh giao dịch, phải gọi hệ thống nguồn.

## Giới hạn bộ nhớ và độ dài đầu ra

Tích lũy toàn bộ JSON làm cho việc parse đơn giản, nhưng cần giới hạn kích thước. Nếu model sinh một object rất lớn hoặc không dừng, `StringBuilder` có thể tiếp tục tăng.

Các biện pháp nên áp dụng:

- Đặt giới hạn token đầu ra bằng options của provider nếu model hỗ trợ.
- Đặt giới hạn ký tự hoặc byte trong buffer ở tầng ứng dụng.
- Đặt timeout cho toàn bộ request và xử lý cancellation.
- Giới hạn số stream đồng thời theo hệ thống hoặc tenant.
- Không dùng `cache()`, `replay()` hoặc nhiều subscription chỉ để lấy lại cùng nội dung nếu điều đó có thể gọi model nhiều lần hoặc giữ dữ liệu lâu.
- Chỉ lưu response đầy đủ sau khi parse và validate thành công; nếu lưu phần dở dang, phải gắn trạng thái riêng.

Kích thước chuỗi Java được tính theo đơn vị UTF-16 code unit, không phải byte UTF-8 hoặc token. Nếu giới hạn được định nghĩa theo byte, cần đo kích thước sau mã hóa UTF-8. Nếu giới hạn theo token, cần dùng tokenizer/ước lượng phù hợp với model.

## Khi nào cần parser tăng dần?

Với một JSON object duy nhất và kích thước vừa phải, tích lũy rồi parse thường dễ hiểu và dễ kiểm thử. Parser tăng dần chỉ cần thiết khi:

- JSON rất lớn và không thể giữ toàn bộ trong bộ nhớ.
- Ứng dụng cần xử lý từng phần tử của một mảng lớn ngay khi đủ dữ liệu.
- Giao thức đầu ra được thiết kế để cho phép tiêu thụ từng record độc lập.
- Yêu cầu độ trễ buộc ứng dụng phải xử lý trường dữ liệu trước khi toàn bộ tài liệu kết thúc.

Parser tăng dần phải giữ trạng thái cú pháp giữa các chunk. Nó cần hiểu chuỗi, escape, object lồng nhau, array, số và token chưa hoàn tất. Không thể thay thế bằng cách parse từng chunk độc lập.

Với Jackson, có API streaming/token parser và non-blocking parser cho các trường hợp phù hợp. Cách sử dụng non-blocking parser cần quản lý byte feeder, trạng thái parser và dữ liệu chưa đủ để tạo token. Chỉ triển khai khi đã có lý do rõ ràng và test kỹ với chunk bị chia ở mọi vị trí có thể.

Ngay cả khi parser phát hiện được một trường sớm, ứng dụng vẫn cần xác định trường đó đã đủ tin cậy để dùng chưa. Một object chỉ nên được commit vào nghiệp vụ khi toàn bộ record đã hoàn chỉnh và vượt qua validation.

## Một lựa chọn khác: NDJSON hoặc record có framing

Nếu use case thực sự cần nhiều kết quả độc lập theo thời gian, có thể thiết kế giao thức đầu ra thành các JSON record riêng, ví dụ JSON Lines (NDJSON): mỗi dòng là một JSON object hoàn chỉnh.

```text
{"type":"progress","step":"extracting"}
{"type":"field","name":"invoiceNumber","value":"INV-2026-015"}
{"type":"field","name":"totalAmount","value":1250000}
{"type":"complete","needsReview":false}
```

Với framing theo dòng, ứng dụng tích lũy chunk cho đến khi nhận dấu xuống dòng, rồi parse từng record hoàn chỉnh. Một dòng cũng có thể bị chia qua nhiều chunk, vì vậy vẫn phải giữ buffer cho dòng hiện tại. Không parse ngay từng chunk như một dòng độc lập.

Model không mặc nhiên bảo đảm NDJSON hợp lệ chỉ vì prompt yêu cầu. Cần xác định schema cho từng loại event, kiểm tra thứ tự, từ chối record thiếu trường và có cách kết thúc rõ ràng. Nếu provider có hỗ trợ constrained output cho từng record, hãy xác minh khả năng thực tế trước khi phụ thuộc vào nó.

Đối với ứng dụng web, một phương án khác là để server tự tạo SSE event có kiểu `chunk`, `complete` và `error`. Nội dung model có thể được gửi trong event `chunk`, còn event `complete` chỉ được phát sau khi server đã parse và validate object. Đây là giao thức do ứng dụng thiết kế, không phải định dạng tự động có sẵn từ model.

## Không subscribe hai lần để vừa hiển thị vừa parse

Một `Flux` từ lời gọi model thường là publisher có thể kích hoạt request khi được subscribe. Nếu gọi `subscribe()` để hiển thị chunk rồi lại gọi `collect(...)` trên cùng pipeline, ứng dụng có thể tạo hai subscription và thực hiện hai lần gọi model.

Không nên viết theo kiểu:

```java
Flux<String> chunks = chatClient.prompt()
    .user(promptText)
    .stream()
    .content();

chunks.subscribe(ui::sendChunk);
chunks.collectList().subscribe(this::parseAll);
```

Đoạn code trên có thể kích hoạt hai lần thực thi upstream. Nếu cần vừa phát nội dung xem trước vừa tích lũy để parse, hãy thiết kế một pipeline duy nhất có một subscription và phân phối các event từ cùng nguồn, hoặc để client chỉ hiển thị text còn server tích lũy trong cùng luồng trước khi phát event hoàn tất.

Không dùng `share()` hoặc `cache()` một cách máy móc để tránh gọi lại model. Chúng thay đổi vòng đời và cách chia sẻ dữ liệu, có thể khiến stream bị giữ trong bộ nhớ hoặc không hỗ trợ subscriber đến muộn như mong đợi. Chỉ dùng khi đã xác định rõ semantics, cancellation và giới hạn cache.

## Xử lý lỗi, retry và kết quả dở dang

Các lỗi có thể xảy ra trước hoặc sau khi đã nhận một số chunk:

- Provider timeout hoặc ngắt kết nối.
- Rate limit hoặc lỗi xác thực.
- Stream bị hủy bởi client.
- Vượt giới hạn buffer của ứng dụng.
- Model kết thúc do giới hạn token và JSON bị cắt.
- Luồng hoàn tất nhưng JSON sai cú pháp hoặc sai schema.

Phân loại lỗi trước khi xử lý:

| Trường hợp | Hành vi đề xuất |
|---|---|
| Lỗi mạng tạm thời trước khi phát nội dung | Có thể retry có giới hạn với backoff. |
| Lỗi sau khi đã phát một phần JSON | Đánh dấu chưa hoàn tất; không parse thành object thành công. |
| Client cancel | Dừng subscription; không lưu phần dở dang như kết quả cuối. |
| Buffer vượt giới hạn | Dừng stream và trả trạng thái vượt giới hạn. |
| JSON sai sau khi stream hoàn tất | Ghi nhận lỗi định dạng; có thể yêu cầu chạy lại theo chính sách giới hạn. |
| JSON hợp lệ nhưng sai nghiệp vụ | Từ chối hoặc chuyển review; không retry vô hạn cùng một prompt. |

Không retry âm thầm sau khi đã gửi một phần JSON đến client. Nếu retry tạo ra một object mới, client có thể ghép phần đầu của lần cũ với phần sau của lần mới. Nếu cần thử lại, hãy tạo một generation/request ID mới và thông báo rõ luồng trước đã thất bại.

## Kiểm thử chuyển đổi JSON từ streaming

Unit test nên dùng các chunk giả để mô phỏng nhiều cách chia dữ liệu:

1. JSON hoàn chỉnh trong một chunk.
2. JSON bị chia giữa tên trường.
3. JSON bị chia giữa hai ký tự của chuỗi.
4. JSON bị chia trong escape sequence.
5. JSON có object và array lồng nhau.
6. Chunk cuối bị thiếu dấu đóng.
7. Stream phát lỗi sau một số chunk.
8. Stream bị cancel trước khi hoàn tất.
9. Kích thước vượt giới hạn buffer.
10. JSON parse được nhưng thiếu trường hoặc sai miền giá trị.

Ví dụ kiểm tra pipeline Reactor bằng `StepVerifier`:

```java
Flux<String> chunks = Flux.just(
    "{\"invoiceNumber\":\"INV-",
    "2026-015\",\"currency\":\"VND\",",
    "\"totalAmount\":1250000,\"needsReview\":false}"
);

StepVerifier.create(parseInvoice(chunks))
    .assertNext(invoice -> {
        assertThat(invoice.invoiceNumber()).isEqualTo("INV-2026-015");
        assertThat(invoice.totalAmount()).isEqualByComparingTo("1250000");
    })
    .verifyComplete();
```

Test này kiểm tra việc ghép các chunk bị chia ở vị trí bất kỳ trước khi parse. Cần có test riêng xác minh stream lỗi hoặc cancel không phát object và buffer overflow được xử lý đúng.

Integration test với provider thật cần kiểm tra:

- Stream có hoàn tất bình thường và phát đủ JSON không.
- Provider có thêm code fence hoặc lời dẫn dù prompt yêu cầu JSON thuần không.
- Finish reason có cho biết output bị cắt không.
- Metadata cuối có sẵn hay không.
- Kích thước response thực tế có nằm trong giới hạn.

Không so sánh nguyên văn JSON của model như một hằng số trong mọi lần chạy. Hãy parse và kiểm tra trường, miền giá trị, trạng thái thiếu dữ liệu và căn cứ theo bộ tình huống đại diện.

## Bảo mật khi xử lý JSON từ model

JSON có cấu trúc không đồng nghĩa dữ liệu đáng tin cậy. Trước khi dùng object trong nghiệp vụ:

- Kiểm tra mọi trường và giới hạn độ dài.
- Dùng enum/allowlist cho giá trị hữu hạn.
- Không dùng chuỗi model sinh ra làm SQL, shell command hoặc biểu thức thực thi.
- Xác minh các dữ kiện nhạy cảm bằng hệ thống có thẩm quyền.
- Kiểm tra quyền người dùng trước khi lưu hoặc thực hiện hành động.
- Không log toàn bộ JSON nếu có dữ liệu cá nhân hoặc bí mật.
- Giới hạn buffer để tránh response lớn gây tiêu thụ bộ nhớ quá mức.

Prompt injection có thể xuất hiện trong văn bản nguồn được đưa vào model. Chỉ dẫn yêu cầu JSON đúng schema không ngăn model làm theo nội dung độc hại trong dữ liệu nguồn. Backend phải kiểm soát tool, dữ liệu truy xuất và hành động nghiệp vụ.

## Checklist triển khai

- [ ] Xác định đầu ra là một JSON document hay nhiều record độc lập.
- [ ] Không parse từng chunk như một JSON hoàn chỉnh.
- [ ] Chỉ parse JSON document sau khi stream hoàn tất bình thường.
- [ ] Giới hạn ký tự/byte/token và số stream đồng thời.
- [ ] Phân biệt lỗi, cancel và hoàn tất bình thường.
- [ ] Không lưu phần dở dang như object đã hoàn tất.
- [ ] Validate schema, miền giá trị và quy tắc nghiệp vụ sau parse.
- [ ] Nếu cần incremental parsing, dùng parser có trạng thái hoặc framing rõ ràng.
- [ ] Không subscribe nhiều lần ngoài chủ đích trên cùng lời gọi model.
- [ ] Có test cho chunk split, JSON sai, overflow, error và cancellation.

## Ghi nhớ

- Chunk streaming không phải JSON document độc lập; ranh giới chunk có thể nằm giữa bất kỳ ký tự hoặc token nào.
- Với một JSON object duy nhất, cách đơn giản là tích lũy có giới hạn rồi parse sau khi stream hoàn tất bình thường.
- `ChatClient.call().entity(...)` chuyển phản hồi đầy đủ; `stream().content()` phát các phần text và không tự tạo object hoàn chỉnh ở từng chunk.
- Luồng lỗi hoặc bị cancel không được coi phần đã nhận là kết quả thành công.
- JSON parse được vẫn cần kiểm tra schema, miền giá trị, tính nhất quán và căn cứ.
- Parser tăng dần cần giữ trạng thái cú pháp; NDJSON cần framing theo record và vẫn phải buffer phần dòng chưa hoàn tất.
- Giới hạn bộ nhớ, tránh subscribe trùng, retry có kiểm soát và kiểm thử các vị trí chunk bị chia.
