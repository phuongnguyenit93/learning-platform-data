# Chuẩn hóa taxonomy và quản lý phiên bản sự kiện

> **Trọng tâm bài học:** Thiết kế một ngôn ngữ sự kiện thống nhất để cùng một chỉ số giữ đúng ý nghĩa khi sản phẩm và hệ thống đo lường thay đổi. **Nguyên tắc cốt lõi:** Chốt sự thật nghiệp vụ trước tên và cấu trúc dữ liệu; chỉ nối dữ liệu giữa các phiên bản khi đã kiểm chứng tính tương đương, thay vì dùng số phiên bản để che điểm gãy.

## Mục tiêu học tập

- Phân biệt taxonomy, từ điển sự kiện, tracking plan và hợp đồng sự kiện theo vai trò của từng loại.
- Viết định nghĩa sự kiện có điều kiện phát, đơn vị đếm, thuộc tính, nguồn chính thức và trường hợp loại trừ kiểm chứng được.
- Phân loại thay đổi cấu trúc, thay đổi ý nghĩa và rủi ro tương thích đối với producer lẫn consumer.
- Thiết kế ánh xạ, khử trùng và ca nghiệm thu để chuyển phiên bản mà không cộng sai chỉ số.
- Tính chỉ số trên dữ liệu nhiều phiên bản và xác định khi nào cần công bố khoảng dữ liệu không so sánh được.

Một biểu đồ chỉ đáng tin khi những sự kiện tạo nên nó có cùng nghĩa qua các nhóm phát triển, nền tảng và thời điểm. Nếu nhóm web hiểu “tạo công việc” là bấm nút, nhóm di động hiểu là lưu cục bộ, còn hệ thống máy chủ hiểu là lưu thành công, một chỉ số chung có thể tăng dù giá trị người dùng nhận được không thay đổi.

Trong quản lý sản phẩm, chuẩn hóa taxonomy không chỉ để tên sự kiện đẹp hơn. Đó là cách chuyển câu hỏi về vấn đề người dùng, giả thuyết và giá trị sản phẩm thành một ngôn ngữ đo lường có thể kiểm chứng. Quản lý phiên bản giúp ngôn ngữ ấy phát triển mà không âm thầm làm gãy funnel, thí nghiệm, cohort hay quyết định ưu tiên tính năng.

Bài học sử dụng ứng dụng quản lý công việc giả định **Nhịp**. Người dùng tạo không gian làm việc, tạo công việc và hoàn thành công việc. Các tên, phiên bản và số liệu bên dưới chỉ phục vụ học tập, không phải quy chuẩn bắt buộc của một công cụ phân tích cụ thể.

## 1. Taxonomy là gì và cần chuẩn hóa đến đâu?

**Taxonomy sự kiện** là hệ thống phân loại, đặt tên và mô tả các hành vi hoặc kết quả được ghi nhận trong sản phẩm. Nó trả lời những câu hỏi sau:

- Đối tượng nào thay đổi và thay đổi theo cách nào?
- Khi nào một sự kiện được coi là đã xảy ra?
- Những thuộc tính nào cần thiết để diễn giải sự kiện?
- Ai chịu trách nhiệm cho định nghĩa và chất lượng dữ liệu?
- Sự kiện đó phục vụ quyết định hoặc phép đo nào?

Một **từ điển sự kiện** lưu định nghĩa chi tiết cho từng sự kiện. Một **tracking plan** bổ sung nơi triển khai, người thực hiện, tiến độ và tiêu chí nghiệm thu. Một **hợp đồng sự kiện** quy định cấu trúc và các điều kiện dữ liệu mà bên phát và bên sử dụng cùng cam kết. Ba tài liệu này có thể nằm trong cùng một hệ thống quản lý, nhưng không hoàn toàn đồng nghĩa.

### Ba lớp cần thống nhất

| Lớp | Câu hỏi | Ví dụ tại Nhịp |
|---|---|---|
| Ngữ nghĩa | Chuyện gì thực sự xảy ra? | Một công việc mới đã được lưu thành công trong hệ thống nghiệp vụ |
| Cấu trúc | Dữ liệu được biểu diễn thế nào? | `task_created`, có `task_id`, `workspace_id`, `creation_source` |
| Quản trị | Ai được thay đổi và thay đổi ra sao? | Nhóm quản lý công việc sở hữu; thay đổi ảnh hưởng activation phải được nhóm phân tích rà soát |

Chỉ thống nhất tên mà không thống nhất thời điểm phát là chưa đủ. Ngược lại, chuẩn hóa mọi chi tiết màn hình từ đầu có thể tốn công mà không giúp quyết định sản phẩm. Hãy ưu tiên những sự kiện ảnh hưởng tới các chỉ số cốt lõi, funnel quan trọng, định vị giá trị và đánh giá ra mắt.

## 2. Bắt đầu từ quyết định, không bắt đầu từ danh sách nút

Giả sử nhóm Nhịp muốn kiểm chứng giả thuyết: “Mẫu công việc giúp nhóm mới bắt đầu làm việc nhanh hơn”. Câu hỏi không chỉ là có bao nhiêu lượt bấm vào nút dùng mẫu. Nhóm cần biết người dùng có tạo được công việc hữu ích và tiếp tục hoàn thành chúng hay không.

Một chuỗi suy luận hợp lý là:

```mermaid
flowchart LR
    A["Quyết định sản phẩm"] --> B["Giả thuyết về hành vi và giá trị"]
    B --> C["Chỉ số có định nghĩa rõ"]
    C --> D["Sự kiện chứng minh từng điều kiện"]
    D --> E["Thuộc tính để phân đoạn và kiểm tra"]
    E --> F["Kiểm chứng dữ liệu theo hợp đồng"]
    F --> G["Diễn giải bằng chứng cho quyết định"]
    G --> B
```

Ví dụ về ánh xạ:

| Câu hỏi | Bằng chứng cần có | Không thể kết luận chỉ từ |
|---|---|---|
| Người dùng có quan tâm đến mẫu không? | Mẫu được xem hoặc được chọn theo một định nghĩa rõ | Số công việc tạo thành công |
| Mẫu có giúp tạo công việc thành công không? | `task_created` với nguồn tạo là mẫu | Lượt bấm nút tạo |
| Công việc từ mẫu có được sử dụng không? | Liên kết công việc đã tạo với sự kiện hoàn thành | Tổng số mẫu được xem |
| Nhóm mới có nhận được giá trị sớm hơn không? | Cohort nhóm mới, mốc bắt đầu và kết quả giá trị đã định nghĩa | Tổng sự kiện toàn sản phẩm |

Không cần phát mọi sự kiện có thể nghĩ ra. Mỗi sự kiện nên có một câu hỏi sử dụng, người sở hữu và cách kiểm tra tính đúng. Một trường dữ liệu “có thể hữu ích sau này” chưa phải lý do đủ mạnh để thu thập nội dung nhạy cảm.

## 3. Xây dựng quy ước đặt tên ổn định

### 3.1. Tên thể hiện kết quả, không phụ thuộc giao diện

Một quy ước dễ áp dụng là tên tiếng Anh dạng `snake_case`, theo cấu trúc `đối_tượng_hành_động`, chẳng hạn:

- `workspace_created`: không gian làm việc đã được tạo.
- `task_created`: công việc đã được tạo.
- `task_completed`: công việc đã chuyển sang trạng thái hoàn thành theo định nghĩa đã thống nhất.
- `invite_sent`: hệ thống đã chấp nhận gửi lời mời theo điều kiện trong hợp đồng.

