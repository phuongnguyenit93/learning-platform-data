# Spring MVC binding và unknown field

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, Spring MVC binding là ranh giới nơi dữ liệu request được chuyển thành object Java. Tên field, kiểu dữ liệu, property path và giá trị đều có thể do client kiểm soát. Nếu bind trực tiếp request vào JPA entity hoặc domain object, client có thể gửi thêm field mà giao diện không hiển thị như role, ownerId, tenantId, status, approved hoặc passwordHash. Đây là nhóm lỗi thường được gọi là mass assignment hoặc over-posting.

Thiết kế an toàn cần định nghĩa rõ object nào được phép nhận dữ liệu cho từng operation, field nào được bind, cách xử lý field không biết và field bị cấm, giới hạn binding lồng nhau, cùng cách chuyển DTO đã kiểm tra sang domain command. Trong Spring MVC, cần phân biệt binding form/query qua WebDataBinder với JSON body được deserialize bởi HttpMessageConverter như Jackson. Hai đường đi này có cơ chế xử lý unknown field khác nhau; cấu hình WebDataBinder không tự động kiểm soát unknown JSON properties.

Bài học tập trung vào `@ModelAttribute`, `WebDataBinder`, `@InitBinder`, `BindingResult`, `@RequestBody`, Jackson, DTO allowlist, validation và kiểm thử. Mục tiêu là để client chỉ thay đổi đúng dữ liệu mà endpoint cho phép, không thể ghi đè trạng thái do server quản lý hoặc làm binding tiêu tốn tài nguyên quá mức.

## 1. Binding là trust boundary

Spring MVC nhận dữ liệu từ nhiều nguồn: form field, query parameter, path variable, multipart metadata và JSON body. Sau khi parse, framework có thể chuyển các giá trị thành property của object Java thông qua setter, constructor binding hoặc deserializer.

Không nên xem object sau binding là đáng tin chỉ vì framework đã tạo được instance. Binding chỉ chứng minh dữ liệu có thể được ánh xạ theo cơ chế được cấu hình; nó không chứng minh:

- Caller đã được xác thực.
- Caller có quyền sửa resource hoặc từng field.
- Giá trị phù hợp với invariant nghiệp vụ.
- Field không bị gửi thêm ngoài giao diện.
- Giá trị không chứa nội dung nguy hiểm khi được hiển thị hoặc đưa vào sink khác.
- Request không gây quá tải qua collection index, nested path hoặc payload lớn.

Một ví dụ mass assignment:

```java
public class UserEntity {
    private String displayName;
    private String email;
    private String role;
    private boolean enabled;
    private String tenantId;

    // getters/setters
}
```

Nếu controller bind request thẳng vào entity này, client có thể thử gửi `role=ADMIN`, `enabled=true` hoặc `tenantId` khác. Việc field không xuất hiện trong HTML form không có nghĩa client không thể gửi nó bằng HTTP request tự tạo.

Hãy tạo request DTO dành riêng cho operation, chỉ chứa những field mà client được phép cung cấp. Sau đó validate DTO, xác thực quyền và ánh xạ rõ ràng sang command/domain model.

## 2. Phân biệt các đường binding trong Spring MVC

Không phải mọi request đều đi qua cùng một binder.

| Cách nhận dữ liệu | Cơ chế chính | Kiểm soát unknown field |
|---|---|---|
| `@ModelAttribute` | WebDataBinder bind request values vào model object | `allowedFields`, `disallowedFields`, suppressed fields và binder policy |
| `@RequestParam` | Resolve parameter riêng lẻ và convert sang kiểu đích | Khai báo rõ tên, kiểu và cardinality |
| `@PathVariable` | Resolve biến trong route và convert | Parse ID/slug theo contract; authorization riêng |
| `@RequestBody` JSON | HttpMessageConverter đọc body; thường dùng Jackson | Cấu hình JSON deserialization/ObjectMapper và request DTO |
| `@RequestPart` | Multipart converter/binding theo part | Schema cho metadata và pipeline riêng cho file |
| `@RequestHeader` | Resolve header được khai báo | Allowlist header, parse và giới hạn độ dài |

`@InitBinder` cấu hình WebDataBinder cho các đối tượng binding tương ứng. Với JSON body, Jackson hoặc converter khác thực hiện deserialization trước khi object được chuyển vào controller; `@InitBinder` không phải cơ chế tổng quát để từ chối JSON property lạ.

Do đó, bảo vệ `@ModelAttribute` bằng `setAllowedFields` không có nghĩa JSON request đã được bảo vệ tương đương. Cần cấu hình và kiểm thử từng đường nhận dữ liệu.

## 3. Dùng request DTO thay cho entity

Request DTO nên biểu diễn đúng quyền ghi của một operation, không phải toàn bộ trạng thái của resource.

