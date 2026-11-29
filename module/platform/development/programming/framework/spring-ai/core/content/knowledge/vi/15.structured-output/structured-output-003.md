# Biểu diễn danh sách và kiểu lồng nhau bằng kiểu Java phù hợp

Khi model cần trả về nhiều mục hoặc một cấu trúc có nhiều cấp, kiểu Java đích phải mô tả đúng hình dạng dữ liệu mà ứng dụng mong đợi. Một danh sách có thể được biểu diễn bằng `List<T>`, một phần tử có cấu trúc bằng record/DTO, còn dữ liệu lồng nhau được mô tả bằng cách kết hợp các kiểu đó. Với kiểu generic như `List<TicketItem>`, cần giữ thông tin kiểu đầy đủ khi ánh xạ response; chỉ truyền `List.class` sẽ làm mất kiểu phần tử do type erasure của Java.

Spring AI hỗ trợ ánh xạ structured output từ phản hồi model sang kiểu Java thông qua `ChatClient` và các converter. Việc ánh xạ thành công chỉ xác nhận dữ liệu có thể chuyển đổi theo cơ chế đã cấu hình. Ứng dụng vẫn phải kiểm tra số lượng phần tử, trường bắt buộc, kiểu lồng nhau, enum, giá trị số và quy tắc nghiệp vụ trước khi sử dụng.

## 1. Từ JSON mong muốn đến kiểu Java

Trước khi chọn kiểu Java, hãy xác định hình dạng dữ liệu mà tác vụ cần. Ví dụ, một kết quả phân tích ticket có thể là một object chứa danh sách các mục:

```json
{
  "ticketId": "T-1042",
  "category": "technical",
  "items": [
    {
      "title": "Không đăng nhập được",
      "priority": "HIGH",
      "tags": ["login", "account"],
      "evidence": {
        "source": "ticket_text",
        "quote": "Tôi không thể đăng nhập sau khi đặt lại mật khẩu"
      }
    }
  ]
}
```

Một cấu trúc như vậy có object gốc, một danh sách object con, một enum, một danh sách chuỗi và một object lồng sâu hơn. Mô hình Java tương ứng có thể là:

```java
public record TicketAnalysis(
        String ticketId,
        String category,
        List<TicketItem> items) {}

public record TicketItem(
        String title,
        Priority priority,
        List<String> tags,
        Evidence evidence) {}

public record Evidence(
        String source,
        String quote) {}

public enum Priority {
    LOW, MEDIUM, HIGH
}
```

Mỗi thành phần trong JSON có kiểu Java tương ứng. Cấu trúc lồng nhau thể hiện quan hệ dữ liệu trực tiếp và giúp code gọi kết quả dễ đọc hơn so với việc truy cập `Map<String, Object>` ở nhiều tầng.

## 2. Chọn kiểu Java cho từng dạng dữ liệu

| Hình dạng dữ liệu | Kiểu Java thường phù hợp | Lưu ý |
|---|---|---|
| Một object có trường cố định | `record` hoặc DTO class | Dùng khi schema đã biết và có hợp đồng rõ |
| Danh sách phần tử cùng kiểu | `List<T>` | Kiểm tra số lượng và từng phần tử |
| Tập giá trị duy nhất | `Set<T>` | JSON thường biểu diễn dưới dạng array; cần xử lý trùng lặp có chủ đích |
| Danh sách lồng nhau | `List<List<T>>` | Chỉ dùng khi mỗi nhóm thực sự là một danh sách độc lập |
| Object lồng nhau | Record/DTO chứa record/DTO khác | Kiểm tra từng cấp, kể cả object null |
| Giá trị có tập lựa chọn hữu hạn | `enum` | Xác định quy tắc cho giá trị không nhận diện |
| Khóa động, giá trị đồng dạng | `Map<String, T>` | Giới hạn số khóa và kiểm tra tên khóa |
| Số thập phân cần độ chính xác | `BigDecimal` | Phù hợp với tiền hoặc đại lượng cần tránh sai số nhị phân |
| Ngày không kèm giờ | `LocalDate` | Quy định định dạng, thường là ISO `yyyy-MM-dd` |
| Thời điểm có múi giờ | `OffsetDateTime` hoặc `Instant` | Xác định rõ quy ước timezone |