Đây là lựa chọn của tổ chức, không phải chuẩn duy nhất. Điều quan trọng hơn kiểu chữ là nhất quán và không mơ hồ. Nếu tổ chức đã có quy ước phù hợp, việc đổi toàn bộ chỉ để dùng quy ước mới thường không mang lại giá trị tương xứng.

| Tên hoặc cách tổ chức yếu | Vấn đề | Cách làm rõ |
|---|---|---|
| `click_green_button` | Màu và giao diện có thể đổi | Chọn sự kiện tương tác có nghĩa, như `task_create_submitted` |
| `create` | Không rõ đối tượng, yêu cầu hay kết quả | Dùng `task_created` với điều kiện phát chính xác |
| `task_created_mobile`, `task_created_web` | Phân mảnh cùng một hành vi | Giữ tên chung, dùng thuộc tính nền tảng |
| `task_created_premium_user` | Trộn hành vi với phân khúc | Dùng sự kiện chung và thuộc tính gói tại thời điểm xảy ra |
| `task_created_success` | Dễ dư nghĩa nếu `created` đã có nghĩa thành công | Ghi rõ thành công trong định nghĩa; tách thất bại khi cần |

Tên riêng cho nền tảng chỉ hợp lý khi đó thực sự là hai sự kiện khác nghĩa. Một đối tượng được lưu cục bộ khi ngoại tuyến và một đối tượng đã được máy chủ chấp nhận có thể cần hai tên, ví dụ `task_saved_locally` và `task_created`.

### 3.2. Không nhập nhằng ý định, yêu cầu và kết quả

Với thao tác tạo công việc, có thể tồn tại các mốc:

```text
Mở biểu mẫu → gửi yêu cầu → lưu cục bộ → máy chủ ghi nhận thành công
```

Chúng phục vụ các câu hỏi khác nhau:

- Tương tác giao diện giúp tìm điểm gây khó hiểu trong trải nghiệm.
- Yêu cầu đã gửi giúp đánh giá funnel thực hiện thao tác.
- Kết quả nghiệp vụ giúp đo thành công thực tế theo tiêu chí sản phẩm.
- Lưu cục bộ có thể chính là giá trị tức thời trong sản phẩm ưu tiên ngoại tuyến, nhưng không chứng minh việc đồng bộ đã thành công.

Nhịp chọn `task_created` là **một công việc đã được lưu thành công trong kho dữ liệu nghiệp vụ trung tâm**, không phải một lượt bấm hoặc một lần thử. Đó là lựa chọn cho ví dụ này, không phải mặc định đúng cho mọi sản phẩm. Nếu cả client và máy chủ cùng gửi kết quả đó mà không có cơ chế chống đếm trùng, chỉ số sẽ bị phồng.

## 4. Viết một định nghĩa sự kiện có thể triển khai và kiểm chứng

Một dòng “người dùng tạo công việc” chưa đủ để hai kỹ sư triển khai giống nhau. Từ điển cần chỉ ra cả trường hợp được tính và không được tính.

### Mẫu định nghĩa tại Nhịp

| Trường | Nội dung minh họa |
|---|---|
| Tên | `task_created` |
| Mã định nghĩa ổn định | `evt_task_created` trong từ điển; không phải mã của từng lần phát |
| Mục đích | Đo kết quả tạo công việc; phân tích đóng góp của thao tác thủ công, mẫu và nhập dữ liệu |
| Điều kiện phát | Sau khi một công việc mới được ghi nhận thành công vào kho dữ liệu nghiệp vụ trung tâm |
| Đơn vị quan sát | Một công việc được tạo, không phải một lượt nhấn hoặc một yêu cầu mạng |
| Nguồn chính thức | Dịch vụ nghiệp vụ quản lý công việc |
| Bao gồm | Tạo thủ công, tạo từ mẫu, nhập dữ liệu; có thuộc tính phân biệt |
| Không bao gồm | Bản nháp chưa lưu, yêu cầu thất bại, gửi lại cùng kết quả, dữ liệu kiểm thử |
| Thuộc tính nghiệp vụ | `task_id`, `workspace_id`, `creation_source` |
| Bên sở hữu | Nhóm sản phẩm quản lý công việc cùng đầu mối kỹ thuật được chỉ định |
| Bên sử dụng | Báo cáo funnel tạo công việc, phân tích activation và đánh giá mẫu |
| Bảo vệ dữ liệu | Không gửi tiêu đề, mô tả công việc, email hoặc tên thành viên |

Nếu một thao tác nhập tạo ra 200 công việc, hợp đồng trên cho phép 200 sự kiện, mỗi sự kiện có `task_id` khác nhau. Nếu cần đo thao tác nhập ở cấp lô, dùng thêm sự kiện ở cấp lô như `task_import_completed`; không thay 200 kết quả cấp công việc bằng một kết quả cấp lô rồi giữ nguyên tên và chỉ số.

Việc phát “sau khi lưu thành công” cũng chưa tự bảo đảm không mất dữ liệu. Nhóm kỹ thuật cần cơ chế tin cậy phù hợp để kết quả nghiệp vụ và việc gửi sự kiện không lệch nhau, chẳng hạn lưu sự kiện chờ gửi cùng giao dịch nghiệp vụ. Với vai trò PM, cần chốt kỳ vọng về mất dữ liệu, trễ dữ liệu và trùng lặp, thay vì giả định hệ thống có thể bảo đảm mọi thứ chỉ bằng một lời gọi ghi nhận.

## 5. Chuẩn hóa thuộc tính và thông tin bao quanh sự kiện

### 5.1. Phân biệt dữ liệu sự kiện với hồ sơ hiện tại

Một số thuộc tính là trạng thái **tại thời điểm sự kiện xảy ra**, ví dụ:

- Nền tảng hoặc kênh khởi tạo thao tác.
- Nguồn tạo công việc.
- Gói dịch vụ của không gian làm việc khi thao tác xảy ra, nếu có mục đích phân tích rõ.
- Nhóm thí nghiệm mà đối tượng thực sự được phân vào tại thời điểm liên quan.

Không nên dùng gói dịch vụ hiện tại để diễn giải mọi sự kiện lịch sử nếu câu hỏi là “khi còn dùng gói miễn phí, họ hành động ra sao?”. Làm vậy sẽ viết lại phân khúc quá khứ mỗi khi khách hàng nâng gói. Cần lưu ảnh chụp thuộc tính tại sự kiện hoặc nối với bảng lịch sử có hiệu lực theo thời gian.

Ngược lại, không phải mọi dữ liệu hồ sơ đều cần lặp lại trong mỗi sự kiện. Chọn theo nhu cầu phân tích, chi phí, độ tin cậy của phép nối và giới hạn bảo vệ dữ liệu.

### 5.2. Quy định kiểu dữ liệu, đơn vị và tập giá trị

| Thuộc tính | Quy tắc minh họa | Lỗi cần tránh |
|---|---|---|
| `creation_source` | Chuỗi trong `manual`, `template`, `import` | Cùng nghĩa nhưng có `Manual`, `manually`, `normal` |
| `task_id` | Mã định danh công việc dạng chuỗi | Một nền tảng gửi số, nền tảng khác gửi chuỗi |
| `workspace_id` | Mã không gian làm việc | Nhầm với mã tài khoản người dùng |
| `template_id` | Tùy chọn; khi có thì phải là mã mẫu hợp lệ | Gửi nội dung mẫu thay cho mã |
| `duration_ms` | Số nguyên không âm, đơn vị mili giây | Trộn giây và mili giây trong cùng trường |
| `is_first_task` | Boolean, chỉ dùng khi có cách xác định tin cậy | Chuỗi `"true"`, số `1`, hoặc suy đoán ở client |