Ví dụ, chức năng cập nhật hồ sơ chỉ cho client sửa tên hiển thị và phần giới thiệu:

```java
public class ProfileUpdateForm {
    @NotBlank
    @Size(max = 80)
    private String displayName;

    @Size(max = 2000)
    private String bio;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getBio() {
        return bio;
    }

    public void setBio(String bio) {
        this.bio = bio;
    }
}
```

DTO này không có `role`, `ownerId`, `tenantId`, `enabled`, `createdAt` hoặc `passwordHash`, vì client không có quyền quyết định chúng trong operation này.

Sau khi binding và validation thành công, controller/application service tạo command chỉ từ field được phép:

```java
ProfileUpdateCommand command = new ProfileUpdateCommand(
    authenticatedUser.id(),
    form.getDisplayName(),
    form.getBio()
);

profileService.update(command);
```

`authenticatedUser.id()` lấy từ security context đã xác thực, không lấy từ hidden input hoặc request parameter. Domain service tiếp tục kiểm tra quyền và invariant nghiệp vụ.

Không dùng DTO có `Map<String, Object>` hoặc object tùy ý để tiện nhận “mọi field”; nếu nghiệp vụ thật sự cần metadata mở rộng, định nghĩa schema riêng, giới hạn key/value và allowlist các namespace được phép.

## 4. @ModelAttribute và WebDataBinder

`@ModelAttribute` thường được dùng để bind request parameters vào object model, đặc biệt với HTML form. Spring tạo hoặc lấy model attribute rồi sử dụng WebDataBinder để chuyển các giá trị request sang property.

Ví dụ cơ bản:

```java
@PostMapping("/profile")
public String updateProfile(
        @Valid @ModelAttribute("profileUpdateForm") ProfileUpdateForm form,
        BindingResult bindingResult,
        Principal principal) {

    if (bindingResult.hasErrors()) {
        return "profile/edit";
    }

    profileService.update(
        principal.getName(),
        form.getDisplayName(),
        form.getBio()
    );

    return "redirect:/profile";
}
```

`BindingResult` phải đặt ngay sau tham số model attribute tương ứng để Spring gắn lỗi binding/validation vào đúng object. Nếu không có `BindingResult` phù hợp, lỗi binding hoặc validation có thể được ném ra và xử lý qua exception handler.

Không truyền trực tiếp entity lấy từ repository vào `@ModelAttribute` rồi cho binder ghi lên entity đó. Dùng form DTO riêng, sau đó map field cụ thể.

## 5. @InitBinder và allowlist field

Với property binding, `WebDataBinder.setAllowedFields` xác định các property được phép bind. Các field không nằm trong allowlist bị suppress thay vì được ghi vào object.

Ví dụ:

```java
@Controller
public class ProfileController {

    @InitBinder("profileUpdateForm")
    void configureProfileBinding(WebDataBinder binder) {
        binder.setAllowedFields("displayName", "bio");
        binder.setAutoGrowNestedPaths(false);
    }

    @PostMapping("/profile")
    public String update(
            @Valid @ModelAttribute("profileUpdateForm") ProfileUpdateForm form,
            BindingResult result,
            Principal principal) {

        if (result.getSuppressedFields().length > 0) {
            result.reject("request.disallowedField");
        }

        if (result.hasErrors()) {
            return "profile/edit";
        }

        profileService.update(
            principal.getName(),
            form.getDisplayName(),
            form.getBio()
        );

        return "redirect:/profile";
    }
}
```

Các điểm quan trọng:

- Tên trong `@InitBinder("profileUpdateForm")` phải khớp tên model attribute.
- Allowlist nên liệt kê field cụ thể; tránh wildcard rộng nếu không cần.
- Kiểm tra `getSuppressedFields()` để phát hiện field bị chặn và quyết định reject request theo contract.
- `setAutoGrowNestedPaths(false)` phù hợp khi form không cần binder tự tạo nested object; nếu cần nested binding, thiết kế DTO/path rõ và giới hạn riêng.
- Không để controller tiếp tục cập nhật một object đã bị gửi field nhạy cảm mà không có policy xử lý rõ.

`setAllowedFields` bảo vệ property binding, không thay authorization. Nếu user được phép sửa `displayName`, vẫn cần xác minh user có quyền với đúng profile.

## 6. Unknown field và suppressed field không giống nhau

Cần phân biệt hai tình huống:

- **Unknown/unmapped field:** request gửi property mà target object không có property tương ứng.
- **Disallowed/suppressed field:** property có thể tồn tại nhưng binder policy không cho phép ghi trong operation hiện tại.

Trong WebDataBinder, `ignoreUnknownFields` mặc định thường cho phép bỏ qua property không tìm thấy; hành vi cụ thể còn phụ thuộc target object và cấu hình binder. Khi `allowedFields` được dùng, các field không được phép có thể xuất hiện trong `BindingResult.getSuppressedFields()`.