Ưu tiên kiểu biểu diễn đúng ý nghĩa nghiệp vụ. Không chọn `Object` cho mọi trường chỉ để dễ ánh xạ; kiểu quá rộng khiến lỗi chỉ xuất hiện muộn khi code ép kiểu hoặc xử lý dữ liệu.

## 3. Ánh xạ một danh sách phần tử bằng ParameterizedTypeReference

Java dùng type erasure nên tại runtime, `List<TicketItem>` và `List<String>` đều có class runtime là `List`. Nếu chỉ truyền `List.class`, converter không có đủ thông tin để biết phần tử cần được ánh xạ thành `TicketItem` hay `String`.

Với `ChatClient`, dùng `ParameterizedTypeReference<T>` để giữ thông tin kiểu generic:

```java
List<TicketItem> items = chatClient.prompt()
        .system("""
                Trích xuất các vấn đề được nêu trong ticket.
                Trả về một JSON array; mỗi phần tử có title, priority, tags và evidence.
                priority chỉ được là LOW, MEDIUM hoặc HIGH.
                Chỉ dùng bằng chứng có trong nội dung ticket.
                """)
        .user("Ticket: Ứng dụng báo lỗi đăng nhập sau khi đổi mật khẩu.")
        .call()
        .entity(new ParameterizedTypeReference<List<TicketItem>>() {});
```

`ParameterizedTypeReference` giữ lại tham số kiểu thông qua một anonymous subclass. Nhờ đó, converter có thể biết phần tử của danh sách là `TicketItem`. API overload này cần có trong phiên bản Spring AI đang dùng; hãy kiểm tra chữ ký thực tế khi nâng cấp dependency.

Không dùng cách sau nếu cần phần tử có kiểu cụ thể:

```java
// Không đủ thông tin kiểu phần tử cho generic collection
List<?> items = chatClient.prompt()
        .user("Trích xuất các vấn đề trong ticket thành JSON array.")
        .call()
        .entity(List.class);
```

Kết quả `List.class` có thể trở thành danh sách các map hoặc kiểu tổng quát tùy converter. Khi đó code phải tự ép kiểu và dễ gặp lỗi runtime. Dùng type reference giúp ánh xạ rõ ràng hơn và giảm ép kiểu thủ công.

## 4. Biểu diễn object chứa danh sách

Trong nhiều API, một object bao ngoài danh sách hữu ích hơn một JSON array ở root. Object bao ngoài có thể chứa định danh, trạng thái, nguồn và danh sách kết quả.

```java
public record TicketAnalysis(
        String ticketId,
        String category,
        List<TicketItem> items,
        List<String> missingInformation) {}
```

Khi đó có thể ánh xạ trực tiếp bằng class:

```java
TicketAnalysis analysis = chatClient.prompt()
        .system("""
                Phân tích ticket và trả về object gồm ticketId, category,
                items và missingInformation. Không tự tạo dữ kiện còn thiếu.
                """)
        .user("Ticket T-1042: Không đăng nhập được sau khi đặt lại mật khẩu.")
        .call()
        .entity(TicketAnalysis.class);
```

Vì kiểu gốc là một record cụ thể, `TicketAnalysis.class` đã mang đủ thông tin class. Các trường generic bên trong như `List<TicketItem>` có thể được mô tả từ khai báo record và metadata của Jackson/converter. Vẫn cần kiểm tra converter của phiên bản đang dùng đối với cấu trúc generic lồng nhau.

### 4.1. Chọn array root hay object envelope

| Dạng | Khi phù hợp | Hạn chế |
|---|---|---|
| JSON array ở root | Chỉ cần một danh sách đồng nhất | Khó bổ sung metadata cấp kết quả mà không đổi schema |
| Object chứa danh sách | Cần ID, trạng thái, summary hoặc thông tin tổng hợp | Có thêm lớp object và trường cần validate |

