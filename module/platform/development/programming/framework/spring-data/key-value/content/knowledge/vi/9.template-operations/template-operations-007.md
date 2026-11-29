# Phân biệt thay thế toàn bộ đối tượng với cập nhật từng thuộc tính

Khi dùng Spring Data KeyValue, một entity thường được lưu như một value gắn với cặp `(keyspace, ID)`. Vì vậy, cần phân biệt việc ghi một entity hoàn chỉnh với ý định chỉ thay đổi một vài thuộc tính của entity đó. `KeyValueTemplate.update(entity)` nhận một đối tượng để cập nhật trong key-value store; nó không phải câu lệnh cập nhật một field giống `UPDATE ... SET column = ...` trong SQL.

Nếu ứng dụng muốn thay đổi một thuộc tính mà vẫn giữ các thuộc tính khác, cách làm phổ biến ở tầng template là đọc entity hiện tại, thay đổi field cần thiết trên đối tượng đó, rồi ghi lại entity. Đây là quy trình *read–modify–write*: phần thay đổi có thể nhỏ, nhưng value được ghi vẫn là entity sau khi đã thay đổi. Hiểu đúng điều này giúp tránh vô tình xóa dữ liệu, ghi đè thay đổi của request khác hoặc kỳ vọng sai về tính nguyên tử.

## 1. Đơn vị lưu trữ là entity trong keyspace

Spring Data KeyValue ánh xạ entity vào key-value store thông qua metadata. `@KeySpace` chỉ định vùng logic, còn `@Id` đánh dấu định danh của entity trong vùng đó.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("profiles")
public class Profile {

    @Id
    private String id;

    private String displayName;
    private String email;
    private String phone;

    protected Profile() {
    }