Ví dụ entity có `role` nhưng form chỉ cho sửa `displayName`. Request gửi `role=ADMIN` là field bị cấm, cần được phát hiện qua suppressed fields. Nếu request gửi `displayNmae` sai chính tả và target không có property đó, nó có thể bị coi là unknown và bị bỏ qua theo binder policy.

Với endpoint nhạy cảm, quyết định rõ một trong các cách:

1. Reject mọi field không nằm trong contract.
2. Ignore field không biết nhưng tuyệt đối không bind hoặc forward chúng vào domain/persistence.
3. Hỗ trợ extension fields qua một vùng metadata riêng có schema và giới hạn.

Không âm thầm bỏ qua field lạ rồi trả thành công nếu client có thể hiểu nhầm rằng field đã được lưu. Đặc biệt, nếu server dùng `setAllowedFields`, hãy kiểm tra suppressed fields và map thành lỗi công khai ổn định như `UNKNOWN_OR_DISALLOWED_FIELD`.

Nếu cần phân biệt field lạ với field bị cấm, phải dựa trên contract/schema và cách binder được cấu hình; không suy luận từ tên do request gửi rồi trả nguyên chuỗi đó cho client.

## 7. setDisallowedFields là lớp bổ sung, không phải nền tảng

`setDisallowedFields` cho phép liệt kê property không được bind. Tuy nhiên, đây là denylist: khi entity có thêm field mới, field đó không tự động bị chặn nếu không cập nhật danh sách.

Ví dụ denylist dễ thiếu sót:

```java
@InitBinder
void configure(WebDataBinder binder) {
    binder.setDisallowedFields(
        "role",
        "enabled",
        "tenantId"
    );
}
```

Nếu entity sau này thêm `accountLocked`, `billingPlan` hoặc `ownerId`, denylist cũ có thể không bao phủ chúng. Với request ghi dữ liệu, ưu tiên DTO nhỏ và `setAllowedFields` theo operation. Denylist chỉ nên là lớp phòng vệ bổ sung.

Không coi việc thêm một số field vào `setDisallowedFields` là thay thế cho request DTO, authorization hoặc domain command mapping.

## 8. Constructor binding và property binding

Spring MVC có thể bind model attribute qua constructor hoặc qua property/setter binding, tùy kiểu object, phiên bản Spring và cấu hình. Hai cách có bề mặt khác nhau:

- **Constructor binding:** giá trị được đưa vào tham số constructor; phù hợp với object request bất biến có constructor rõ ràng.
- **Property binding:** binder gọi setter hoặc truy cập property sau khi object được tạo; có thể mở rộng tới nested path và collection.

Constructor DTO bất biến giúp giới hạn trạng thái có thể tạo, nhưng không tự thay schema validation, authorization hoặc kiểm soát tham số. Cần xác định rõ constructor nào được dùng và chỉ khai báo các field mà client được phép gửi.

Ở các phiên bản Spring hỗ trợ declarative binding, có thể cấu hình để ưu tiên constructor binding và chỉ bật property binding cho field được allowlist. Hãy kiểm tra hành vi đúng theo phiên bản Spring đang triển khai; không dựa vào giả định từ một phiên bản khác.

Dù chọn cách nào, không bind trực tiếp entity có constructor/setter rộng. Tạo request type riêng và map rõ sang command.

## 9. Nested property path và collection auto-growth

Property binding có thể xử lý path lồng nhau như `address.city`, `items[0].quantity` hoặc map key. Điều này tiện cho form nhưng mở rộng bề mặt dữ liệu và tài nguyên.

Rủi ro gồm:

- Client ghi vào nested property nhạy cảm không dự kiến.
- Binder tự tạo object lồng nhau.
- Collection index lớn khiến framework phải mở rộng collection hoặc tiêu tốn bộ nhớ.
- Path phức tạp làm tăng chi phí bind/validation.
- Map key tùy ý được chuyển thành metadata hoặc cấu trúc nội bộ.
- Setter có side effect nếu binding gọi method trên object domain.

Các biện pháp:

- Ưu tiên DTO phẳng nếu operation đơn giản.
- Nếu cần nested DTO, định nghĩa rõ từng cấp và field được phép.
- Allowlist chính xác nested property path cần bind.
- Đặt giới hạn collection bằng `setAutoGrowCollectionLimit`.
- Tắt auto-grow nested paths nếu không cần.
- Giới hạn body size, số parameter, độ dài key và số phần tử.
- Không bind map tự do vào entity/configuration object.
- Không dùng setter có side effect để thực hiện nghiệp vụ hoặc ghi dữ liệu.