Nếu kết quả sẽ được lưu, truy vết hoặc mở rộng về sau, object envelope thường giúp hợp đồng ổn định hơn. Nếu tác vụ thực sự chỉ trả một danh sách đơn giản, array root vẫn phù hợp.

## 5. Biểu diễn kiểu lồng nhau nhiều cấp

Nested type nên phản ánh cấu trúc nghiệp vụ, không chỉ sao chép máy móc mọi cấp JSON. Ví dụ kết quả phân tích sản phẩm gồm thông tin chung, các nhóm đặc điểm và các nhận xét:

```java
public record ProductAnalysis(
        String productName,
        List<FeatureGroup> groups) {}

public record FeatureGroup(
        String groupName,
        List<ProductFeature> features) {}

public record ProductFeature(
        String name,
        String value,
        Evidence evidence) {}

public record Evidence(
        String source,
        String quote) {}
```

JSON tương ứng có object `ProductAnalysis`, mảng `groups`, mỗi nhóm có mảng `features`, và mỗi feature chứa object `evidence`. Khi ánh xạ, converter cần tạo đúng kiểu ở từng cấp.

Sau khi ánh xạ, kiểm tra null và collection ở mọi tầng:

```java
void validate(ProductAnalysis result) {
    if (result == null || result.productName() == null || result.productName().isBlank()) {
        throw new IllegalArgumentException("Thiếu tên sản phẩm");
    }

    if (result.groups() == null || result.groups().isEmpty()) {
        throw new IllegalArgumentException("Phải có ít nhất một nhóm đặc điểm");
    }

    for (FeatureGroup group : result.groups()) {
        if (group == null || group.groupName() == null || group.groupName().isBlank()) {
            throw new IllegalArgumentException("Nhóm đặc điểm không hợp lệ");
        }
        if (group.features() == null || group.features().isEmpty()) {
            throw new IllegalArgumentException("Nhóm phải có ít nhất một đặc điểm");
        }
        for (ProductFeature feature : group.features()) {
            if (feature == null || feature.name() == null || feature.name().isBlank()) {
                throw new IllegalArgumentException("Đặc điểm không có tên");
            }
            if (feature.evidence() == null) {
                throw new IllegalArgumentException("Thiếu bằng chứng cho đặc điểm");
            }
        }
    }
}
```

Ví dụ cố ý kiểm tra từng cấp để cho thấy một object ngoài cùng không null vẫn có thể chứa nhóm null, danh sách null hoặc phần tử thiếu trường. Quy tắc bắt buộc evidence là lựa chọn nghiệp vụ của ví dụ; tác vụ khác có thể cho phép evidence vắng mặt.

## 6. Danh sách lồng nhau và cấu trúc generic phức hợp

Một số bài toán thực sự cần danh sách lồng nhau, ví dụ ma trận lịch học hoặc nhóm các đoạn trích theo tài liệu:

```java
List<List<String>> groupedQuotes = chatClient.prompt()
        .user("Nhóm các câu trích dẫn theo chủ đề và trả về danh sách các nhóm.")
        .call()
        .entity(new ParameterizedTypeReference<List<List<String>>>() {});
```

Kiểu này hợp lệ khi dữ liệu chỉ cần nhóm các chuỗi. Nếu mỗi nhóm có tên, thứ tự hoặc metadata, nên tạo record rõ nghĩa:

```java
public record QuoteGroup(
        String topic,
        List<String> quotes) {}

List<QuoteGroup> groups = chatClient.prompt()
        .user("Nhóm các câu trích dẫn theo chủ đề; mỗi nhóm có topic và quotes.")
        .call()
        .entity(new ParameterizedTypeReference<List<QuoteGroup>>() {});
```

`List<QuoteGroup>` dễ mở rộng hơn `List<List<String>>` khi nghiệp vụ cần thêm nguồn, điểm tin cậy hoặc thứ tự. Tuy nhiên, chỉ tạo cấp lồng nhau khi nó có ý nghĩa; cấu trúc quá sâu khiến prompt dài, schema phức tạp và validation khó bảo trì.