`duration_ms` và `is_first_task` ở đây minh họa quy ước thuộc tính, không có nghĩa `task_created` bắt buộc phải chứa chúng. Thuộc tính dẫn xuất như “công việc đầu tiên” thường nên tính ở lớp phân tích nếu producer không có đủ thông tin toàn cục.

Phải phân biệt:

- **Không có trường**: phiên bản hoặc producer chưa cung cấp.
- **`null`**: giá trị trống được hợp đồng cho phép và có nghĩa đã xác định.
- **`unknown`**: hệ thống đã thử phân loại nhưng chưa xác định được, nếu giá trị này được cho phép.
- **Không áp dụng**: trường không có ý nghĩa trong ngữ cảnh đó.

Không tự gộp cả bốn thành một chuỗi rỗng. Với `template_id`, nếu nguồn tạo là `manual`, việc không có trường là hợp lý. Nếu nguồn tạo là `template` nhưng mã mẫu chỉ được bổ sung tùy chọn từ phiên bản mới, thiếu mã chưa chắc chứng minh một lỗi nghiệp vụ. Độ phủ của thuộc tính phải được đánh giá theo phiên bản và cam kết tương ứng.

### 5.3. Thông tin tối thiểu để đọc dữ liệu đúng

Một gói sự kiện thường cần các trường dùng chung:

| Trường | Ý nghĩa |
|---|---|
| `event_id` | Mã của một lần xảy ra; giữ nguyên khi gửi lại chính lần đó |
| `event_name` | Loại sự kiện theo taxonomy |
| `schema_version` | Phiên bản hợp đồng dùng để diễn giải bản ghi |
| `occurred_at` | Thời điểm sự kiện xảy ra theo định nghĩa |
| `received_at` | Thời điểm hệ thống tiếp nhận; thường do lớp thu thập bổ sung |
| `producer` | Thành phần phát dữ liệu |
| `environment` | Môi trường như production hoặc staging |
| Mã đối tượng phù hợp | Mã người dùng, thiết bị ẩn danh, không gian làm việc hoặc đối tượng nghiệp vụ, tùy mục đích |

Cần nêu múi giờ và định dạng, chẳng hạn thời điểm UTC theo ISO 8601. `occurred_at` phục vụ đặt sự kiện vào ngày nghiệp vụ hoặc cửa sổ funnel; `received_at` giúp theo dõi độ trễ. Sự kiện đến muộn không phải sự kiện xảy ra muộn. Chính sách chốt số phải cho biết báo cáo có nhận dữ liệu muộn và tính lại hay không.

`event_id` không phải `user_id`, cũng không phải `task_id`. Một công việc có thể được cập nhật nhiều lần; mỗi lần cập nhật có một mã sự kiện riêng. Gửi lại một sự kiện do mạng lỗi phải giữ mã cũ nếu muốn khử trùng theo mã đó.

Các mã định danh giả danh vẫn có thể là dữ liệu cá nhân nếu có thể liên kết lại với người thật. Hãy thu thập tối thiểu, giới hạn truy cập, có chính sách lưu giữ và cơ chế xử lý xóa phù hợp. Taxonomy không thay thế việc kiểm tra cơ sở thu thập hoặc yêu cầu đồng ý áp dụng cho sản phẩm.

## 6. Hợp đồng và ví dụ payload

Nhịp quy định phiên bản `1.0.0` của `task_created` bắt buộc có `creation_source`. Phiên bản `1.1.0` giữ nguyên định nghĩa, cho phép bổ sung `template_id` dạng chuỗi khi nguồn tạo là mẫu. Nó không buộc các producer cũ phải có mã mẫu.

Một bản ghi đã đi qua lớp thu thập có thể như sau:

```json
{
  "event_id": "evt_demo_1042",
  "event_name": "task_created",
  "schema_version": "1.1.0",
  "occurred_at": "2026-03-10T09:12:00Z",
  "received_at": "2026-03-10T09:12:02Z",
  "producer": "task-service",
  "environment": "production",
  "user_id": "usr_demo_27",
  "properties": {
    "task_id": "tsk_demo_518",
    "workspace_id": "wsp_demo_09",
    "creation_source": "template",
    "template_id": "tpl_demo_weekly"
  }
}
```

Hợp đồng phải nói rõ các điều kiện liên trường, không chỉ liệt kê kiểu dữ liệu:

```text
event_name = task_created
schema_version = 1.1.0

event_id: bắt buộc, không rỗng
properties.task_id: bắt buộc, chuỗi không rỗng
properties.workspace_id: bắt buộc, chuỗi không rỗng
properties.creation_source: manual | template | import
properties.template_id: tùy chọn, chuỗi không rỗng khi xuất hiện

Nếu template_id xuất hiện thì creation_source phải là template.
Không có template_id trong 1.1.0 không tự động làm bản ghi không hợp lệ.
Không gửi tiêu đề hay nội dung công việc trong bất kỳ trường tự do nào.
```

Đây là mô tả hợp đồng minh họa, không phải cú pháp của một bộ kiểm tra schema cụ thể. Khi triển khai, cần chuyển quy tắc sang công cụ kiểm tra thực tế và lưu những điều kiện ngữ nghĩa không biểu diễn được trong schema vào tài liệu nghiệm thu.

Một payload vượt qua kiểm tra kiểu vẫn có thể sai. `creation_source: "template"` là chuỗi hợp lệ, nhưng nếu được gắn cho mọi thao tác thủ công thì kết luận về hiệu quả mẫu vẫn sai. Vì vậy, nghiệm thu phải kiểm tra cả cấu trúc lẫn ý nghĩa của đường đi nghiệp vụ.

## 7. Quản lý phiên bản: tách thay đổi cấu trúc khỏi thay đổi ý nghĩa

### 7.1. Quy ước phiên bản cần được ghi thành chính sách

Có thể dùng `MAJOR.MINOR.PATCH` cho hợp đồng sự kiện nếu nhóm có quy tắc rõ. Đây là quy ước nội bộ áp dụng cho dữ liệu, không phải bảo đảm tự động về tương thích.

| Cấp | Cách dùng minh họa | Điều kiện |
|---|---|---|
| Patch | Sửa ví dụ hoặc diễn đạt mà không đổi dữ liệu hợp lệ hay ý nghĩa | Không làm producer hoặc consumer đổi hành vi |
| Minor | Bổ sung dữ liệu tương thích trong phạm vi đã cam kết | Consumer hiện có chấp nhận trường mới; producer cũ vẫn được hỗ trợ theo chính sách |
| Major | Thay đổi phá vỡ hợp đồng cũ | Có kế hoạch chuyển đổi và đánh giá ảnh hưởng |

Tên “minor” không làm một thay đổi trở nên an toàn. Thêm một trường tùy chọn vẫn có thể làm hỏng consumer từ chối trường lạ. Thêm giá trị mới vào một enum cũng có thể làm hỏng logic chỉ xử lý các giá trị cũ. Cần kiểm tra hành vi thực tế của các bên sử dụng, không phân loại chỉ bằng cảm giác.

### 7.2. Các loại thay đổi thường gặp