Ví dụ giới hạn collection khi form thực sự có danh sách item:

```java
@InitBinder("orderForm")
void configureOrderBinding(WebDataBinder binder) {
    binder.setAllowedFields(
        "items[0].productCode",
        "items[0].quantity",
        "items[1].productCode",
        "items[1].quantity"
    );
    binder.setAutoGrowCollectionLimit(2);
}
```

Ví dụ chỉ minh họa một form có tối đa hai phần tử cố định. Với số item thay đổi, hãy định nghĩa giới hạn nghiệp vụ, schema và binder policy tương ứng; không tạo allowlist quá rộng chỉ để thuận tiện.

## 10. Binding và validation là hai bước khác nhau

Binding chuyển request value sang object property. Validation kiểm tra object sau binding theo constraint. Một giá trị có thể bind thành công nhưng vẫn không hợp lệ.

Ví dụ:

- Chuỗi "abc" bind được vào String nhưng có thể vi phạm `@Email`.
- Số -4 parse thành integer nhưng vi phạm `@Positive`.
- Ngày parse thành LocalDate nhưng không thỏa điều kiện nghiệp vụ.
- Field displayName hợp lệ theo `@Size` nhưng user không có quyền sửa profile đó.

Dùng Jakarta Bean Validation trên DTO:

```java
public class TransferForm {
    @NotBlank
    @Size(max = 34)
    private String destinationAccount;

    @NotNull
    @Positive
    @Max(1000000)
    private BigDecimal amount;

    // getters/setters
}
```

`@Valid` kích hoạt validation; `@NotBlank`, `@Size`, `@Positive` và `@Max` là constraint ở DTO. Các invariant phụ thuộc dữ liệu hiện tại, như số dư, trạng thái tài khoản hoặc quyền chuyển tiền, phải được kiểm tra trong domain/application service và trong transaction phù hợp.

Không coi Bean Validation là sanitization hoặc output encoding. Không HTML-encode giá trị trước khi lưu chỉ vì nó đi qua form validation.

## 11. Xử lý BindingResult đúng cách

`BindingResult` có thể chứa field error, object error, rejected value và danh sách suppressed fields. Đây là thông tin nội bộ phục vụ xử lý form; không serialize nguyên object này ra client.

Ví dụ:

```java
@PostMapping("/profile")
public ResponseEntity<?> update(
        @Valid @ModelAttribute("profileUpdateForm") ProfileUpdateForm form,
        BindingResult result,
        Principal principal) {

    if (result.getSuppressedFields().length > 0) {
        return ResponseEntity.badRequest()
            .body(PublicErrors.invalidRequest());
    }

    if (result.hasErrors()) {
        return ResponseEntity.unprocessableEntity()
            .body(PublicErrors.validationFailed());
    }

    profileService.update(
        principal.getName(),
        form.getDisplayName(),
        form.getBio()
    );

    return ResponseEntity.noContent().build();
}
```

Response ví dụ dùng public error factory; không trả `result.toString()`, `FieldError.getRejectedValue()` hoặc raw property path. Nếu giao diện HTML cần hiển thị lỗi theo field, map field name qua allowlist và message catalog, sau đó render bằng template auto-escaping.

Lưu ý thứ tự tham số: `BindingResult` phải đứng ngay sau model attribute mà nó xử lý. Nếu đặt sai vị trí, Spring có thể không gắn lỗi vào đúng tham số như mong đợi.

## 12. RequestBody JSON và Jackson unknown properties

Với JSON API:

```java
@PostMapping(
    path = "/api/profile",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
public ResponseEntity<?> updateJson(
        @Valid @RequestBody ProfileUpdateRequest request,
        BindingResult result,
        Principal principal) {
    // xử lý lỗi và map DTO như contract
}
```

Spring dùng HttpMessageConverter để đọc body. Với Jackson, object được deserialize theo cấu hình ObjectMapper và annotation trên DTO. WebDataBinder `@InitBinder` không tự động quyết định Jackson sẽ reject hay ignore property JSON không biết.

Hãy chọn policy rõ ràng:

- **Strict:** từ chối unknown JSON property để client phát hiện sai contract.
- **Permissive:** bỏ qua unknown property khi API cần forward compatibility, nhưng tuyệt đối không bind hoặc forward field lạ vào domain.
- **Extensible:** chỉ cho phép vùng metadata riêng có schema, giới hạn kích thước và key allowlist.

Jackson có `DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES`; hành vi thực tế phụ thuộc ObjectMapper, Spring Boot auto-configuration, converter và annotation. Không giả định mặc định của môi trường luôn giống nhau. Nếu API cần strict mode, cấu hình rõ trong mapper/reader hoặc converter áp dụng cho endpoint/version phù hợp và có integration test.