## 7. Dùng enum cho trường có tập giá trị hữu hạn

Nếu một trường chỉ có các giá trị cho phép, enum giúp giới hạn miền dữ liệu trong code:

```java
public enum TicketCategory {
    BILLING,
    TECHNICAL,
    ACCOUNT,
    UNKNOWN
}

public record TicketClassification(
        TicketCategory category,
        boolean urgent,
        String summary) {}
```

Nêu rõ các giá trị enum trong prompt và schema. Model có thể trả chữ thường, nhãn khác hoặc giá trị không tồn tại. Jackson/converter có thể ánh xạ enum theo cấu hình và quy tắc tên; nếu không khớp, conversion có thể thất bại.

Không nên dựa vào việc bật một cấu hình Jackson quá dễ dãi để tự động chuyển mọi chuỗi lạ thành một enum mặc định. Nếu muốn hỗ trợ alias, định nghĩa mapping tường minh và test từng alias. Giá trị không nhận diện nên được xử lý như lỗi dữ liệu hoặc chuyển thành `UNKNOWN` bằng một quy tắc rõ ràng ở tầng chuyển đổi.

## 8. Dùng Map khi khóa thực sự động

`Map<String, T>` phù hợp khi tên khóa không thể biết trước nhưng kiểu giá trị tương đối đồng nhất, ví dụ các chỉ số do model trích xuất:

```java
public record MetricValue(
        BigDecimal value,
        String unit) {}

public record MetricReport(
        Map<String, MetricValue> metrics) {}
```

Nếu tên metric đã biết như `latency`, `throughput` và `errorRate`, một record có trường cụ thể thường an toàn hơn map vì compiler và validation có thể kiểm tra tên trường. Dùng map khi khóa thật sự mở rộng theo dữ liệu.

Với map, cần giới hạn số lượng entry, độ dài key, ký tự hợp lệ và tập key được phép nếu có. Không dùng key do model tạo trực tiếp làm tên cột database, đường dẫn file hoặc tên thuộc tính bảo mật mà không kiểm tra.

## 9. Chọn kiểu số, ngày và giá trị tùy chọn

Kiểu Java nên phản ánh ý nghĩa và độ chính xác:

- Dùng `Integer`/`Long` cho số đếm nguyên, chọn kích thước theo miền giá trị.
- Dùng `BigDecimal` cho tiền, tỷ lệ hoặc số thập phân cần kiểm soát độ chính xác.
- Dùng `Double` khi sai số dấu phẩy động được chấp nhận, ví dụ một số phép đo khoa học.
- Dùng `LocalDate` cho ngày lịch không có giờ.
- Dùng `OffsetDateTime` hoặc `Instant` cho thời điểm, xác định rõ timezone.
- Dùng wrapper như `Integer` thay cho `int` khi cần phân biệt trường thiếu với giá trị 0.

Không dùng primitive nếu `0` là giá trị hợp lệ nhưng cũng cần phân biệt với “model không cung cấp trường”. Primitive không thể mang null; converter có thể gán giá trị mặc định hoặc báo lỗi tùy cơ chế. Wrapper giúp biểu diễn trạng thái thiếu để validation quyết định.

Với ngày tháng, nêu định dạng cụ thể, ví dụ `yyyy-MM-dd` cho `LocalDate` hoặc ISO-8601 có offset cho timestamp. Kiểm tra ngày hợp lệ và miền nghiệp vụ; một chuỗi parse được chưa chắc là ngày có ý nghĩa.

`Optional<T>` có thể hữu ích ở tầng service, nhưng không phải lựa chọn mặc định cho mọi trường DTO được deserialize. Hãy xác minh hỗ trợ của Jackson/converter đang dùng. Trong DTO đầu vào từ model, wrapper nullable hoặc trường tường minh thường dễ kiểm soát hơn; chuyển sang `Optional` sau validation nếu phù hợp.

## 10. Thiết kế DTO cho structured output