| Thay đổi | Rủi ro | Cách xử lý |
|---|---|---|
| Thêm thuộc tính tùy chọn, giữ nguyên nghĩa | Thấp hơn nếu consumer bỏ qua trường chưa biết | Kiểm tra tương thích rồi phát hành phiên bản bổ sung |
| Đổi trường tùy chọn thành bắt buộc | Producer cũ có thể không đáp ứng | Xem là phá vỡ với producer cũ; cần lộ trình chuyển đổi |
| Đổi tên `creation_source` thành `create_method` | Truy vấn hoặc dashboard mất trường | Phiên bản major hoặc cơ chế chuyển tiếp rõ ràng |
| Đổi số tiền từ đơn vị đồng sang nghìn đồng | Báo cáo sai dù kiểu dữ liệu không đổi | Dùng trường thể hiện đơn vị mới và chuyển đổi có kiểm soát |
| Thêm `automation` vào enum nguồn tạo | Bộ lọc, phân đoạn và consumer có thể sai | Rà soát đầy đủ, không mặc định là tương thích |
| Đổi điều kiện từ “đã lưu” sang “đã bấm nút” | Làm đứt ý nghĩa chỉ số | Tạo sự kiện khác; không giữ nguyên và âm thầm thay nghĩa |
| Sửa lỗi trước đây phát trùng | Biểu đồ giảm dù sản phẩm không kém đi | Sửa có ghi nhận, đánh giá khả năng sửa lịch sử và chú thích mốc |

### 7.3. Tương thích ngược và xuôi là hai câu hỏi khác nhau

Trong bài này, dùng các nghĩa sau:

- **Tương thích ngược của bộ đọc mới**: bộ đọc mới có đọc đúng bản ghi cũ không?
- **Tương thích xuôi của bộ đọc cũ**: bộ đọc cũ có tiếp tục đọc đúng bản ghi mới không?

Một thuộc tính mới tùy chọn có thể hỗ trợ cả hai nếu bộ đọc mới xử lý được trường bị thiếu và bộ đọc cũ bỏ qua trường lạ. Nhưng nếu phiên bản mới yêu cầu trường đó luôn tồn tại, bộ đọc mới có thể không đọc được dữ liệu lịch sử. Chính sách tương thích phải xác định cả producer, consumer và dữ liệu đã lưu.

Ứng dụng cài trên thiết bị không nâng cấp đồng loạt. Trong một thời gian dài có thể tồn tại nhiều phiên bản producer. Phiên bản ứng dụng hỗ trợ truy vết, nhưng không thay thế `schema_version`: cùng một bản ứng dụng có thể phát nhiều loại sự kiện với các hợp đồng khác nhau.

### 7.4. Đổi tên, tăng phiên bản hay tạo sự kiện mới?

Dùng ba câu hỏi để ra quyết định:

1. **Đó còn là cùng một sự thật nghiệp vụ không?** Nếu không, ưu tiên sự kiện mới.
2. **Cách biểu diễn thay đổi nhưng nghĩa giữ nguyên không?** Nếu có, quản lý bằng phiên bản và ánh xạ dữ liệu.
3. **Có thể chuyển dữ liệu cũ sang nghĩa mới mà không suy đoán không?** Nếu không, không nối hai giai đoạn thành một chuỗi liên tục như thể chúng tương đương.

Ví dụ, đổi tên thuộc tính nguồn tạo là thay đổi cấu trúc. Chuyển từ “mọi lần chuyển sang hoàn thành” sang “lần hoàn thành đầu tiên của mỗi công việc” là thay đổi đơn vị đếm và ý nghĩa. Tăng số phiên bản không tự khôi phục tính so sánh giữa hai định nghĩa.

## 8. Thiết kế lộ trình chuyển phiên bản mà không làm đứt chỉ số

Giả sử Nhịp quyết định đổi `creation_source` thành `create_method` trong phiên bản `2.0.0`. Định nghĩa `task_created` và các giá trị `manual`, `template`, `import` không đổi. Dữ liệu lịch sử vẫn giữ nguyên hợp đồng gốc.

### Bước 1: Lập bản đồ ảnh hưởng

Tìm producer đang gửi sự kiện và các consumer đang sử dụng:

- Dashboard, báo cáo định kỳ và định nghĩa chỉ số.
- Funnel, cohort, thí nghiệm đang chạy.
- Truy vấn phân tích tùy chỉnh.
- Tác vụ kích hoạt thông báo hoặc hành động dựa trên sự kiện, nếu có.
- Các phép nối sang dữ liệu kinh doanh khác.

Một dashboard chính thức không phải consumer duy nhất. Đầu mối sản phẩm cần cùng nhóm dữ liệu xác định các phụ thuộc quan trọng trước khi chọn ngày chuyển.

### Bước 2: Tạo lớp chuẩn hóa

Thay vì để mỗi báo cáo tự xử lý hai tên trường, tạo một lớp dữ liệu chuẩn dùng chung. Logic minh họa:

```sql
-- Giả định bản ghi đã được kiểm tra hợp đồng theo từng phiên bản.
SELECT
  event_id,
  occurred_at,
  properties.task_id AS task_id,
  properties.workspace_id AS workspace_id,
  CASE
    WHEN schema_version IN ('1.0.0', '1.1.0')
      THEN properties.creation_source
    WHEN schema_version = '2.0.0'
      THEN properties.create_method
    ELSE NULL
  END AS canonical_create_method
FROM validated_events
WHERE event_name = 'task_created'
  AND environment = 'production';
```

Cú pháp truy cập thuộc tính tùy kho dữ liệu; đoạn trên thể hiện nguyên tắc ánh xạ, không phải truy vấn chạy nguyên trạng trên mọi hệ thống. Các phiên bản chưa hỗ trợ hoặc bản ghi không ánh xạ được phải có đường cảnh báo riêng, không im lặng coi là `manual` hay bỏ qua mà không ai biết.

Lớp chuẩn hóa chỉ được hợp nhất những trường thật sự tương đương. Không ánh xạ một lượt bấm của phiên bản cũ thành một lần tạo thành công nếu dữ liệu cũ không chứng minh được điều đó.

### Bước 3: Kiểm tra trên tập dữ liệu có thể đối chiếu

Đối chiếu những điều kiện như:

- Cùng một tập `event_id` cho ra cùng nguồn tạo sau chuẩn hóa.
- Không phát sinh giá trị trống do sai đường dẫn thuộc tính.
- Số lượng theo nguồn, nền tảng và producer không biến đổi ngoài dự kiến.
- Thời điểm xảy ra và khóa nối đối tượng được giữ đúng.

Có thể chạy song song hai phép biến đổi trên dữ liệu kiểm thử hoặc dữ liệu được phát lại vào luồng đối chiếu riêng. Không cần mặc định gửi hai sự kiện production cho cùng một hành vi.

Nếu bắt buộc gửi song song hai phiên bản cho cùng lần xảy ra, phải định nghĩa trước khóa liên kết và quy tắc khử trùng tại lớp tính chỉ số. Khi dùng chung `event_id`, nơi lưu thô muốn giữ cả hai payload cần khóa lưu phù hợp, chẳng hạn cặp mã sự kiện và phiên bản; lớp chuẩn hóa chỉ giữ một đại diện theo quy tắc ưu tiên xác định. Nếu dùng hai mã sự kiện khác nhau mà không có khóa liên kết ổn định, không thể coi đếm tổng là an toàn.

### Bước 4: Phát hành có kiểm soát