`@JsonIgnoreProperties(ignoreUnknown = true)` là lựa chọn tường minh để bỏ qua property không biết trên type được annotate. Chỉ dùng khi đó là contract có chủ đích. Tránh bật `ignoreUnknown = true` rộng cho mọi DTO nhạy cảm mà không đánh giá ảnh hưởng.

Nếu cần strict unknown-field policy riêng cho một số endpoint, cân nhắc ObjectReader/ObjectMapper hoặc HttpMessageConverter được cấu hình theo media type/route; không thay global mapper gây phá vỡ client cũ mà chưa có versioning và compatibility review.

## 13. DTO JSON không được chứa field server-managed

Ví dụ request JSON:

```json
{
  "displayName": "Lan Nguyen",
  "bio": "Kỹ sư phần mềm"
}
```

DTO chỉ chứa field client được phép gửi. Không thêm `role`, `tenantId`, `ownerId`, `enabled`, `createdAt`, `approved`, `storageKey` hoặc `passwordHash` rồi trông chờ client không gửi chúng.

Không dùng `@JsonProperty(access = READ_ONLY)` hoặc `@JsonIgnore` như lớp bảo vệ duy nhất cho mọi operation. Annotation có thể giúp mô tả serialization/deserialization nhưng authorization và DTO projection vẫn phải được thiết kế rõ. Một field có thể read-only ở một response nhưng được ghi bởi operation admin riêng; hãy dùng DTO khác nhau theo operation.

Nếu API cho phép cập nhật một số field nhạy cảm cho role quản trị, tạo endpoint/command riêng, kiểm tra permission cụ thể và audit action. Không dùng một DTO chung cho user thường và admin rồi dựa vào frontend ẩn field.

## 14. Unknown JSON property: reject, ignore hay capture

Chính sách unknown field ảnh hưởng tương thích API và an toàn dữ liệu.

| Policy | Hành vi | Khi phù hợp | Rủi ro cần kiểm soát |
|---|---|---|---|
| Reject | JSON có property không khai báo bị từ chối | Contract strict, endpoint nhạy cảm | Client cũ gửi field dư có thể bị ảnh hưởng |
| Ignore | Property lạ bị bỏ qua | Client cần forward compatibility | Client có thể tưởng field đã được áp dụng |
| Capture | Gom field lạ vào map/extension object | API có vùng mở rộng được định nghĩa | Có thể tạo mass assignment hoặc dữ liệu quá lớn |

Không capture mọi field lạ vào entity hoặc `Map<String, Object>` rồi lưu nguyên trạng. Nếu có extension map, quy định namespace, kiểu dữ liệu, số key, độ sâu, độ dài key/value và field nào có thể được tiêu thụ. Không để key extension ghi đè tên property nội bộ hoặc cấu hình bảo mật.

Với strict reject, response nên dùng mã `UNKNOWN_FIELD` hoặc `INVALID_REQUEST` mà không echo raw property name nếu tên đó có thể gây rò rỉ hoặc XSS. Có thể log tên field đã giới hạn/encode theo policy để developer chẩn đoán.

## 15. RequestParam, PathVariable và cardinality

Các tham số đơn lẻ nên được khai báo rõ thay vì bind toàn bộ request vào một object rộng.

Ví dụ:

```java
@GetMapping("/api/files/{fileId}")
public ResponseEntity<?> getFile(
        @PathVariable("fileId") UUID fileId,
        @RequestParam(name = "view", required = false) String view) {
    // parse/allowlist view; authorize fileId
}
```

`UUID` giúp Spring convert path value sang kiểu UUID; chuỗi không đúng format có thể tạo type mismatch. Điều đó không chứng minh caller có quyền với file. `view` vẫn cần allowlist, ví dụ `inline` hoặc `download`, trước khi ảnh hưởng response.

Với query parameter lặp như `?sort=name&sort=createdAt`, phải quy định endpoint nhận một giá trị hay danh sách. Dùng `List<String>` khi nhiều giá trị là contract; nếu chỉ một giá trị, kiểm thử cách framework xử lý parameter trùng và từ chối ambiguity theo policy. Không để proxy, framework và application chọn giá trị khác nhau.

Không nhận `sortField` rồi nối trực tiếp vào SQL/JPQL order expression. Map sort key sang danh sách cột/field cố định do server quản lý.

## 16. Type conversion không phải canonicalization hay sanitization

Spring ConversionService và PropertyEditor chuyển dữ liệu request sang kiểu Java. Chúng không làm nội dung trở nên an toàn cho mọi sink.

Ví dụ, chuyển chuỗi "2026-12-12" thành LocalDate chỉ parse date; nó không xác minh ngày đó được phép trong nghiệp vụ. Chuyển "123" thành UUID sẽ thất bại nếu format không đúng, nhưng không xác minh resource tương ứng thuộc caller.