DTO/record dành cho model nên nhỏ, rõ và chỉ chứa trường mà model được phép đề xuất. Không dùng entity persistence làm kiểu đích trực tiếp vì entity có thể chứa ID, quyền, quan hệ lazy hoặc trường nội bộ.

Một DTO tốt nên:

- Có tên trường dễ hiểu và thống nhất với prompt.
- Dùng kiểu cụ thể, hạn chế `Object` và raw collection.
- Tách nested record khi nhóm trường có ý nghĩa riêng.
- Dùng enum cho tập giá trị hữu hạn.
- Có quy ước rõ cho trường bắt buộc, tùy chọn và null.
- Giới hạn độ sâu, số phần tử và độ dài chuỗi.
- Không chứa trường mà model không được quyền quyết định.

Ví dụ, model có thể trả `category`, `summary` và `suggestedPriority`. Backend tự gán `ticketId`, `ownerId`, `createdAt` và trạng thái phê duyệt. Không cho model tự tạo những trường do hệ thống sở hữu.

## 11. Mô tả cấu trúc trong prompt và schema

Khi yêu cầu danh sách hoặc kiểu lồng nhau, mô tả rõ:

1. Root là object hay array.
2. Tên trường và kiểu dữ liệu mong muốn.
3. Trường nào bắt buộc, trường nào có thể null hoặc vắng mặt.
4. Kiểu phần tử của mỗi array.
5. Tập giá trị hợp lệ của enum.
6. Số phần tử tối thiểu/tối đa và giới hạn độ dài.
7. Cách biểu diễn khi không có dữ liệu.

Ví dụ chỉ dẫn:

```text
Trả về một JSON object có các trường:
- ticketId: string
- category: một trong BILLING, TECHNICAL, ACCOUNT, UNKNOWN
- items: array tối đa 10 phần tử
  - title: string không rỗng
  - priority: LOW, MEDIUM hoặc HIGH
  - tags: array các string, tối đa 5 phần tử
  - evidence: object gồm source và quote
- missingInformation: array string; dùng [] nếu không thiếu thông tin

Không thêm trường ngoài schema. Không tự tạo dữ kiện không có trong ticket.
```

Nếu provider/model hỗ trợ structured output dựa trên JSON Schema, hãy dùng schema tương ứng thông qua cơ chế Spring AI/provider cung cấp. Schema có thể giúp ràng buộc hình dạng dữ liệu, nhưng không chứng minh nội dung đúng. Nếu chỉ dùng hướng dẫn text, cần chuẩn bị cho trường hợp model trả sai cấu trúc.

## 12. Ánh xạ kiểu generic bằng converter

Ngoài `.entity(...)`, Spring AI cung cấp structured output converter để chuyển nội dung phản hồi thành kiểu đích. `BeanOutputConverter<T>` là một lựa chọn phổ biến khi muốn chủ động tạo format instruction hoặc chuyển đổi text.

Ví dụ minh họa với kiểu generic:

```java
ParameterizedTypeReference<List<TicketItem>> targetType =
        new ParameterizedTypeReference<>() {};

BeanOutputConverter<List<TicketItem>> converter =
        new BeanOutputConverter<>(targetType);

String format = converter.getFormat();

String raw = chatClient.prompt()
        .system("Trích xuất ticket thành danh sách item. " + format)
        .user(ticketText)
        .call()
        .content();

List<TicketItem> items = converter.convert(raw);
```

Constructor nhận `ParameterizedTypeReference` và các method converter cần đối chiếu với phiên bản Spring AI đang dùng. Ví dụ cho thấy cách converter cung cấp hướng dẫn định dạng và chuyển text thành kiểu generic. Nếu dùng `.entity(...)`, Spring AI thực hiện phần chuyển đổi thông qua response specification; không cần tự gọi converter lần nữa.

Chuyển đổi có thể thất bại nếu output không parse được hoặc không khớp kiểu. Bắt lỗi conversion ở tầng phù hợp, ghi nhận loại lỗi và không sử dụng dữ liệu dở dang.