Đặt tiêu chí chấp nhận trước, ví dụ không có bản ghi thiếu trường bắt buộc trong các ca nghiệm thu và không có chênh lệch số lượng không giải thích được trên tập đối chiếu xác định. Ngưỡng vận hành về độ trễ, tỷ lệ lỗi hay độ phủ phụ thuộc sản phẩm và phải có người đồng ý; không lấy một tỷ lệ tùy ý làm chuẩn cho mọi dự án.

Theo dõi riêng từng phiên bản trong đợt triển khai. Nếu lỗi, dừng mở rộng, quay lại producer cũ khi khả thi và giữ nguyên dữ liệu thô để điều tra. Việc quay lại mã nguồn không tự sửa các sự kiện đã gửi sai; các bản ghi đó cần được xác định và xử lý theo chính sách dữ liệu.

### Bước 5: Ngừng dùng nhưng vẫn bảo toàn khả năng đọc lịch sử

Một sự kiện hoặc phiên bản cũ nên đi qua trạng thái đề xuất ngừng dùng, có cảnh báo, xác nhận consumer đã chuyển, rồi mới kết thúc hỗ trợ phát mới theo chính sách. Ngày ngừng phát không có nghĩa được xóa định nghĩa hoặc bộ chuyển đổi cần cho dữ liệu lịch sử.

Với producer không thể nâng cấp ngay, phải chọn rõ: tiếp tục nhận qua bộ chuyển đổi trong một thời hạn, hạn chế chức năng, hay từ chối có quan sát lỗi. Không đặt một ngày rồi âm thầm mất dữ liệu từ các phiên bản còn được người dùng sử dụng.

## 9. Giữ tính liên tục của chỉ số và giải thích điểm gãy

Chỉ số không chỉ là tên sự kiện. Một định nghĩa tối thiểu còn bao gồm:

- Đối tượng đếm: sự kiện, công việc, người dùng hay không gian làm việc.
- Điều kiện được tính và bị loại.
- Cửa sổ thời gian, múi giờ và cách xử lý dữ liệu đến muộn.
- Quy tắc nhận diện, khử trùng và nối bảng.
- Những phiên bản hợp đồng được hỗ trợ.

Tại Nhịp, nhóm định nghĩa một chỉ số học tập: **số công việc được tạo thành công từ thao tác thủ công hoặc mẫu trong production**. Chỉ số loại công việc nhập dữ liệu, dù `task_created` vẫn ghi nhận chúng. Lý do là nhóm đang kiểm chứng trải nghiệm bắt đầu tạo công việc, không phải tốc độ chuyển dữ liệu từ sản phẩm khác.

Tập dữ liệu giả định sau đã được kiểm tra hợp lệ, không có bản ghi trùng và cùng một khoảng thời gian:

| Phiên bản | Thủ công | Từ mẫu | Nhập dữ liệu | Tổng sự kiện |
|---|---:|---:|---:|---:|
| 1.x | 22 | 8 | 10 | 40 |
| 2.0.0 | 36 | 14 | 10 | 60 |
| Tổng | 58 | 22 | 20 | 100 |

Sau ánh xạ đúng hai tên thuộc tính, chỉ số là `58 + 22 = 80` công việc. Các cách làm sai dẫn tới kết quả khác:

- Chỉ đọc `creation_source` làm bỏ sót 50 công việc đủ điều kiện trong phiên bản mới, còn 30.
- Đếm mọi `task_created` mà quên điều kiện nguồn tạo cho kết quả 100.
- Cộng hai luồng song song chứa cùng kết quả mà không khử trùng sẽ đếm thừa.

Con số 80 là công việc, không phải 80 người dùng hoặc 80 nhóm đã được kích hoạt. Muốn đánh giá activation ở cấp nhóm phải thêm tiêu chí giá trị, cửa sổ và đếm nhóm duy nhất tương ứng.

Khi phát hiện lỗi theo dõi, cần tách hai câu hỏi: “Điều gì đã xảy ra với người dùng?” và “Cách quan sát của chúng ta đã đổi như thế nào?”. Nếu có thể khôi phục từ dữ liệu gốc đủ tin cậy, tạo bản dữ liệu hiệu chỉnh có truy vết và kiểm tra lại các báo cáo liên quan. Nếu không thể, ghi rõ khoảng dữ liệu không so sánh được. Không tự nhân một hệ số để tạo vẻ liên tục khi không có cơ sở.

Thay đổi giữa một thí nghiệm có thể làm hai nhóm được ghi nhận khác nhau. Trước khi diễn giải hiệu quả, phải kiểm tra độ phủ phiên bản, nguồn phát và tỷ lệ thiếu sự kiện theo từng nhóm. Cải thiện công cụ đo không được nhầm thành cải thiện sản phẩm.

## 10. Đưa taxonomy vào nhịp làm việc của nhóm sản phẩm

### Một quy trình thay đổi gọn nhưng có trách nhiệm

```mermaid
flowchart TD
    A["Đề xuất câu hỏi đo lường"] --> B["Tìm định nghĩa đang có để tránh trùng"]
    B --> C["Viết hợp đồng và ca nghiệm thu"]
    C --> D["Phân tích tương thích và ảnh hưởng chỉ số"]
    D --> E["Phê duyệt và triển khai giới hạn"]
    E --> F{"Dữ liệu thực tế đạt tiêu chí?"}
    F -->|Có| G["Công bố trạng thái và lịch sử thay đổi"]
    F -->|Không| H["Dừng mở rộng và điều tra sai lệch"]
    H --> C
```

Một đề xuất thay đổi nên trả lời: tại sao cần, ai sử dụng, tên và điều kiện phát, dữ liệu thu thập, ảnh hưởng tới lịch sử, cách chuyển đổi và người chịu trách nhiệm. Gắn việc này vào tiêu chí hoàn thành tính năng sẽ hiệu quả hơn thu dọn dữ liệu nhiều tháng sau ra mắt.

### Phân công trách nhiệm

| Vai trò | Trách nhiệm chính |
|---|---|
| PM hoặc chủ sở hữu nghiệp vụ | Chốt câu hỏi, ý nghĩa hành vi, điều kiện tính chỉ số và mức quan trọng |
| Kỹ sư producer | Triển khai đúng mốc phát, kiểu dữ liệu, khả năng gửi lại và độ tin cậy |
| Phân tích hoặc kỹ thuật dữ liệu | Đánh giá tương thích, chuẩn hóa, khử trùng, chất lượng và tác động báo cáo |
| QA | Kiểm thử các đường đi thành công, thất bại, thử lại và khác nền tảng |
| Đầu mối bảo vệ dữ liệu | Rà soát trường thu thập, truy cập, lưu giữ và yêu cầu liên quan |

Trong nhóm nhỏ, một người có thể kiêm nhiều vai trò, nhưng mỗi quyết định vẫn cần một người chịu trách nhiệm rõ. Taxonomy có chủ sở hữu không có nghĩa mọi thay đổi nhỏ phải chờ một hội đồng lớn.

### Theo dõi chất lượng sau phát hành

Các tín hiệu hữu ích gồm:

- Tỷ lệ bản ghi vi phạm hợp đồng theo producer và phiên bản.
- Tỷ lệ thiếu thuộc tính bắt buộc hoặc xuất hiện giá trị ngoài danh mục.
- Tỷ lệ trùng theo khóa đã thống nhất.
- Độ trễ nhận dữ liệu và mức dữ liệu đến sau thời điểm chốt báo cáo.
- Độ phủ phiên bản mới trong phạm vi triển khai dự kiến.
- Chênh lệch giữa kết quả nghiệp vụ và dữ liệu phân tích trên cùng phạm vi đối chiếu.