    public Profile(String id, String displayName, String email, String phone) {
        this.id = id;
        this.displayName = displayName;
        this.email = email;
        this.phone = phone;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public String getEmail() {
        return email;
    }

    public String getPhone() {
        return phone;
    }

    public void changeEmail(String email) {
        this.email = email;
    }

    public void changePhone(String phone) {
        this.phone = phone;
    }

    public void rename(String displayName) {
        this.displayName = displayName;
    }
}
```

Địa chỉ logic của một profile có dạng:

```text
keyspace = profiles
key       = profile-101
value     = Profile(id, displayName, email, phone)
```

Khi lưu profile, template dùng metadata để xác định keyspace `profiles` và ID của đối tượng. Adapter nhận value để lưu tại địa chỉ đó. Với Map adapter, value có thể được giữ trong Map tương ứng với keyspace; với adapter khác, value có thể được chuyển đổi hoặc tuần tự hóa theo cách triển khai.

## 2. Thay thế toàn bộ đối tượng

Thay thế toàn bộ đối tượng nghĩa là ứng dụng tạo một biểu diễn entity mới và ghi biểu diễn đó tại cùng địa chỉ `(keyspace, ID)`. Ví dụ:

```java
Profile replacement = new Profile(
    "profile-101",
    "An Nguyen",
    "an.new@example.test",
    "0900000000"
);

keyValueTemplate.update(replacement);
```

Đối tượng `replacement` chứa các giá trị mà ứng dụng muốn lưu cho profile. Những thuộc tính không được điền hoặc bị gán `null` có thể trở thành dữ liệu được ghi vào value, tùy cách mapping và adapter xử lý. Nếu profile cũ có `phone` nhưng đối tượng mới chỉ mang `id`, `displayName` và `email`, ứng dụng không nên mặc định rằng `phone` cũ sẽ tự được giữ lại.

Ở mức khái niệm, thao tác này tương tự thay value tại key:

```text
Trước:
profiles[profile-101] -> {
    displayName: "An Nguyen",
    email: "an@example.test",
    phone: "0900000000"
}

Ghi value mới:
profiles[profile-101] -> {
    displayName: "An Nguyen",
    email: "an.new@example.test",
    phone: "0900000000"
}
```

Điểm cần nhớ: API nhận một entity làm đầu vào. Việc ứng dụng chỉ thay đổi một field trước khi gọi `update` không có nghĩa adapter chỉ ghi đúng field đó.

### Khi nào thay thế toàn bộ phù hợp?

- Khi client gửi một biểu diễn đầy đủ và có thẩm quyền của entity.
- Khi một quy trình nghiệp vụ tính lại toàn bộ trạng thái đối tượng.
- Khi tạo mới một snapshot hoặc ghi lại một aggregate đã được sửa đổi đầy đủ.
- Khi adapter được thiết kế để lưu value hoàn chỉnh theo ID.

Trước khi ghi, cần xác định rõ nguồn dữ liệu nào có quyền quyết định giá trị của từng thuộc tính. Một object được dựng từ request thiếu field không phải lúc nào cũng là một biểu diễn đầy đủ.

## 3. Cập nhật một thuộc tính bằng read–modify–write

Nếu use case chỉ muốn đổi email, hãy tải entity hiện tại rồi gọi hành vi thay đổi email trên chính đối tượng đó:

```java
public void changeEmail(String profileId, String newEmail) {
    Profile profile = keyValueTemplate.findById(profileId, Profile.class);

    if (profile == null) {
        throw new IllegalArgumentException("Không tìm thấy profile");
    }

    profile.changeEmail(newEmail);
    keyValueTemplate.update(profile);
}
```

Quy trình gồm ba bước:

1. Đọc value hiện tại theo keyspace và ID.
2. Thay đổi thuộc tính cần thiết, đồng thời giữ lại các thuộc tính khác của đối tượng đã tải.
3. Ghi entity sau thay đổi trở lại cùng địa chỉ.

Ví dụ trước và sau:

| Thuộc tính | Trước | Sau khi đổi email |
|---|---|---|
| `displayName` | `An Nguyen` | `An Nguyen` |
| `email` | `an@example.test` | `an.new@example.test` |
| `phone` | `0900000000` | `0900000000` |

Phần thay đổi nghiệp vụ chỉ là `email`, nhưng template vẫn nhận entity `Profile` hoàn chỉnh. Các thuộc tính khác được giữ lại vì chúng còn hiện diện trên đối tượng vừa đọc.

## 4. Cùng cách làm qua repository

Repository cung cấp API hướng entity. Cách cập nhật một thuộc tính cũng là tải entity, thay đổi đối tượng và gọi `save`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProfileRepository extends KeyValueRepository<Profile, String> {
}
```

```java
public void changePhone(String profileId, String newPhone) {
    Profile profile = profileRepository.findById(profileId)
        .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy profile"));

    profile.changePhone(newPhone);
    profileRepository.save(profile);
}
```

`save` làm việc với entity mà repository quản lý. Không nên hiểu `save` là một lệnh patch tự động phát hiện field nào vừa thay đổi. Với Map-backed storage, repository và template cuối cùng vẫn thao tác trên value theo keyspace và ID.

Chọn repository hay `KeyValueTemplate` chủ yếu là quyết định về abstraction và cách tổ chức mã. Cả hai đều không làm thay đổi bản chất của quy trình cập nhật thuộc tính ở ví dụ trên.

## 5. Vì sao không nên gửi một object chỉ chứa field cần đổi?

Một lỗi thường gặp là tạo entity mới chỉ với ID và field được cập nhật:

```java
// Không an toàn nếu ý định là chỉ đổi email.
Profile partial = new Profile(
    "profile-101",
    null,
    "an.new@example.test",
    null
);

keyValueTemplate.update(partial);
```

Đối tượng `partial` không mang theo `displayName` và `phone` hiện tại. Nếu adapter ghi value mới từ entity này, các giá trị cũ có thể bị thay bằng `null` hoặc giá trị mặc định. Kết quả có thể là mất dữ liệu ngoài ý muốn.

Đối với yêu cầu cập nhật từng thuộc tính, nên dùng DTO biểu diễn ý định cập nhật, sau đó áp dụng DTO lên entity đã tải:

```java
public record ChangeEmailRequest(String email) {
}

public void apply(ChangeEmailRequest request, String profileId) {
    Profile profile = profileRepository.findById(profileId)
        .orElseThrow(() -> new IllegalArgumentException("Không tìm thấy profile"));

    profile.changeEmail(request.email());
    profileRepository.save(profile);
}
```

DTO mô tả dữ liệu đầu vào của use case; entity là trạng thái miền hiện tại được cập nhật. Cách tách này tránh để một object không đầy đủ vô tình trở thành value thay thế.

## 6. Phân biệt field không gửi và field muốn xóa

Trong API cập nhật từng thuộc tính, `null` có thể mang nhiều ý nghĩa:

- Client không gửi field vì không muốn thay đổi.
- Client gửi field với giá trị `null` để yêu cầu xóa giá trị hiện tại.
- Client gửi chuỗi rỗng hoặc giá trị mặc định như một giá trị thực.

Không nên gộp các trường hợp này thành một quy tắc duy nhất. DTO cần biểu diễn được ý định của client. Với request JSON, ứng dụng có thể dùng wrapper hoặc cấu trúc có thông tin field presence để phân biệt “không có mặt” với “có mặt nhưng null”.

Ví dụ về hợp đồng cập nhật:

| Đầu vào | Ý nghĩa được chọn | Hành vi trên entity |
|---|---|---|
| Không có `phone` | Giữ nguyên | Không gọi `changePhone` |
| `phone = null` | Xóa số điện thoại | Gọi hành vi xóa hoặc đặt null nếu miền cho phép |
| `phone = ""` | Giá trị rỗng | Validate theo quy tắc nghiệp vụ |
| `phone = "0900000000"` | Thay bằng số mới | Gọi `changePhone` |

Quy tắc này thuộc hợp đồng API và mô hình miền, không được suy ra tự động từ `KeyValueTemplate`.

## 7. Bảng so sánh hai ý định ghi

| Tiêu chí | Thay thế toàn bộ đối tượng | Cập nhật từng thuộc tính |
|---|---|---|
| Ý định | Ghi một trạng thái entity hoàn chỉnh | Thay đổi một phần trạng thái hiện tại |
| Dữ liệu đầu vào | Entity đầy đủ | DTO/command mô tả thay đổi |
| Cách thao tác thường dùng | Ghi entity mới tại cùng ID | Đọc entity, sửa field, ghi lại entity |
| Rủi ro chính | Field thiếu hoặc mặc định làm mất dữ liệu cũ | Ghi đè thay đổi đồng thời nếu đọc–ghi không được bảo vệ |
| Bảo toàn field không đổi | Phải có trong biểu diễn mới | Giữ từ entity đã tải |
| API template | `update(entity)` | `findById(...)`, sửa entity, `update(entity)` |
| API repository | `save(entity)` | `findById(...)`, sửa entity, `save(entity)` |

Đây là sự khác nhau về ý định nghiệp vụ và cách chuẩn bị dữ liệu. Abstraction key-value vẫn ghi value gắn với keyspace và ID.

## 8. Cập nhật đối tượng lồng nhau

Nếu entity chứa một object con, cập nhật một thuộc tính lồng nhau cũng thường cần đọc aggregate/entity hiện tại, sửa thành phần con rồi ghi lại entity:

```java
public class ContactInfo {

    private String email;
    private String phone;

    public void changeEmail(String email) {
        this.email = email;
    }
}
```

```java
public class Profile {

    @Id
    private String id;

    private String displayName;
    private ContactInfo contactInfo;

    public void changeContactEmail(String email) {
        contactInfo.changeEmail(email);
    }
}
```

```java
Profile profile = profileRepository.findById(profileId)
    .orElseThrow();

profile.changeContactEmail("new@example.test");
profileRepository.save(profile);
```

Nếu `ContactInfo` chỉ là một phần của profile và không có vòng đời độc lập, giữ nó trong entity có thể giúp thao tác nhất quán ở mức mô hình. Nếu object con có kích thước lớn, thay đổi độc lập hoặc được truy cập riêng thường xuyên, cần đánh giá xem nó có nên trở thành entity/keyspace riêng hay không.

## 9. Cập nhật đồng thời và lost update

Read–modify–write có thể gặp lỗi lost update khi nhiều request cùng đọc một phiên bản entity:

```text
Ban đầu: { email = old@example.test, phone = 0900 }

Request A đọc bản ban đầu
Request B đọc bản ban đầu

A đổi email, ghi value A
B đổi phone trên bản cũ, ghi value B

Kết quả cuối có thể mất email mới của A.
```

Mặc dù hai request thay đổi hai thuộc tính khác nhau, request B ghi lại entity cũ có thể đưa email về giá trị cũ. Nguyên nhân là cả hai lần ghi đều thay value tại cùng một key, không phải chỉ cập nhật field riêng biệt.

Các cách xử lý phụ thuộc adapter và yêu cầu ứng dụng:

- Tuần tự hóa các cập nhật cùng một ID bằng cơ chế đồng bộ ở tầng ứng dụng khi phạm vi triển khai cho phép.
- Dùng optimistic locking hoặc version check nếu adapter và cấu hình Spring Data đang dùng hỗ trợ đầy đủ cơ chế đó.
- Dùng thao tác nguyên tử do backend cung cấp nếu cần cập nhật một field mà không ghi lại toàn bộ value.
- Tách dữ liệu thành các entity/keyspace độc lập nếu chúng có vòng đời và quy tắc cập nhật riêng, sau khi cân nhắc tính nhất quán giữa chúng.

Không nên giả định Map adapter dùng `ConcurrentHashMap` sẽ tự ngăn lost update. `ConcurrentHashMap` bảo vệ thao tác cấu trúc Map theo hợp đồng của nó, nhưng không tự khóa chuỗi đọc entity, sửa thuộc tính và ghi lại entity.

## 10. Khi nào cần cập nhật field ở backend?

Một số backend key-value có thể cung cấp lệnh cập nhật một phần value, ví dụ thao tác trên hash field hoặc document path. Tuy nhiên, đó là khả năng của backend và adapter cụ thể, không phải một bảo đảm chung của `KeyValueTemplate`.

Nếu ứng dụng cần cập nhật field trực tiếp để giảm truyền dữ liệu hoặc tránh ghi lại value lớn, có thể:

1. Kiểm tra adapter hiện tại có API cập nhật một phần hay không.
2. Dùng API riêng của backend thông qua một adapter hoặc repository tùy chỉnh.
3. Định nghĩa rõ cách cập nhật đồng thời và cách xử lý lỗi.
4. Bảo đảm thao tác tùy chỉnh không phá vỡ mapping, keyspace, ID và quy tắc miền.

Không nên gọi một thao tác là “partial update” chỉ vì request chỉ chứa một field. Partial update thực sự đòi hỏi tầng lưu trữ thực hiện thay đổi trên phần value được chỉ định và bảo toàn phần còn lại theo hợp đồng được định nghĩa.

## 11. Kiểm thử thay thế và cập nhật thuộc tính

Nên kiểm thử ít nhất các tình huống sau với adapter thực tế:

1. Lưu một entity đầy đủ, thay thế bằng entity đầy đủ khác cùng ID và xác nhận trạng thái sau cùng đúng.
2. Đọc entity hiện tại, thay đổi một field, ghi lại và xác nhận các field không đổi vẫn giữ nguyên.
3. Gửi object thiếu field cùng ID và xác nhận ứng dụng không vô tình làm mất các giá trị hiện tại.
4. Phân biệt field không được gửi, field có giá trị `null` và field có giá trị rỗng.
5. Gửi hai cập nhật đồng thời trên cùng ID để xác định hành vi lost update và cơ chế bảo vệ cần thiết.
6. Kiểm tra trường hợp entity có object lồng nhau hoặc collection để xác nhận phạm vi ghi lại đúng như mong đợi.

Ví dụ kiểm thử khái niệm cho cập nhật một thuộc tính:

```java
@Test
void changingEmailKeepsOtherProfileFields() {
    Profile original = new Profile(
        "profile-101", "An Nguyen", "an@example.test", "0900000000"
    );
    profileRepository.save(original);

    Profile loaded = profileRepository.findById("profile-101").orElseThrow();
    loaded.changeEmail("an.new@example.test");
    profileRepository.save(loaded);

    Profile result = profileRepository.findById("profile-101").orElseThrow();
    assertThat(result.getEmail()).isEqualTo("an.new@example.test");
    assertThat(result.getDisplayName()).isEqualTo("An Nguyen");
    assertThat(result.getPhone()).isEqualTo("0900000000");
}
```

Test minh họa cần chạy trong application context đã cấu hình repository và adapter. Nếu dùng Map trong bộ nhớ, dữ liệu chỉ tồn tại theo vòng đời store của context.

## 12. Lỗi thường gặp

**Gọi `update` với object chỉ có ID và một field.** Các field không có trong object có thể bị ghi thành null hoặc giá trị mặc định. Hãy tải entity hiện tại trước nếu muốn giữ các field còn lại.

**Coi `save` là patch.** Repository `save` nhận entity; nó không tự biết field nào được client gửi hoặc field nào cần giữ nguyên.

**Dùng `null` cho cả “không đổi” và “xóa”.** Hai ý định này khác nhau. DTO và validation cần phân biệt chúng.

**Cho rằng chỉ ghi một field nên không thể mất cập nhật của request khác.** Nếu mỗi request ghi lại toàn entity, hai request vẫn có thể ghi đè nhau.

**Giả định `ConcurrentHashMap` cung cấp transaction.** Map đồng thời không đồng nghĩa chuỗi read–modify–write là nguyên tử.

**Dùng API riêng của backend mà bỏ qua mapping.** Thao tác tùy chỉnh cần tuân thủ keyspace, ID, kiểu dữ liệu và quy tắc miền.

## 13. Checklist chọn cách ghi

- Đã xác định request mang một entity đầy đủ hay chỉ mô tả thay đổi một phần.
- Nếu thay thế toàn bộ, mọi field cần giữ đều có giá trị chính xác trong entity ghi xuống.
- Nếu cập nhật một phần, ứng dụng tải entity hiện tại trước khi thay đổi field.
- Quy tắc field vắng mặt, `null` và chuỗi rỗng được định nghĩa rõ.
- Hành vi thay đổi được đặt trong service hoặc domain method phù hợp.
- Đã đánh giá lost update khi nhiều request cùng cập nhật một ID.
- Nếu dùng partial update backend, adapter và hợp đồng đồng thời đã được kiểm chứng.
- Test xác nhận các thuộc tính không thay đổi vẫn được giữ nguyên.

Spring Data KeyValue thao tác với entity được định vị bằng keyspace và ID. Khi muốn đổi một thuộc tính, hãy thể hiện ý định đó ở tầng ứng dụng bằng cách đọc entity hiện tại và sửa field cần thiết; khi ghi qua template hoặc repository, hãy luôn hiểu rõ value nào sẽ được lưu tại key đó.