## 13. Validation đệ quy sau khi ánh xạ

Ánh xạ JSON thành object là bước chuyển đổi cú pháp. Validation phải kiểm tra cả cấu trúc lẫn ý nghĩa:

- Object gốc có tồn tại không?
- Danh sách có null, rỗng hoặc quá nhiều phần tử không?
- Phần tử có null hoặc trùng lặp không?
- Nested object có đủ trường bắt buộc không?
- Enum có nằm trong tập cho phép không?
- Số, ngày và chuỗi có nằm trong miền hợp lệ không?
- Các trường có nhất quán với nhau không?
- Dữ kiện có được hỗ trợ bởi input/nguồn được phép không?

Có thể dùng Jakarta Bean Validation với `@Valid`, `@NotNull`, `@NotBlank`, `@Size`, `@DecimalMin` và các constraint phù hợp. Với record, đặt annotation trên component tương ứng và xác minh validation được gọi sau khi ánh xạ. Nếu cần quy tắc liên trường hoặc kiểm tra nguồn bằng chứng, bổ sung validator nghiệp vụ riêng.

Ví dụ:

```java
public record TicketAnalysisDto(
        @NotBlank String ticketId,
        @NotNull TicketCategory category,
        @NotNull @Size(max = 10) List<@NotNull @Valid TicketItemDto> items) {}

public record TicketItemDto(
        @NotBlank @Size(max = 120) String title,
        @NotNull Priority priority,
        @Size(max = 5) List<@NotBlank String> tags,
        @NotNull @Valid EvidenceDto evidence) {}

public record EvidenceDto(
        @NotBlank String source,
        @NotBlank @Size(max = 500) String quote) {}
```

Đoạn code cần dependency Jakarta Validation và một validation provider trong ứng dụng. `@Valid` yêu cầu cascade validation xuống object con; nếu thiếu, constraint ở cấp nested có thể không được thực thi. Hãy gọi validator rõ ràng sau khi ánh xạ hoặc tích hợp với validation flow của Spring.

## 14. Xử lý lỗi ánh xạ và dữ liệu thiếu

Các lỗi thường gặp:

| Lỗi | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không parse được JSON | Model thêm markdown hoặc văn bản ngoài JSON | Dùng structured output/schema phù hợp; ghi nhận lỗi conversion |
| Danh sách có phần tử sai kiểu | Schema hoặc hướng dẫn không rõ | Kiểm tra type reference và kiểu phần tử |
| Enum không nhận diện | Model trả nhãn ngoài enum | Từ chối hoặc mapping alias rõ ràng |
| Nested object null | Model bỏ trường hoặc dữ liệu không đủ | Xác định trường có bắt buộc không; validate theo nghiệp vụ |
| Trường số sai định dạng | Model trả chuỗi hoặc giá trị không hợp lệ | Dùng kiểu phù hợp và converter được cấu hình rõ |
| Danh sách quá dài | Prompt không giới hạn số phần tử | Kiểm tra `@Size`/giới hạn nghiệp vụ |
| Trường không nhất quán | Các giá trị mâu thuẫn về ý nghĩa | Kiểm tra liên trường hoặc đối chiếu input |

Không tự thay mọi lỗi thành danh sách rỗng hoặc object mặc định. Làm vậy có thể khiến ứng dụng hiểu nhầm rằng model đã xử lý thành công nhưng không tìm thấy dữ liệu. Dùng trạng thái lỗi riêng, retry có giới hạn khi phù hợp hoặc chuyển người xử lý.

Nếu một trường có thể thiếu hợp lệ, biểu diễn rõ trong DTO và quy định cách xử lý. Ví dụ `missingInformation` có thể là danh sách rỗng; `evidence` có thể nullable chỉ khi nghiệp vụ cho phép. Tránh dùng cùng một giá trị cho cả “không có dữ liệu” và “model không tạo được dữ liệu”.

## 15. Kiểm thử collection và nested types

Nên tách test thành nhiều lớp:

1. **Mapping test:** dùng JSON fixture để kiểm tra converter ánh xạ danh sách và nested object đúng kiểu.
2. **Generic type test:** xác minh `ParameterizedTypeReference<List<T>>` giữ đúng kiểu phần tử và cấu trúc lồng nhau.
3. **Validation test:** kiểm tra list null/rỗng/quá dài, phần tử null, nested field thiếu, enum lạ và giá trị số sai.
4. **Prompt/schema test:** kiểm tra chỉ dẫn nêu đúng root type, tên trường, kiểu phần tử và giới hạn.
5. **Integration test:** gọi provider thật có kiểm soát để xác minh structured output hoạt động trên model/endpoint đích.
6. **Evaluation test:** đánh giá độ chính xác và tính đầy đủ của từng item trên bộ input đại diện.

Ví dụ JSON fixture nên bao gồm trường hợp bình thường, danh sách rỗng, nhiều phần tử, nested object nhiều cấp, trường tùy chọn vắng mặt và dữ liệu không hợp lệ. Unit test mapping/validation không cần API key hoặc mạng.

Với output không tất định, không so khớp toàn bộ JSON theo chuỗi nếu thứ tự key hoặc khoảng trắng không phải yêu cầu. Parse thành object rồi so sánh giá trị, số phần tử, enum, trường bắt buộc và quy tắc nghiệp vụ. Với nội dung tự do bên trong từng item, dùng rubric hoặc tiêu chí nội dung.

## 16. Bài thực hành: phân tích ticket thành danh sách nested items

Xây dựng chức năng phân tích ticket hỗ trợ thành `TicketAnalysis`:

1. Tạo record gốc gồm `ticketId`, `category`, `items` và `missingInformation`.
2. Tạo `TicketItem` gồm `title`, enum `priority`, `tags` và nested `Evidence`.
3. Viết prompt quy định root object, kiểu từng trường, giới hạn tối đa 10 items và 5 tags mỗi item.
4. Dùng `.entity(TicketAnalysis.class)` để ánh xạ kết quả.
5. Validate object gốc, từng item, enum, evidence và giới hạn collection.
6. Tạo test với JSON hợp lệ, enum lạ, evidence null, item null và danh sách quá dài.
7. Tạo một bài test riêng ánh xạ `List<TicketItem>` bằng `ParameterizedTypeReference`.
8. Chạy integration test với model/provider được cấu hình và đánh giá độ chính xác của danh sách trên bộ ticket giả lập.

Bài thực hành hoàn thành khi ứng dụng nhận được kiểu Java đúng cấu trúc, phát hiện dữ liệu thiếu hoặc sai ở mọi cấp và chỉ dùng kết quả sau khi validation đạt.

## 17. Checklist tự đánh giá

- [ ] Tôi chuyển được JSON object/array thành record, DTO, List và nested types phù hợp.
- [ ] Tôi hiểu vì sao raw `List.class` không giữ kiểu phần tử generic.
- [ ] Tôi dùng `ParameterizedTypeReference` khi ánh xạ collection generic nếu API hỗ trợ.
- [ ] Tôi phân biệt array root với object envelope chứa danh sách.
- [ ] Tôi chọn enum, Map, BigDecimal và kiểu ngày theo ý nghĩa dữ liệu.
- [ ] Tôi thiết kế DTO riêng cho model thay vì dùng entity persistence.
- [ ] Tôi mô tả rõ schema, kiểu phần tử, giới hạn và cách biểu diễn dữ liệu thiếu.
- [ ] Tôi validate đệ quy từng collection và nested object.
- [ ] Tôi phân biệt lỗi parse, lỗi mapping và lỗi nghiệp vụ.
- [ ] Tôi có mapping, generic type, validation, integration và evaluation test.

Khi hoàn thành checklist, người học có thể biểu diễn danh sách và cấu trúc lồng nhau bằng kiểu Java có ý nghĩa, ánh xạ generic chính xác và kiểm tra dữ liệu ở mọi cấp trước khi đưa structured output vào quy trình nghiệp vụ.