Ví dụ, tỷ lệ vi phạm hợp đồng có thể tính bằng số bản ghi không đạt chia cho tổng số bản ghi được kiểm tra, trong cùng producer, phiên bản và cửa sổ thời gian. Phải báo cả tử số, mẫu số và phạm vi kiểm tra. “Không có lỗi” trên 10 bản ghi thử không chứng minh cả hệ thống production đang chính xác.

Đối chiếu bảng nghiệp vụ cũng cần thận trọng: trạng thái hiện tại có thể không giữ những đối tượng đã xóa, còn luồng sự kiện có độ trễ. Chỉ so sánh khi đã căn chỉnh đơn vị đếm, thời gian và quy tắc loại trừ. Số lượng giảm không tự động chứng minh lỗi theo dõi; đó có thể là thay đổi hành vi thật hoặc một đợt triển khai chưa phủ toàn bộ.

## 11. Sản phẩm mẫu: gói chuyển phiên bản tại Nhịp

### Bối cảnh và đầu vào

PM cần giữ chỉ số tạo công việc ở mục 9 khi đổi tên thuộc tính sang `create_method`. Dùng đúng tập 100 sự kiện đã hợp lệ, không trùng ở mục đó: 40 bản ghi phiên bản 1.x và 60 bản ghi phiên bản 2.0.0. Quyết định cần hỗ trợ là đánh giá trải nghiệm tạo thủ công và từ mẫu, không phải nhập dữ liệu. Các con số vẫn là dữ liệu học tập giả định.

### Đầu ra: phiếu quyết định và tiêu chí nghiệm thu

| Thành phần bàn giao | Quy tắc đã chốt cho ca này |
|---|---|
| Sự thật nghiệp vụ | Một công việc mới được kho nghiệp vụ trung tâm ghi nhận thành công; không thay nghĩa `task_created` |
| Hợp đồng mới | `2.0.0` dùng `properties.create_method` thay `properties.creation_source`; giữ các giá trị `manual`, `template`, `import` và ý nghĩa các trường còn lại |
| Dữ liệu cũ | `1.0.0`, `1.1.0` tiếp tục đọc bằng bộ chuyển đổi cũ; không sửa payload lịch sử thành phiên bản mới |
| Đơn vị và thời gian chỉ số | Đếm `task_id` duy nhất trong cùng cửa sổ theo `occurred_at` UTC đã chốt; chỉ production; nguồn `manual` hoặc `template` |
| Gửi lại | Cùng lần xảy ra giữ nguyên `event_id`; khử trùng trước khi tính chỉ số. Nếu hai `event_id` cùng tuyên bố tạo một `task_id`, điều tra và vẫn chỉ đếm công việc đó một lần |
| Trách nhiệm | PM chốt nghĩa và điều kiện tính; kỹ sư dịch vụ chốt mốc phát; nhóm dữ liệu sở hữu ánh xạ và đối chiếu; QA xác nhận các ca dưới đây |
| Cho phép mở rộng | Tập đối chiếu 100 bản ghi phải cho kết quả 80 công việc; không thiếu trường bắt buộc, không sai phân đoạn và không có chênh lệch chưa giải thích |
| Khi lỗi | Dừng mở rộng producer mới, giữ dữ liệu thô, gắn cờ phần chưa tin cậy và sửa ánh xạ trước khi công bố lại; không mặc định nguồn thiếu là `manual` |

Quy tắc đọc đầu vào được bàn giao cùng phiếu, để mọi consumer dùng cùng một quyết định:

| Đầu vào | Xử lý tại lớp chuẩn hóa | Đóng góp vào chỉ số |
|---|---|---|
| 1.0.0 hoặc 1.1.0, `creation_source=manual/template` | Ánh xạ sang nguồn chuẩn, giữ mã và thời điểm xảy ra | Một công việc sau khử trùng |
| 2.0.0, `create_method=manual/template` | Ánh xạ sang cùng nguồn chuẩn | Một công việc sau khử trùng |
| Phiên bản đã hỗ trợ, nguồn là `import` | Hợp lệ trong luồng sự kiện, gắn nhãn nhập dữ liệu | Không tính vào chỉ số này |
| Gửi lại cùng `event_id`, cùng nội dung nghiệp vụ | Giữ một đại diện; lưu dấu vết gửi lại theo chính sách | Không cộng thêm |
| Phiên bản chưa hỗ trợ hoặc thiếu nguồn bắt buộc | Cách ly khỏi lớp đã kiểm chứng, cảnh báo theo producer; báo số bản ghi bị cách ly | Chưa được tính, không công bố như số đầy đủ |

Các ca nghiệm thu dùng cấu trúc **Given–When–Then**:

1. **Given** một công việc tạo thành công từ mẫu ở 1.1.0, **When** đọc `creation_source`, **Then** nguồn chuẩn là `template` và công việc được tính một lần. Không yêu cầu `template_id` nếu hợp đồng vẫn coi trường đó là tùy chọn.
2. **Given** cùng sự thật nghiệp vụ ở 2.0.0, **When** đọc `create_method`, **Then** kết quả phân đoạn giống bản 1.1.0 tương đương, không rơi vào nhóm thiếu nguồn.
3. **Given** yêu cầu tạo thất bại hoặc mới lưu cục bộ, **When** kiểm tra luồng kết quả trung tâm, **Then** không có `task_created` cho lần tạo chưa thành công đó.
4. **Given** một sự kiện hợp lệ đã nhận, **When** nhận lại cùng `event_id` do thử gửi lại, **Then** chỉ số không tăng thêm.
5. **Given** producer gửi `schema_version=3.0.0` chưa có bộ đọc, **When** xử lý, **Then** bản ghi vào nhánh cảnh báo, không đoán nguồn và không âm thầm mất dấu.

### Vì sao chọn thiết kế này và xử lý biên

- **Giữ tên sự kiện, đổi phiên bản hợp đồng:** sự thật tạo thành công không đổi, chỉ đường dẫn thuộc tính đổi. Cách này tránh phân mảnh cùng hành vi nhưng vẫn buộc consumer nhận biết cấu trúc khác.
- **Dùng một lớp chuẩn hóa dùng chung:** dashboard, funnel và thí nghiệm nhận cùng một nguồn chuẩn, giảm nguy cơ mỗi báo cáo tự xử lý thiếu một phiên bản.
- **Chốt đơn vị công việc và khóa khử trùng riêng:** `event_id` xử lý gửi lại, còn `task_id` bảo vệ đơn vị chỉ số; không thay mã sự kiện bằng mã người dùng.
- **Đặt điều kiện dừng bằng bằng chứng:** đối chiếu đúng tập 100 bản ghi tạo ra `22 + 8 + 36 + 14 = 80` công việc. Đây là ca nghiệm thu chuyển đổi, chưa đủ kết luận mẫu cải thiện giá trị sản phẩm.