Không dùng custom converter để xóa ký tự đáng ngờ khỏi mọi chuỗi. Việc sửa dữ liệu âm thầm có thể làm hai biểu diễn khác nhau trở thành một, phá audit hoặc tạo bypass nếu tầng khác dùng raw value.

Quy tắc:

- Parse theo grammar và kiểu đích.
- Từ chối input mơ hồ hoặc không parse đầy đủ.
- Canonicalize chỉ với field có policy rõ.
- Validate domain invariant sau conversion.
- Lưu representation domain, không lưu HTML/URL-encoded value.
- Encode ở output sink cuối cùng.

Không normalize password, token, signature hoặc opaque ID nếu giao thức không yêu cầu.

## 17. Field marker, checkbox và hidden input

HTML form có thể dùng hidden field hoặc marker để biểu diễn trạng thái checkbox, empty value hoặc field không được gửi. Những cơ chế này giúp binding UI nhưng không tạo ra trust.

- Hidden input vẫn do client kiểm soát và có thể sửa.
- readonly hoặc disabled trên HTML không phải authorization.
- Checkbox bỏ trống có thể không gửi parameter; form binding có thể dùng marker parameter để biểu diễn false.
- Nếu một field không được client sửa, không đưa nó vào form DTO hoặc allowlist.
- Với field có thể sửa, xác định rõ semantics khi parameter vắng mặt, rỗng hoặc null.
- Không lấy owner/tenant/role từ hidden input chỉ vì server đã render nó.

Nếu cần giữ resource ID trong form, dùng ID để tra resource và kiểm tra quyền theo authenticated principal; không tin ID là bằng chứng sở hữu.

## 18. File upload và multipart binding

Multipart request chứa cả field text lẫn file bytes. `MultipartFile` chỉ là wrapper dữ liệu nhận được, không phải bằng chứng file an toàn.

- Giới hạn request size và file size ở ingress lẫn application.
- Giới hạn số file/part, tên field và metadata.
- Không bind original filename thành storage path.
- Kiểm tra content type do client gửi như dữ liệu không tin cậy.
- Phát hiện loại file bằng signature/parser phù hợp và allowlist nghiệp vụ.
- Quét malware và giới hạn tài nguyên xử lý.
- Sinh storage key phía server.
- Không đưa file chưa kiểm tra vào webroot hoặc cho tải công khai.
- Lưu metadata theo DTO/command rõ ràng; không bind file metadata vào entity rộng.

Tên tệp và message validation cần được encode theo HTML/header/log context. Không phản chiếu filename thô vào trang lỗi hoặc `Content-Disposition`.

## 19. CSRF, authentication và authorization độc lập với binding

Binding allowlist không bảo vệ endpoint khỏi request giả mạo từ browser. Với session/cookie authentication, áp dụng CSRF protection theo framework và chính sách ứng dụng.

Tách các câu hỏi:

- Authentication: request thuộc principal nào?
- CSRF: browser có bị lợi dụng gửi request ngoài ý muốn không?
- Binding policy: client được cung cấp những field nào?
- Authorization: principal có quyền thao tác trên resource/field không?
- Domain validation: trạng thái mới có hợp lệ không?

Một form DTO có allowlist vẫn cần CSRF token cho state-changing request dùng cookie session. Một JSON DTO strict vẫn cần authorization trước khi đọc/ghi resource. Không tắt CSRF chỉ vì endpoint nhận JSON nếu endpoint có thể được gọi với credential tự động gửi từ browser.

## 20. Validation error và rejected value không được echo

`BindingResult` và `FieldError` có thể chứa rejected value do client gửi. Giá trị này có thể là script marker, control character, password, token hoặc chuỗi rất dài.

Không:

- Serialize `BindingResult` trực tiếp.
- Trả `FieldError.getRejectedValue()` cho client.
- Nối raw field name hoặc rejected value vào message.
- Ghi toàn bộ binding error object vào log.
- Đưa raw value vào HTML form mà không auto-escape.

Hãy map lỗi sang public code và message catalog:

```java
public record PublicFieldError(String field, String code, String message) {}

public record PublicValidationError(
    String code,
    String message,
    List<PublicFieldError> errors
) {}
```

Field name lấy từ danh sách được công khai cho form; message là text do server quản lý. Nếu cần hiển thị lại giá trị không nhạy cảm, chỉ dùng DTO field đã được giới hạn và template auto-escaping. Không giữ lại password, token hoặc file content để render form lỗi.

## 21. Exception handling cho các lỗi binding

Các lỗi binding khác nhau có thể được ánh xạ vào cùng một public error contract:

| Tình huống | Loại lỗi Spring thường gặp | Cách xử lý công khai |
|---|---|---|
| Form conversion/binding thất bại | `BindException` hoặc `BindingResult` có lỗi | `INVALID_REQUEST` / `VALIDATION_FAILED` |
| JSON body không parse/deserialize được | `HttpMessageNotReadableException` | `INVALID_REQUEST` |
| Bean Validation trên `@RequestBody` thất bại | `MethodArgumentNotValidException` nếu không xử lý qua BindingResult | `VALIDATION_FAILED` |
| Query/path parameter sai kiểu | `MethodArgumentTypeMismatchException` | `INVALID_PARAMETER` |
| Unknown JSON property trong strict mode | Thường được bọc trong `HttpMessageNotReadableException` | `UNKNOWN_FIELD` hoặc `INVALID_REQUEST` theo contract |

Tên exception và cách bọc có thể khác theo phiên bản Spring, converter và cách controller khai báo `BindingResult`. Error handler nên map các loại lỗi đã biết sang status/code ổn định, còn exception không nhận diện được dùng fallback 500.

Không trả exception message từ Jackson hoặc Spring cho client; nó có thể chứa tên class, property path, raw value hoặc chi tiết parser.

## 22. Ví dụ ControllerAdvice tạo lỗi công khai

Một handler tập trung có thể tạo public error response mà không expose exception:

```java
@RestControllerAdvice
public class ApiBindingErrorHandler {

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<PublicError> unreadableBody() {
        return ResponseEntity.badRequest().body(
            new PublicError(
                "INVALID_REQUEST",
                "Request không đúng định dạng được hỗ trợ."
            )
        );
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<PublicError> validationFailed() {
        return ResponseEntity.unprocessableEntity().body(
            new PublicError(
                "VALIDATION_FAILED",
                "Một hoặc nhiều trường chưa hợp lệ."
            )
        );
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    ResponseEntity<PublicError> invalidParameter() {
        return ResponseEntity.badRequest().body(
            new PublicError(
                "INVALID_PARAMETER",
                "Một tham số của request không hợp lệ."
            )
        );
    }
}
```

Đây là ví dụ rút gọn; class `PublicError` cần là DTO riêng, serializer chuẩn và có correlation ID theo policy. Nếu cần trả field errors, map từng lỗi sang field allowlist và public code; không chuyển nguyên `FieldError` hoặc exception object.

Nếu controller có `BindingResult`, controller có thể tự xử lý lỗi thay vì để exception handler nhận. Hai cách cần được áp dụng nhất quán để status và body không thay đổi bất ngờ giữa endpoint.

## 23. HTML form và JSON API có thể có policy unknown-field khác nhau

Browser form và API client có nhu cầu tương thích khác nhau. Một form HTML nội bộ có thể reject mọi parameter không được allowlist; một API version công khai có thể chọn ignore unknown JSON fields để hỗ trợ client cũ. Tuy vậy, policy phải được công bố và test.

| Chủ đề | HTML form với `@ModelAttribute` | JSON với `@RequestBody` |
|---|---|---|
| Binder/deserializer | WebDataBinder | HttpMessageConverter/Jackson |
| Allowlist | `setAllowedFields` | DTO schema và deserializer config |
| Unknown field | Binder ignore/suppress theo cấu hình | Jackson reject/ignore theo ObjectMapper/annotation |
| Field bị cấm | Kiểm tra suppressed fields | DTO không khai báo; strict mode reject hoặc permissive mode ignore |
| Validation | `@Valid` và `BindingResult` | `@Valid`, `BindingResult` hoặc exception handler |
| Output lỗi | Template auto-escaping | JSON serializer; client render text an toàn |

Không giả định một cấu hình global có thể thay thế policy theo endpoint. Cần kiểm thử mỗi đường binding và media type thực sự được hỗ trợ.

## 24. Kiểm thử Spring MVC binding

Test nên gọi endpoint qua MockMvc hoặc integration test tương ứng để xác minh hành vi framework, converter và binder thực tế.

### Allowlist và mass assignment

- Gửi field hợp lệ và xác nhận chỉ field đó được cập nhật.
- Gửi `role`, `enabled`, `tenantId`, `ownerId`, `approved` hoặc `passwordHash`; xác nhận bị reject/suppress và không thay đổi domain state.
- Kiểm tra `BindingResult.getSuppressedFields()` được xử lý theo policy.
- Gửi field mới được thêm vào entity nhưng không có trong DTO; không thể mass assign.
- Xác nhận authenticated principal là nguồn owner/tenant, không phải request.

### Unknown field

- Gửi property sai chính tả vào `@ModelAttribute`; xác nhận hành vi reject/ignore đúng contract.
- Gửi property có thật nhưng không được allowlist; xác nhận suppressed và không cập nhật.
- Gửi JSON có unknown property; xác nhận strict hoặc permissive policy đúng cấu hình.
- Kiểm tra `@JsonIgnoreProperties(ignoreUnknown = true)` chỉ áp dụng đúng DTO đã định.
- Kiểm tra API version cũ và client compatibility.