**Nhánh biên:** Nếu một producer cũ chưa nâng cấp, tiếp tục nhận bằng ánh xạ 1.x trong phạm vi hỗ trợ đã công bố. Nếu bản ghi không đủ dữ kiện, cách ly và báo độ phủ thay vì ép vào nguồn mặc định. Chỉ ngừng hỗ trợ phát cũ sau khi kiểm kê producer và consumer; vẫn giữ định nghĩa và bộ chuyển đổi phục vụ lịch sử.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|
| Giữ `task_created` nhưng di động phát ngay khi bấm lưu | Đồng nhất ý định với kết quả; tăng funnel dù yêu cầu thất bại | Sai: bấm lưu → `task_created`. Đúng: bấm lưu → sự kiện gửi yêu cầu; kết quả trung tâm thành công mới → `task_created` |
| Cho rằng thêm thuộc tính tùy chọn luôn là minor an toàn | Consumer có thể từ chối trường lạ; dữ liệu bị chặn sau phát hành | Kiểm tra producer cũ và consumer hiện tại, bổ sung ca có/không có trường trước khi chốt cấp phiên bản |
| Đổi tên trường rồi sửa từng dashboard tùy ý | Bỏ sót consumer và dữ liệu lịch sử; chỉ số giảm giả | Lập danh sách phụ thuộc, ánh xạ theo phiên bản ở lớp dùng chung và đối chiếu tập mã sự kiện cố định |
| Tạo `event_id` mới mỗi lần gửi lại | Nhầm lần truyền với lần xảy ra; khử trùng theo mã không còn hiệu lực | Sinh mã một lần cho kết quả nghiệp vụ, giữ mã trong hàng đợi gửi lại; kiểm thử nhận hai lần nhưng chỉ tính một |
| Biến nguồn thiếu thành `manual` | Che lỗi hợp đồng và làm sai so sánh thủ công với mẫu | Cách ly bản ghi thiếu trường bắt buộc theo phiên bản, báo số lượng và sửa producer; không suy đoán nguồn |
| Sửa định nghĩa cũ hoặc xóa bộ đọc sau khi ngừng phát | Mất cách giải mã lịch sử; biểu đồ trước và sau không còn tái lập được | Giữ định nghĩa bất biến theo phiên bản, lưu lịch sử thay đổi và bộ đọc cũ; chú thích điểm gãy khi không khôi phục được |

## Bài thực hành

Các bài độc lập, tăng dần từ định nghĩa đến tính chỉ số, xử lý ngoại lệ và đề xuất tổng hợp. Không cần triển khai một hệ thống thu thập thật.

### Bài 1. Chốt sự thật nghiệp vụ

Một ứng dụng đặt lịch có bốn mốc: bấm xác nhận, lưu yêu cầu cục bộ, máy chủ nhận yêu cầu, máy chủ giữ chỗ thành công. PM cần đếm số lượt đặt lịch được giữ chỗ thành công; một lần bấm có thể thất bại. Hãy viết một dòng từ điển cho `booking_confirmed`, gồm điều kiện phát, đơn vị đếm, nguồn chính thức, khóa khử trùng và ít nhất hai trường hợp loại trừ. Không thu thập tên hay số điện thoại khách.

### Bài 2. Tính trên hai phiên bản

Trong cùng cửa sổ đã chốt, production có các công việc duy nhất sau: 1.1.0 gồm 12 `manual`, 5 `template`, 3 `import`; 2.0.0 gồm 9 `manual`, 6 `template`, 5 `import`. Hai bản ghi trong nhóm `template` của 2.0.0 được gửi lại thêm một lần với cùng `event_id`; ngoài ra có 4 công việc `manual` ở staging. Tính chỉ số tạo thành công từ thủ công hoặc mẫu, nêu thứ tự lọc/ánh xạ/khử trùng và giải thích tại sao không cộng tất cả các lượt nhận.

### Bài 3. Không đoán dữ liệu thiếu

Nhóm nhận bốn bản ghi của bốn công việc khác nhau, tất cả ở production: A là 1.1.0 với `creation_source=template` nhưng không có `template_id`; B là 2.0.0 thiếu `create_method`; C là 3.0.0 với `create_method=manual` nhưng chưa có bộ đọc; D là 2.0.0 với `create_method=import`. Hợp đồng 1.1.0 giữ `template_id` tùy chọn. Lập bảng xử lý từng bản ghi và mức đóng góp vào chỉ số; đề xuất một cảnh báo và cách ghi chú báo cáo khi còn B, C chưa xử lý.

### Bài 4. Đề xuất thay đổi an toàn

Bạn phụ trách trải nghiệm tạo công việc của Nhịp. Hợp đồng hiện tại là `task_created` phiên bản `1.1.0` như đã mô tả. Nhóm muốn làm ba việc:

1. Thêm `template_category` tùy chọn để phân tích những nhóm mẫu được dùng nhiều.
2. Đổi `creation_source` thành `create_method`.
3. Trên di động, phát `task_created` ngay khi người dùng bấm lưu vì kết quả máy chủ có thể đến chậm.

Chỉ số đang theo dõi là số công việc tạo thành công từ thao tác thủ công hoặc mẫu trong production. Nhóm chưa có dữ liệu nào chứng minh mọi lần bấm lưu đều thành công.

Hãy viết đề xuất ngắn cho từng thay đổi: có giữ cùng sự kiện không, mức thay đổi hợp đồng dự kiến, consumer cần kiểm tra và cách bảo toàn chỉ số. Không cần chọn một công cụ phân tích cụ thể.

## Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án và lập luận cho Bài 1–4</summary>

**Bài 1:** Một định nghĩa đạt yêu cầu: `booking_confirmed` phát bởi dịch vụ đặt lịch sau khi giữ chỗ thành công; đơn vị là một lượt đặt lịch có `booking_id` duy nhất; `event_id` ổn định cho cùng lần xác nhận khi gửi lại. Loại yêu cầu thất bại và yêu cầu mới lưu cục bộ, không phát từ client cho cùng kết quả. Chỉ gửi mã đặt lịch và thông tin tối thiểu cần cho phép đo, không tên/số điện thoại. Như vậy sự kiện chứng minh kết quả cần đếm, không chỉ chứng minh một ý định. Nếu có hủy rồi đặt lại, phải định nghĩa mã lượt đặt mới và sự kiện hủy riêng, không xóa ngược sự thật đã xác nhận.

**Bài 2:** Kết quả là `(12 + 5) + (9 + 6) = 32` công việc. Chỉ lấy production và phiên bản đã hỗ trợ, kiểm tra hợp đồng, ánh xạ `creation_source`/`create_method`, khử trùng theo `event_id`, chọn nguồn `manual`/`template` rồi đếm `task_id` duy nhất theo cửa sổ `occurred_at`. Hai lượt gửi lại không phải công việc mới; 8 công việc `import` và 4 công việc staging không thuộc chỉ số. Cộng mọi lượt nhận sẽ trộn môi trường, nguồn và số lần truyền nên không còn đo cùng một đối tượng.

**Bài 3:** Bảng quyết định không gộp lỗi dữ liệu với trường hợp bị loại khỏi chỉ số:

| Bản ghi | Xử lý và lý do | Đóng góp đã kiểm chứng |
|---|---|---|
| A | Hợp lệ: `template_id` vẫn tùy chọn trong 1.1.0 | 1 công việc từ mẫu |
| B | Cách ly: thiếu `create_method` bắt buộc | Chưa tính, chưa xác định nguồn |
| C | Cách ly: chưa hỗ trợ hợp đồng 3.0.0 | Chưa tính, không suy đoán từ hình dạng payload |
| D | Hợp lệ nhưng nguồn là nhập dữ liệu | 0 trong chỉ số này |

Phần đã kiểm chứng đóng góp 1 công việc, không được công bố là tổng đầy đủ của cả bốn. Cảnh báo phải chỉ ra phiên bản/producer và số bản ghi cách ly; báo cáo ghi rõ 2 bản ghi chưa diễn giải được, cần sửa B và phê duyệt bộ đọc C trước khi tính lại. Không lấy A cộng B, C bằng một nguồn mặc định để làm đủ mẫu số.

**Bài 4:** Cần tách ba quyết định thay vì gộp mọi thay đổi dưới một số phiên bản:

**Thay đổi 1:** Có thể là bổ sung tương thích nếu nghĩa sự kiện không đổi, thuộc tính thực sự tùy chọn và consumer chấp nhận trường mới. Cần định nghĩa danh mục, cách xử lý thiếu dữ liệu, trách nhiệm khi danh mục mẫu đổi và liệu cần chụp nhóm mẫu tại thời điểm tạo hay không. Không dùng tên mẫu hoặc nội dung do người dùng nhập làm giá trị tự do nếu không cần thiết.

**Thay đổi 2:** Giữ cùng sự thật nghiệp vụ nhưng phá vỡ đường dẫn thuộc tính đang được dùng. Chuẩn bị hợp đồng major hoặc cơ chế chuyển tiếp được quy định rõ; lớp chuẩn hóa phải nhận cả tên cũ và mới. Kiểm tra các dashboard, funnel, thí nghiệm và tác vụ sử dụng trường này trước khi ngừng hỗ trợ bản cũ.

**Thay đổi 3:** Không giữ tên `task_created` với ý nghĩa cũ. Lượt bấm là ý định, không chứng minh kết quả lưu thành công. Có thể bổ sung sự kiện như `task_create_submitted` để đo cảm nhận chờ hoặc điểm rơi trong funnel, đồng thời giữ kết quả chính thức làm nguồn của chỉ số tạo thành công. Nếu sản phẩm cần đánh giá giá trị ngoại tuyến, định nghĩa riêng mốc lưu cục bộ và chỉ số tương ứng thay vì đổi nghĩa âm thầm.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao taxonomy chỉ thống nhất cách đặt tên vẫn chưa đủ để bảo đảm một funnel đáng tin?
2. `schema_version` khác phiên bản ứng dụng ở điểm nào khi cần đọc dữ liệu lịch sử?
3. Vì sao giữ nguyên kiểu số nhưng đổi đơn vị từ đồng sang nghìn đồng vẫn có thể là thay đổi phá vỡ hợp đồng?
4. Điều gì xảy ra nếu dùng gói dịch vụ hiện tại để phân đoạn mọi sự kiện quá khứ?
5. Sau khi sửa lỗi phát trùng, biểu đồ giảm có chứng minh sản phẩm kém đi không? Cần kiểm tra gì trước?
6. Vì sao ngày ngừng phát phiên bản cũ không đồng nghĩa được xóa bộ đọc lịch sử?

<details>
<summary>Mở đáp án câu hỏi tự kiểm tra 1–6</summary>

1. Cùng tên vẫn có thể chỉ lần bấm, lần lưu cục bộ hoặc kết quả thành công. Phải thống nhất điều kiện phát, đơn vị đếm và loại trừ thì các bước funnel mới so sánh được.
2. Phiên bản ứng dụng chỉ bản phát hành phần mềm; `schema_version` chỉ hợp đồng giải mã một loại sự kiện. Một ứng dụng có thể phát nhiều hợp đồng, nên chỉ biết phiên bản ứng dụng chưa xác định đủ ý nghĩa từng bản ghi.
3. Consumer tiếp tục đọc cùng kiểu số nhưng diễn giải sai giá trị gấp một nghìn lần. Tính tương thích bao gồm đơn vị và ý nghĩa, không chỉ cú pháp; cần trường hoặc hợp đồng mới cùng ánh xạ rõ ràng.
4. Người nâng gói sẽ bị chuyển phân khúc cho cả hành vi trước khi nâng. Phải chụp thuộc tính tại thời điểm xảy ra hoặc nối bảng lịch sử có hiệu lực theo thời gian để trả lời đúng câu hỏi quá khứ.
5. Không. Đó có thể là thay đổi phép quan sát; cần kiểm tra khóa trùng, mốc phát hành, độ phủ phiên bản, phạm vi thời gian và dữ liệu nghiệp vụ. Chỉ hiệu chỉnh lịch sử khi có bằng chứng; nếu không, chú thích điểm gãy.
6. Dữ liệu đã lưu vẫn cần định nghĩa và ánh xạ cũ để tái lập chỉ số. Ngừng phát mới là chính sách producer, còn khả năng đọc lịch sử là cam kết khác đối với consumer.

</details>

## Checklist nghiệm thu

- [ ] Mỗi sự kiện quan trọng có câu hỏi sản phẩm, người sở hữu và consumer được liệt kê.
- [ ] Điều kiện phát nêu mốc nghiệp vụ, đơn vị quan sát, nguồn chính thức và ít nhất một trường hợp không phát.
- [ ] Hợp đồng ghi kiểu dữ liệu, đơn vị, tập giá trị, trường bắt buộc/tùy chọn và điều kiện liên trường.
- [ ] `event_id` ổn định khi gửi lại; ca nhận lặp không làm tăng chỉ số.
- [ ] Từng thay đổi được đánh giá cả ngữ nghĩa lẫn cấu trúc, với producer cũ và consumer hiện tại.
- [ ] Mọi phiên bản đang hỗ trợ có ánh xạ được kiểm thử trên tập dữ liệu đối chiếu xác định.
- [ ] Phiên bản chưa hỗ trợ và trường bắt buộc bị thiếu có đường cách ly, cảnh báo và thống kê độ phủ.
- [ ] Chỉ số ghi rõ đối tượng đếm, nguồn được tính, môi trường, cửa sổ, múi giờ và chính sách dữ liệu đến muộn.
- [ ] Đợt chuyển phiên bản có tiêu chí mở rộng, người quyết định dừng và cách xử lý bản ghi đã sai.
- [ ] Không có tiêu đề công việc, email hoặc nội dung tự do không cần thiết trong payload; quyền truy cập và lưu giữ đã được rà soát.
- [ ] Ngày ngừng phát cũ, phụ thuộc consumer, định nghĩa lịch sử và chú thích điểm gãy được lưu cùng quyết định phát hành.

## Tổng kết

Điểm cốt lõi không phải tìm một số phiên bản “đúng” cho mọi trường hợp. Đó là biết sự thật nào được ghi nhận, thay đổi nào làm đứt hợp đồng, và bằng chứng nào cho phép so sánh trước với sau. Khi taxonomy và lịch sử phiên bản rõ ràng, nhóm sản phẩm có thể dùng số liệu để ưu tiên, ra mắt và điều chỉnh hướng phát triển mà không phải tranh luận lại ý nghĩa của từng biểu đồ.

## Tài liệu tham khảo

- [Twilio Segment: Protocols Tracking Plan](https://www.twilio.com/docs/segment/protocols/tracking-plan/create): Tra cách mô tả sự kiện, thuộc tính và quản lý phiên bản sự kiện trong một tracking plan. Đây là một cách triển khai bằng công cụ, không phải taxonomy bắt buộc cho mọi sản phẩm.
- [Snowplow: Versioning, patching, and marking schemas as superseded](https://docs.snowplow.io/docs/fundamentals/schemas/versioning/): Tra quản lý thay đổi và tương thích của schema dữ liệu. Snowplow dùng SchemaVer; không đồng nhất các cấp của nó với quy ước `MAJOR.MINOR.PATCH` nội bộ minh họa trong bài.
- [CNCF CloudEvents: Specification](https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md): Tra các thuộc tính ngữ cảnh và tham chiếu schema của sự kiện. Payload Nhịp là hợp đồng riêng để học, không được mô tả là bản ghi tuân thủ CloudEvents.