### Nested binding và resource limits

- Gửi nested property không được phép.
- Gửi collection index rất lớn và số phần tử vượt giới hạn.
- Gửi map key lạ hoặc path sâu.
- Xác nhận body size, parameter count và field length bị giới hạn.
- Kiểm tra binder không tự tạo object/collection ngoài policy.

### Conversion và validation

- Sai kiểu, số ngoài range, date sai format, empty/null và duplicate query parameter.
- Kiểm tra Bean Validation và domain validation riêng.
- Xác nhận conversion không tự xóa hoặc normalize dữ liệu ngoài policy.
- Kiểm tra `BindingResult` đặt đúng vị trí và lỗi được map đúng public status/code.

### Output và disclosure

- Error message không chứa rejected value, token, password hoặc exception detail.
- Field name và message render như text trong HTML.
- JSON response dùng serializer; frontend không đưa message vào `innerHTML`.
- Log không ghi raw request hoặc control character chưa xử lý.

Test phải assert cả response và side effect trong database/domain. Một response 400 chưa đủ nếu field nhạy cảm đã bị ghi trước khi lỗi được trả.

## 25. Lỗi thiết kế thường gặp

- Bind request trực tiếp vào JPA entity hoặc domain object.
- Cho rằng field không xuất hiện trong HTML form thì client không thể gửi.
- Chỉ dùng `setDisallowedFields` denylist cho entity có nhiều field.
- Cấu hình `@InitBinder` nhưng nghĩ nó kiểm soát JSON/Jackson unknown properties.
- Không kiểm tra suppressed fields và vẫn trả thành công.
- Để unknown field bị ignore mà client không biết contract.
- Cho phép nested property path và collection auto-growth không giới hạn.
- Dùng Map rộng hoặc `@JsonAnySetter` rồi lưu trực tiếp vào persistence.
- Tin hidden input, readonly hoặc disabled là cơ chế authorization.
- Dùng một DTO cho user thường và admin với field nhạy cảm.
- Serialize BindingResult, FieldError hoặc rejected value ra response.
- Dùng conversion/sanitization để âm thầm sửa mọi input.
- Bỏ qua CSRF vì form đã có binding allowlist.
- Không test behavior theo đúng Spring/Jackson version và ObjectMapper thực tế.

## 26. Checklist triển khai

- [ ] Mỗi operation có request DTO riêng chỉ chứa field client được phép gửi.
- [ ] Không bind trực tiếp JPA entity, domain aggregate hoặc object chứa field server-managed.
- [ ] `@ModelAttribute` có WebDataBinder policy phù hợp và `@InitBinder` được scope đúng model attribute.
- [ ] Property binding dùng `setAllowedFields` cụ thể; suppressed fields được phát hiện và xử lý.
- [ ] Unknown field policy được xác định rõ: reject, ignore hoặc extension schema có giới hạn.
- [ ] `@RequestBody` JSON có unknown-property policy riêng trong Jackson/HttpMessageConverter.
- [ ] Không giả định `@InitBinder` bảo vệ JSON deserialization.
- [ ] Nested paths, collection auto-growth, parameter count và body size có giới hạn.
- [ ] Constructor/property binding được kiểm tra theo Spring version và DTO design.
- [ ] `@Valid`/Bean Validation tách khỏi domain validation và authorization.
- [ ] Owner/tenant/role/status được lấy từ authenticated context hoặc server policy, không từ request.
- [ ] `BindingResult` đứng ngay sau tham số model attribute tương ứng.
- [ ] Rejected value, raw field path và exception detail không được echo/log tùy tiện.
- [ ] JSON dùng serializer chuẩn; HTML form dùng auto-escaping.
- [ ] CSRF được bảo vệ riêng cho session-authenticated browser requests.
- [ ] File upload có pipeline validation/storage riêng.
- [ ] MockMvc/integration tests bao phủ mass assignment, unknown field, nested binding, JSON/Jackson và side effects.
- [ ] Policy strict/permissive được version hóa và kiểm tra backward compatibility.

Spring MVC binding phải được thiết kế như một trust boundary. Dùng DTO riêng cho từng operation, allowlist field khi property binding, phát hiện suppressed fields, và cấu hình unknown JSON properties riêng cho Jackson. Giới hạn nested path/collection, xác thực dữ liệu bằng Bean Validation rồi kiểm tra domain rule và authorization trước khi ghi. Chỉ map field được phép sang command; không serialize rejected value hoặc exception detail ra client. Kiểm thử bằng request thực qua đúng Spring MVC/Jackson version để bảo đảm field ngoài hợp đồng không thể thay đổi trạng thái server.
