# Liên kết dòng phí với chỉ định, lần thực hiện hoặc lần cấp thuốc

> **Trọng tâm:** Mỗi dòng phí phải giải thích được “vì sao có khoản này, dựa vào sự kiện nguồn nào, thuộc lượt nào, ai chịu và đã điều chỉnh ra sao”. Liên kết bằng mã sự kiện giả lập bất biến, không bằng tên người bệnh hoặc nội dung chuyên môn.
>
> Bài thuộc chương **Viện phí**, chỉ phân tích vận hành nghiệp vụ y tế. Riêng nguồn “lần cấp thuốc” trong tên bài chỉ được xem như một **sự kiện sổ cái lịch sử trừu tượng đã tồn tại**. Bài không mô tả sản phẩm, số lượng thuốc, cách sử dụng, quy trình cấp phát hay thao tác vật lý; không hướng dẫn chẩn đoán, điều trị hoặc thực hiện thanh toán. Mọi mã, số tiền và quy tắc dưới đây đều là dữ liệu học tập giả lập.

## Mục tiêu học tập

- Phân biệt nguồn yêu cầu, bằng chứng thực hiện, phiên bản kết quả và hiệu lực tài chính của một dòng phí.
- Chọn căn cứ ghi nhận phí theo một chính sách được phê duyệt, không suy ra từ việc có lịch hẹn hoặc kết quả mới.
- Mô tả liên kết nguồn, chống ghi trùng, phân bổ trách nhiệm và chuỗi điều chỉnh có lưu vết.
- Đối chiếu một ca giả lập có hủy dịch vụ đã có số thu lịch sử, sửa kết quả và hợp nhất hồ sơ trùng mà không làm mất dấu nguồn phí.

## 1. Vấn đề nghiệp vụ cần giải quyết

Một bảng kê chỉ có tên dịch vụ và số tiền có thể cộng đúng nhưng vẫn tính trùng hoặc tính sai đối tượng. Cùng một yêu cầu có thể phát sinh nhiều thông điệp: được tiếp nhận, có một lần thực hiện, có bản kết quả đầu và có bản kết quả sửa. Nếu mỗi thông điệp đều tạo thêm dòng phí, tổng tiền sẽ sai dù phép cộng không sai.

Ở chiều ngược lại, chỉ liên kết tất cả chi phí với hồ sơ người bệnh sẽ không phân biệt được nhiều lượt độc lập, nhiều lần thực hiện hợp lệ hoặc một lần gửi lại dữ liệu. Khi có tranh chấp, bộ phận viện phí không biết dòng nào cần giữ, dòng nào cần điều chỉnh.

Các kỹ thuật BA cơ bản như cách viết yêu cầu hay cách phỏng vấn không được trình bày lại. Trọng tâm là những quyết định nghiệp vụ đặc thù khi nối dữ liệu vận hành cơ sở y tế với viện phí.

## 2. Phân biệt các đối tượng trước khi nối dữ liệu

| Đối tượng | Câu hỏi nó trả lời | Không được dùng để tự suy ra |
|---|---|---|
| Hồ sơ người bệnh | Đây là hồ sơ định danh nào trong hệ thống? | Mọi khoản phí đều thuộc cùng một lượt hoặc cùng bên chi trả |
| Lịch hẹn | Nhu cầu sử dụng thời gian, địa điểm đã được ghi nhận thế nào? | Đã có tiếp nhận, đã thực hiện hoặc đã phát sinh khoản phải trả |
| Lượt khám/lượt tiếp nhận | Hoạt động đang thuộc ngữ cảnh vận hành nào? | Mọi yêu cầu trong lượt đều đã hoàn thành |
| Chỉ định/yêu cầu dịch vụ | Hoạt động nào đã được yêu cầu theo nghiệp vụ nguồn? | Có bao nhiêu lần thực hiện hợp lệ hoặc mặc nhiên có phí |
| Lần thực hiện | Sự kiện thực hiện cụ thể nào được nguồn xác nhận? | Mọi bản tin về sự kiện đó là các lần thực hiện khác nhau |
| Kết quả và phiên bản | Bản thông tin đầu ra nào là bản hiện hành, bản nào đã được thay thế? | Mỗi bản sửa là một dịch vụ mới cần thu thêm |
| Sự kiện lịch sử loại H | Sổ nguồn đã ghi nhận một sự kiện lịch sử trừu tượng nào? | Nội dung, sản phẩm hoặc các bước tạo ra sự kiện đó |
| Dòng phí | Khoản ghi nhận tài chính nào được hình thành theo căn cứ và quy tắc nào? | Đã thu đủ tiền, đã được bên bảo hiểm chấp nhận hoặc không còn được điều chỉnh |
| Phân bổ trách nhiệm | Phần khoản phí nào hiện được gán cho từng bên? | Số tiền thực nhận từ bên đó |
| Bảng kê/chứng từ tài chính | Những dòng nào được tập hợp tại một phiên bản chốt? | Nội dung nguồn được phép sửa theo chứng từ |

**Nguồn nghiệp vụ** cho biết sự kiện đã được hệ thống có thẩm quyền xác nhận. **Quy tắc viện phí** cho biết sự kiện ấy có làm phát sinh hiệu lực tài chính hay không. Hai lớp phải được nối với nhau nhưng không được gộp thành một trạng thái.

Ví dụ, một yêu cầu bị hủy chưa chắc phải hoàn toàn bộ khoản đã ghi nhận; phải kiểm tra căn cứ, thời điểm hiệu lực và chính sách đã áp dụng. Ngược lại, yêu cầu vẫn còn hiệu lực chưa đủ để kết luận một lần thực hiện mới đã xảy ra.

## 3. Chọn đúng căn cứ cho một dòng phí

### 3.1. Ba kiểu căn cứ trong phạm vi bài

| Kiểu căn cứ | Khi nào được xem xét trong mô hình giả lập? | Điều cần chốt với chủ nghiệp vụ |
|---|---|---|
| Sự kiện yêu cầu | Chính sách cho phép ghi nhận trước từ yêu cầu hợp lệ | Là dự kiến hay đã có hiệu lực tài chính? Điều kiện chuyển tiếp và điều chỉnh là gì? |
| Sự kiện thực hiện | Chính sách ghi nhận theo từng lần thực hiện được nguồn xác nhận | Một yêu cầu có thể có nhiều lần thực hiện tính phí không? Cách nhận biết lần hợp lệ? |
| Sự kiện lịch sử loại H | Chỉ tiếp nhận tham chiếu sổ cái lịch sử đã có | Mã nguồn và phiên bản nào là căn cứ tài chính? Ai được xác nhận liên kết? |

Không có quy tắc chung rằng cơ sở nào cũng phải dùng một kiểu. BA phải ghi rõ chính sách được phê duyệt cho nhóm phí đang khảo sát. Bảng này là mô hình phân tích, không phải quy định thu viện phí hoặc quy định bảo hiểm.

### 3.2. Một dòng có một căn cứ tài chính chính, có thể có nhiều bằng chứng

Giả sử dòng phí được lập từ sự kiện yêu cầu. Khi nguồn xác nhận một lần thực hiện, có hai khả năng phải phân biệt:

- **Bổ sung bằng chứng cho dòng hiện có:** không có hiệu lực tiền mới; chỉ thêm liên kết chứng minh và lịch sử quyết định.
- **Một hiệu lực tiền mới được chính sách cho phép:** cần một căn cứ riêng, quy tắc riêng và kiểm tra không trùng với khoản đã ghi nhận trước.

Không được tự tạo dòng thứ hai chỉ vì nhận được một thông điệp mang loại sự kiện khác. Tương tự, một bản kết quả sửa chỉ bổ sung bằng chứng hoặc mở yêu cầu xem xét; bản sửa không tự chứng minh rằng có thêm một lần thực hiện.

Nếu một dòng tổng hợp nhiều căn cứ, cần bảng chi tiết đóng góp từng căn cứ và quy tắc chống cộng lặp. Nếu một căn cứ được phân rã thành nhiều thành phần phí, từng thành phần phải có mã phân biệt và chính sách rõ ràng. Trong bài này dùng mô hình đơn giản: một dòng phí cho một căn cứ chính, phân bổ các bên nằm dưới dòng đó chứ không nhân bản dòng gốc.

## 4. Mô hình liên kết tối thiểu, không sao chép nội dung chuyên môn

Tất cả mã ví dụ là chuỗi giả lập không mang nghĩa. Không mã hóa loại dịch vụ, danh tính hoặc nội dung chuyên môn vào mã. Các vai trò “yêu cầu”, “thực hiện”, “kết quả” dưới đây chỉ giúp đọc sơ đồ; đường liên kết thực tế trong bài chỉ chứa mã sự kiện nguồn và phiên bản.

```mermaid
flowchart LR
    A[Ngữ cảnh định danh và lượt] --> B[Sự kiện nguồn có mã bất biến]
    B --> C[Kiểm tra căn cứ và phiên bản quy tắc]
    C --> D[Dòng phí có hiệu lực]
    B -. Bằng chứng bổ sung .-> D
    D --> E[Phân bổ phần từng bên chịu]
    D --> F[Phiên bản bảng kê]
    G[Sự kiện sửa hoặc hủy] --> H[Quyết định tài chính có thẩm quyền]
    H --> I[Dòng điều chỉnh tham chiếu dòng gốc]
    I --> E
    D -. Lịch sử nguồn .-> J[Truy vết phiên bản]
    H -. Người và lý do .-> K[Nhật ký kiểm toán]
```

### 4.1. Các trường nghiệp vụ đề xuất

| Trường | Ý nghĩa cần thống nhất |
|---|---|
| `charge_line_id` | Mã dòng phí duy nhất; không đổi khi sửa nhãn hiển thị |
| `source_namespace` | Miền định danh nguồn được quản lý; tránh hai hệ thống tình cờ cấp cùng mã |
| `basis_event_id`, `basis_revision` | Mã và phiên bản sự kiện làm căn cứ tài chính chính |
| `supporting_event_refs` | Các cặp mã sự kiện, phiên bản bổ sung bằng chứng; không chứa nội dung chuyên môn |
| `person_context_ref`, `encounter_context_ref` | Tham chiếu định danh và lượt theo quyền truy cập; giữ ngữ cảnh tại thời điểm ghi nhận |
| `account_ref` | Tài khoản/tập hợp công nợ nghiệp vụ liên quan, không phải tài khoản ngân hàng |
| `rule_ref`, `rule_revision` | Quy tắc viện phí đã áp dụng và phiên bản đã được duyệt |
| `price_snapshot_ref` | Tham chiếu bản chụp giá tài chính dùng lúc ghi nhận; không lấy giá hiện hành để viết lại lịch sử |
| `amount`, `currency` | Số tiền có dấu và đơn vị tiền của dòng; bài dùng VND |
| `allocation_revision` | Phiên bản phân bổ trách nhiệm các bên trên dòng |
| `adjusts_line_id`, `adjustment_reason_ref` | Dòng gốc bị điều chỉnh và tham chiếu quyết định có thẩm quyền |
| `recorded_at`, `effective_at` | Thời điểm ghi nhận và thời điểm hiệu lực; phục vụ xử lý dữ liệu đến muộn |
| `decision_ref`, `actor_ref` | Quyết định và chủ thể chịu trách nhiệm; lưu trong vùng được phân quyền |

Đây là mô hình khái niệm phục vụ làm rõ yêu cầu, không phải cấu trúc FHIR hoặc đặc tả API sẵn dùng. Trường tham chiếu không đồng nghĩa với quyền mở tài liệu nguồn. Bộ phận viện phí có thể được biết “nguồn tồn tại, phiên bản được xác nhận, đủ điều kiện tài chính” mà không được đọc kết quả chi tiết.

Các bằng chứng trong ví dụ dùng cùng `source_namespace` với căn cứ chính của dòng. Nếu một bằng chứng đến từ miền khác, tham chiếu ấy phải giữ miền riêng cùng mã và phiên bản; không suy ra quan hệ chỉ từ hai mã trần trùng nhau.

### 4.2. Ví dụ một dòng, chỉ dùng tham chiếu nguồn mờ nghĩa

```json
{
  "charge_line_id": "d9a71f03",
  "source_namespace": "64bf820a",
  "basis_event_id": "2c9e71a8",
  "basis_revision": 1,
  "supporting_event_refs": [
    {"event_id": "719c0f4b", "revision": 1}
  ],
  "person_context_ref": "3b2e91d4",
  "encounter_context_ref": "5c0a17f8",
  "account_ref": "a62d08e7",
  "rule_ref": "7dc140f2",
  "rule_revision": 3,
  "price_snapshot_ref": "f041d2c9",
  "amount": 300000,
  "currency": "VND",
  "allocation_revision": 1,
  "adjusts_line_id": null
}
```

Dòng trên là ví dụ dịch vụ trừu tượng A. Người đọc không thể suy ra nội dung chuyên môn từ `2c9e71a8`. Chỉ hệ thống nguồn hoặc người có quyền mới phân giải được tham chiếu. Không đưa tên người bệnh, mã định danh thật hay bản kết quả vào thông điệp tài chính hoặc nhật ký lỗi.

## 5. Quy tắc liên kết và chống ghi trùng

### 5.1. Những bất biến phải giữ

1. **Tồn tại và đúng ngữ cảnh:** mã nguồn phải được xác nhận, thuộc đúng ngữ cảnh có thẩm quyền; không tìm nguồn bằng tên gần giống rồi tự ghép.
2. **Có căn cứ đủ điều kiện:** sự kiện tồn tại chưa đủ; phải xác định trạng thái nguồn và quy tắc tài chính cho phép.
3. **Không mất căn cứ gốc:** mọi dòng đã có hiệu lực giữ liên kết nguồn và phiên bản ban đầu. Một chỉnh sửa mới tạo lịch sử mới.
4. **Không nhân phí theo số bên chi trả:** một khoản 300.000 VND chia hai bên vẫn có tổng gốc 300.000 VND.
5. **Không nhân phí theo số phiên bản kết quả:** bản thay thế không mặc nhiên là lần thực hiện mới.
6. **Không chốt theo lịch hẹn:** lịch trùng hoặc lịch bị dời phải được xác minh theo sự kiện nguồn, không phải số dòng phí mong muốn.
7. **Không tự hợp nhất tài chính khi gộp hồ sơ:** hợp nhất định danh không tự hủy, chuyển bên chịu hoặc cộng dồn các khoản đã ghi nhận.

### 5.2. Gửi lại cùng sự kiện và trùng nghiệp vụ là hai vấn đề khác nhau

**Gửi lại cùng sự kiện:** nguồn gửi lại cùng mã, cùng phiên bản và cùng ý nghĩa. Hệ thống phải trả về kết quả đã xử lý hoặc bỏ qua hiệu lực tiền lặp. Đây là tính lũy đẳng: xử lý lại không làm phát sinh khoản mới.

**Trùng nghiệp vụ:** hai mã nguồn khác nhau có thể thực chất mô tả cùng một hoạt động. Không được xóa một bên chỉ vì số tiền bằng nhau. Cần bằng chứng từ nguồn và quyết định có thẩm quyền; trong lúc chưa rõ, đặt ứng viên phí mới vào diện cần đối soát.

Khóa chống lặp đề xuất cho mô hình một căn cứ, một thành phần:

```text
source_namespace
+ basis_event_id
+ basis_revision
+ financial_component_ref
+ effect_role
```

`effect_role` phân biệt ghi nhận gốc và hiệu lực điều chỉnh đã được duyệt. Khóa này chỉ là thiết kế minh họa. Cần làm rõ thêm:

- Nguồn phải giữ mã ổn định khi gửi lại; nếu không, cần cơ chế nhận diện trùng nghiệp vụ riêng.
- Cùng khóa nhưng nội dung tiền mâu thuẫn phải bị giữ để đối soát, không âm thầm ghi đè.
- Phiên bản nguồn mới **không tự** tạo dòng gốc mới. Quy tắc phải xác định đó là bổ sung bằng chứng, không ảnh hưởng tiền hay cần điều chỉnh chênh lệch.
- Hai lần xử lý đồng thời cùng căn cứ chỉ được tạo một hiệu lực tiền hợp lệ. Yêu cầu nghiệm thu phải bao gồm trường hợp đồng thời, không chỉ thử gửi lần lượt.
- Thay phiên bản quy tắc không phải cách né chống trùng. Không tính lại khoản cũ nếu chưa có quyết định điều chỉnh.

### 5.3. Sự kiện đến muộn hoặc sai thứ tự

Nếu một sự kiện thực hiện đến trước sự kiện yêu cầu liên quan, hệ thống có thể giữ ứng viên trong hàng chờ đối soát theo chính sách. Không tạo một yêu cầu giả để làm đầy dữ liệu. Nếu sự kiện hủy đến sau khi bảng kê đã chốt, không sửa ngầm dữ liệu của bản đã chốt; cần tạo chuỗi điều chỉnh theo trạng thái chứng từ và chính sách tài chính đã được chủ nghiệp vụ xác nhận.

Trường hợp nguồn không truy cập được cũng cần phân biệt “chưa xác minh được” với “nguồn không tồn tại”. Thiếu quyền đọc không phải lý do bỏ qua kiểm tra hoặc mở rộng quyền cho mọi nhân viên viện phí.

## 6. Tách trạng thái nghiệp vụ nguồn, trạng thái phí và số thu

Các nhãn sau là quy ước minh họa trong bài, không phải danh mục bắt buộc của tiêu chuẩn nào:

| Lớp | Trạng thái/giá trị minh họa | Điều cần tránh |
|---|---|---|
| Nguồn | Đã được xác nhận, đã bị thay thế, có sự kiện hủy | Cho phép bộ phận viện phí tự sửa trạng thái nguồn |
| Ứng viên phí | Đang dự kiến, cần đối soát, đủ căn cứ | Cộng ứng viên vào công nợ như khoản đã có hiệu lực |
| Dòng phí đã ghi nhận | Có hiệu lực; có các dòng điều chỉnh tham chiếu | Đổi số tiền gốc thành 0 rồi mất lịch sử |
| Phân bổ | Dự kiến, đã duyệt trong mô hình, đang tranh chấp | Xem phân bổ nội bộ là bên bảo hiểm đã chấp nhận thực tế |
| Số thu/hoàn lịch sử | Số đã được sổ liên quan xác nhận tại thời điểm báo cáo | Đồng nhất với phí hoặc thực hiện lại giao dịch từ màn hình liên kết |

Một dòng gốc đã điều chỉnh toàn phần vẫn còn trong lịch sử. Hiệu lực ròng được tính từ dòng gốc cộng các dòng điều chỉnh hợp lệ, không phải cộng đồng thời một bản tổng thay thế với toàn bộ bản cũ.

```text
Phí ròng = Tổng dòng gốc có hiệu lực + Tổng điều chỉnh có dấu

Phí ròng = Phần người bệnh chịu + Phần bên bảo hiểm chịu
           + Phần bên khác chịu (nếu có)

Số thực nhận ròng từ một bên = Số nhận lịch sử - Số hoàn lịch sử

Chênh lệch đối soát của một bên = Phần bên đó chịu - Số thực nhận ròng
```

Chênh lệch dương cần đối soát khoản còn thiếu; chênh lệch âm cần xem xét khoản thừa. Công thức không tự tạo nghĩa vụ hoàn tiền, không khẳng định khoản bảo hiểm sẽ được chấp nhận và không thay thế quy trình phê duyệt. Nếu có khoản tạm giữ, tranh chấp hoặc đối trừ, phải tách rõ trước khi diễn giải số dư.

## 7. Sản phẩm mẫu: truy được phí mà không mở nội dung nguồn

### 7.1. Dữ kiện và giả định

Cơ sở giả lập có hồ sơ `3b2e91d4`, lượt `5c0a17f8`, tài khoản công nợ `a62d08e7`. A, B, C chỉ là nhãn dịch vụ trừu tượng, không mang ý nghĩa chuyên môn. Chỉ dùng các mã sự kiện sau làm liên kết nguồn:

| Vai trò giải thích trong bài | Mã sự kiện nguồn giả lập | Phiên bản |
|---|---|---:|
| Yêu cầu của A | `719c0f4b` | 1 |
| Xác nhận lần thực hiện của A | `2c9e71a8` | 1 |
| Yêu cầu của B | `4ea103cf` | 1 |
| Xác nhận lần thực hiện của B | `9b64d210` | 1 |
| Yêu cầu của C | `c805f312` | 1 |
| Xác nhận hủy C có thẩm quyền | `6fda0271` | 1 |
| Thông báo về bản kết quả sửa của B | `0d8a4c52` | 1 |
| Quyết định hợp nhất định danh đã được duyệt | `73e5b0a9` | 1 |

Không mã nào chứa nội dung yêu cầu, kết quả hoặc danh tính. Thông báo về bản sửa chỉ tham chiếu đến phiên bản nguồn mà người có quyền có thể xác minh; lớp tài chính không sao chép bản kết quả.

Giả định chính sách học tập:

- A và B ghi nhận phí theo sự kiện thực hiện đã được xác nhận.
- C được chính sách giả lập cho phép ghi nhận trước theo sự kiện yêu cầu. C chưa có sự kiện thực hiện, và có sẵn số thu lịch sử liên quan. Đây không phải mặc định áp dụng tại cơ sở thực tế.
- Quyết định hủy C hợp lệ dẫn đến điều chỉnh toàn phần khoản C, không có thành phần phí giữ lại trong ca này.
- Phân bổ trách nhiệm trong ca đã được duyệt theo thỏa thuận giả lập. Không có thuế, giảm giá, bên thứ ba khác, tranh chấp, tạm giữ hoặc đối trừ.
- Chỉ theo dõi ảnh chụp sổ tài chính có sẵn, không thực hiện giao dịch thanh toán.

### 7.2. Trạng thái trước hủy

Đơn vị tất cả cột tiền là VND.

| Dòng phí | Nhãn | Căn cứ chính | Bằng chứng bổ sung | Phí | Người bệnh chịu | Bảo hiểm chịu |
|---|---|---|---|---:|---:|---:|
| `d9a71f03` | A | `2c9e71a8` v1 | `719c0f4b` v1 | 300.000 | 120.000 | 180.000 |
| `e34019a7` | B | `9b64d210` v1 | `4ea103cf` v1 | 200.000 | 80.000 | 120.000 |
| `2f7580c6` | C | `c805f312` v1 | Không có | 250.000 | 100.000 | 150.000 |
| **Tổng trước hủy** | | | | **750.000** | **300.000** | **450.000** |

Ảnh chụp sổ thu cho biết người bệnh đã có số nhận lịch sử 300.000, chưa có số hoàn; bên bảo hiểm chưa có số thực nhận. Hai thông tin này tách khỏi việc xác định căn cứ phí.

### 7.3. Nhận lại sự kiện của B

Nguồn gửi lại `9b64d210` v1. Khóa chống lặp đã trỏ đến `e34019a7`, nội dung tối thiểu nhất quán. Kết quả mong đợi:

- Vẫn chỉ có một dòng gốc B có hiệu lực.
- Tổng phí vẫn 750.000, không thành 950.000.
- Nhật ký tiếp nhận có thể ghi nhận hai lần nhận thông điệp; số lần nhận thông điệp không phải số lần tính phí.

Nếu nguồn gửi mã khác nhưng bộ phận nguồn nghi ngờ cùng một hoạt động, mở trường hợp đối soát thay vì tự áp dụng kết luận trên chỉ theo số tiền.

### 7.4. Hủy C sau khi có số thu lịch sử

Sự kiện `6fda0271` v1 được xác minh đúng phạm vi và có quyết định tài chính hợp lệ. Tạo dòng điều chỉnh `b1d629a0` tham chiếu dòng gốc `2f7580c6`, dùng `6fda0271` v1 làm căn cứ điều chỉnh. Dòng gốc vẫn giữ căn cứ `c805f312` v1.

| Dòng | Tham chiếu dòng bị điều chỉnh | Số tiền có dấu | Người bệnh chịu có dấu | Bảo hiểm chịu có dấu |
|---|---|---:|---:|---:|
| `b1d629a0` | `2f7580c6` | -250.000 | -100.000 | -150.000 |
| **Ròng sau hủy, gồm cả ba dòng gốc** | | **500.000** | **200.000** | **300.000** |

Tại ảnh chụp ngay sau điều chỉnh phí, số thực nhận từ người bệnh vẫn là 300.000, nên chênh lệch là `200.000 - 300.000 = -100.000`. Trong giả định không có khoản khác của ca, đây là khoản thừa cần xử lý theo quyết định đã duyệt, chưa phải bằng chứng đã hoàn.

Một ảnh chụp sổ lịch sử muộn hơn xác nhận đã có khoản hoàn 100.000. Khi đó số thực nhận ròng là `300.000 - 100.000 = 200.000`; phần người bệnh không còn chênh lệch. Bên bảo hiểm vẫn có phần chịu 300.000 và số thực nhận 0, nên còn chênh lệch 300.000. Bài chỉ đối chiếu hai ảnh chụp, không mô tả cách tạo giao dịch hoàn.

**Điểm thiết kế:** hủy nguồn, điều chỉnh phí, phê duyệt khoản thừa và ghi nhận số hoàn là những sự kiện khác nhau. Không cập nhật đồng loạt thành “xong” chỉ từ một thông báo hủy.

### 7.5. Kết quả B được sửa có lưu vết

Nguồn thông báo `0d8a4c52` v1 về bản kết quả sửa, có quan hệ thay thế với bản trước tại hệ thống nguồn. Người có thẩm quyền xác nhận đây là sửa thông tin, không có lần thực hiện mới và không có quyết định thay đổi phí.

Lớp tài chính bổ sung tham chiếu bằng chứng `0d8a4c52` v1 theo lịch sử thay đổi, giữ nguyên căn cứ chính `9b64d210` v1 của `e34019a7`. Phí B vẫn 200.000. Tổng ròng vẫn 500.000. Không sao chép nội dung kết quả và không xóa tham chiếu cũ khỏi lịch sử.

Nếu thực tế có quyết định xem xét lại khoản phí, xử lý thành một yêu cầu tài chính độc lập có căn cứ và phê duyệt. Không dùng việc “kết quả đã sửa” làm quy tắc tự động cộng hoặc trừ tiền.

### 7.6. Hợp nhất hồ sơ và phát hiện lịch hẹn trùng

Một hồ sơ giả lập khác `9c7a35e0` được xác định là trùng với `3b2e91d4`. Sau rà soát và phê duyệt thủ công, sự kiện `73e5b0a9` v1 xác nhận ánh xạ định danh. Báo cáo hiện hành có thể hiển thị định danh đã hợp nhất, nhưng các dòng đã ghi nhận vẫn giữ ngữ cảnh lịch sử và dấu vết ánh xạ.

Việc này không tạo thêm lần thực hiện, không xóa dòng phí và không chuyển 300.000 phần bảo hiểm sang người bệnh. Nếu phát hiện hai khoản phí thực sự trùng sau khi nhìn toàn bộ hồ sơ, cần điều tra từng căn cứ nguồn rồi mới quyết định tài chính riêng.

Một cặp lịch hẹn trùng cũng không tạo thêm phí: kiểm tra xem có một hay nhiều lượt và căn cứ hợp lệ. Không tự gộp hai lượt chỉ vì lịch hẹn có cùng thông tin hiển thị. Ca này giả định chỉ có các căn cứ đã liệt kê, nên tổng ròng cuối cùng không đổi.

### 7.7. Tiêu chí chấp nhận cho ca

Sản phẩm đầu ra là bộ liên kết nguồn và quy tắc tại mục 4, bảng dòng gốc tại mục 7.2, dòng điều chỉnh tại mục 7.4 và các tiêu chí dưới đây. Ảnh chụp cuối ca có **ba dòng gốc, một dòng điều chỉnh, phí ròng 500.000 VND**, người bệnh chịu 200.000 và bảo hiểm chịu 300.000. Các dòng lịch sử không bị xóa; sau ảnh chụp xác nhận số hoàn, chênh lệch người bệnh bằng 0 và chênh lệch bảo hiểm là 300.000 VND.

| Mã kiểm chứng | Given — Có sẵn | When — Khi | Then — Kết quả bắt buộc |
|---|---|---|---|
| AC-01 | Một trong ba dòng gốc hoặc dòng điều chỉnh, người tra cứu có quyền phù hợp | Mở giải trình căn cứ | Truy được đúng mã, phiên bản nguồn, quy tắc và ngữ cảnh lịch sử; không lấy ngữ cảnh hiển thị mới để thay lịch sử |
| AC-02 | Dòng B đã tồn tại theo `9b64d210` v1 | Cùng sự kiện được nhận lại, kể cả đồng thời | Không thêm dòng gốc, không đổi tổng tiền; vẫn ghi nhận được các lần tiếp nhận |
| AC-03 | Phí trước hủy 750.000 và quyết định hủy C hợp lệ | Ghi nhận hiệu lực điều chỉnh đã duyệt | Dòng `b1d629a0` giữ liên kết `2f7580c6`; phí ròng là `750.000 - 250.000 = 500.000` |
| AC-04 | Điều chỉnh C có phân bổ -100.000 và -150.000 | Đối chiếu các bên chịu | Phân bổ ròng `200.000 + 300.000 = 500.000`; không nhân đôi dòng gốc cho từng bên |
| AC-05 | Người bệnh đã có số nhận 300.000 | So sánh ảnh chụp trước và sau khi sổ lịch sử xác nhận hoàn 100.000 | Trước đó chỉ báo chênh lệch -100.000, không báo đã hoàn; sau đó thực nhận ròng 200.000, chênh lệch bằng 0 |
| AC-06 | Không có lần thực hiện mới hoặc quyết định thay đổi phí | Nhận bản kết quả sửa, phát hiện lịch hẹn trùng hoặc nhận ánh xạ hợp nhất đã duyệt | Giữ phí ròng 500.000 và căn cứ gốc; chỉ thêm lịch sử bằng chứng hoặc ánh xạ phù hợp |
| AC-07 | Người tra cứu được xem căn cứ tài chính nhưng không được đọc kết quả | Đi theo liên kết nguồn hoặc xuất bảng giải trình | Không lộ nội dung kết quả qua cả đường dẫn lẫn bản xuất; ghi nhật ký truy cập theo phạm vi được phép |

### 7.8. Vì sao chọn thiết kế này?

1. **Căn cứ chính tách khỏi bằng chứng bổ sung:** lần thực hiện B giữ vai trò căn cứ, bản sửa chỉ nối thêm bằng chứng. Nhờ vậy sự kiện thông tin không tự biến thành khoản thu mới.
2. **Dòng điều chỉnh tham chiếu dòng gốc:** giữ được cả khoản C ban đầu lẫn quyết định giảm, thay vì làm tổng hiện hành đúng nhưng không giải trình được bảng kê cũ.
3. **Phân bổ tách khỏi số thực nhận:** chênh lệch -100.000 ngay sau hủy không bị báo nhầm là đã hoàn. Chỉ ảnh chụp sổ muộn hơn mới xác nhận số thực nhận ròng 200.000.
4. **Ánh xạ định danh và kiểm tra quyền tách khỏi liên kết phí:** hợp nhất hồ sơ đã duyệt không thay căn cứ, và việc xem dòng phí không cấp thêm quyền đọc kết quả. Hai nhánh này bảo vệ lịch sử và phạm vi truy cập khi dữ liệu thay đổi.

## 8. Quyền truy cập và trách nhiệm xác nhận

| Vai trò nghiệp vụ | Phạm vi cần có trong thiết kế giả lập | Giới hạn quan trọng |
|---|---|---|
| Bộ phận quản lý sự kiện nguồn | Xác nhận tính hợp lệ, phiên bản và quan hệ thay thế của nguồn trong phạm vi được giao | Không vì quyền nguồn mà tự đổi giá hoặc phân bổ viện phí |
| Nhân viên viện phí | Xem căn cứ tối thiểu, phí, phân bổ và trạng thái đối soát theo cơ sở/lượt được phân công | Không tự sửa sự kiện thực hiện hoặc nội dung kết quả |
| Người phê duyệt tài chính | Xác nhận điều chỉnh hoặc ngoại lệ theo thẩm quyền | Không xóa dòng gốc hoặc che người khởi tạo |
| Bộ phận quản lý định danh | Xem bằng chứng cần thiết và quyết định hợp nhất theo phân quyền | Không tự hủy phí chỉ vì phát hiện hồ sơ trùng |
| Bộ phận đối chiếu bảo hiểm | Xem phần trách nhiệm, căn cứ tối thiểu và phiên bản thỏa thuận liên quan | Không mặc nhiên được đọc toàn bộ hồ sơ chuyên môn |
| Kiểm toán được cấp quyền | Đọc chuỗi căn cứ, quyết định, thay đổi và nhật ký trong phạm vi kiểm tra | Không có quyền sửa khoản đã kiểm tra |
| Người bệnh hoặc người được ủy quyền | Xem bản giải thích phí phù hợp với quyền đại diện và phạm vi được phép | Không thấy dữ liệu của người khác hoặc toàn bộ nhật ký kỹ thuật |

Quyền phải được kiểm tra tại nơi phân giải tham chiếu, không chỉ tại màn hình danh sách. Một mã mờ nghĩa vẫn có thể liên kết đến dữ liệu riêng tư; không coi việc dùng mã thay tên là đã hết rủi ro.

Mỗi quyết định quan trọng cần biết: ai khởi tạo, ai duyệt nếu cần, lý do, thời điểm hiệu lực, mã nguồn và dòng bị ảnh hưởng. Thông tin nguồn gốc giải thích dòng phí được hình thành thế nào; nhật ký kiểm toán giải thích ai đã truy cập hoặc tác động. Hai loại bằng chứng bổ sung cho nhau, không thay thế nhau.

## 9. Liên hệ tiêu chuẩn và giới hạn áp dụng

HL7 FHIR R4 phân biệt dữ liệu cơ sở phục vụ tính phí với giao dịch tài chính thực tế. `ChargeItem` có thể mang ngữ cảnh lượt, tài khoản và tham chiếu dịch vụ; nó không đồng nghĩa với một khoản tiền đã thu. Điều này củng cố yêu cầu tách căn cứ nguồn, quy tắc và hiệu lực tiền trong mô hình của bài. [HL7 FHIR R4 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html).

`Invoice` R4 mô tả chứng từ tập hợp các khoản với thành phần giá; dòng chứng từ có lựa chọn tham chiếu `ChargeItem` hoặc mã tính phí. Nếu hệ thống chỉ trao đổi mã tính phí trên chứng từ, việc duy trì truy vết sự kiện chi tiết vẫn cần được giải quyết trong thiết kế liên quan. Không suy ra rằng một tham chiếu nguồn tự là chứng từ tài chính hợp lệ theo pháp luật Việt Nam. [HL7 FHIR R4 — Invoice](https://hl7.org/fhir/R4/invoice.html).

`Provenance` hỗ trợ mô tả nguồn gốc và hoạt động tạo, sửa phiên bản tài nguyên, bao gồm tham chiếu phiên bản khi cần phân biệt. Bài vận dụng ý tưởng giữ căn cứ phiên bản, không tuyên bố mô hình trường đề xuất là cấu trúc tài nguyên này. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html).

`AuditEvent` tập trung vào ghi nhận sự kiện phục vụ kiểm toán và an toàn thông tin, khác mục đích với giải thích nguồn gốc của dữ liệu. Vì vậy quyền truy cập và hành vi đọc/sửa cần dấu vết riêng, không chỉ một cột ghi chú trên dòng phí. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html).

Các tài liệu tham chiếu ở đây cố định ở bản R4 4.0.1 để tránh trộn tên trường giữa các phiên bản. Khi triển khai cần chọn phiên bản, hồ sơ triển khai và thỏa thuận liên thông cụ thể. Tiêu chuẩn trao đổi dữ liệu không tự quyết định mức thu, tỷ lệ bảo hiểm, quyền truy cập hay thủ tục chứng từ của cơ sở.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Có phí nhưng thiếu mã nguồn | Không giải trình được khoản thu | Giữ ứng viên ngoài tổng có hiệu lực hoặc đánh dấu ngoại lệ trên khoản lịch sử; xác minh có thẩm quyền, không bịa mã |
| Nguồn và dòng phí khác lượt | Gán sai công nợ | Chặn ứng viên, đối soát ngữ cảnh; khoản đã ghi nhận cần quyết định sửa có dấu vết |
| Đếm thông điệp khi một yêu cầu có nhiều lần thực hiện | Bỏ sót lần hợp lệ hoặc thu lặp lần đã nhận lại | Phân biệt mã từng sự kiện và chính sách tính theo lần; không đếm số thông điệp |
| Ghi nhận trước rồi lại ghi khi có bằng chứng | Tính hai lần cùng khoản | Bổ sung bằng chứng vào khoản hiện có nếu không có hiệu lực tiền mới được duyệt |
| Sửa kết quả tạo dòng phí mới | Thu thêm không có căn cứ | Tách lịch sử kết quả và hiệu lực tài chính; yêu cầu chứng cứ sự kiện mới nếu chính sách cần |
| Cùng nguồn, cùng khóa nhưng số tiền khác | Ghi đè lịch sử hoặc che xung đột | Đối soát xung đột; giữ cả dấu vết tiếp nhận và quyết định cuối |
| Gộp hồ sơ làm mất định danh cũ | Đứt truy vết chứng từ | Giữ ánh xạ và ngữ cảnh gốc; không tự chuyển bên chịu |
| Ghi đè bản đã chốt khi điều chỉnh đến muộn | Báo cáo hiện hành khác bản đã phát hành nhưng không có giải thích | Quản lý phiên bản và tham chiếu điều chỉnh theo chính sách chứng từ |
| Sự kiện lịch sử loại H chỉ có văn bản tự do | Dễ ghép nhầm và lộ dữ liệu không cần thiết | Chỉ nhận mã nguồn, phiên bản và xác nhận tài chính tối thiểu; thiếu thì đối soát |
| Áp bảng giá hoặc tỷ lệ phân bổ mới lên toàn bộ lịch sử | Tính lại mọi khoản cũ ngoài ý muốn | Dùng bản chụp và phiên bản đã áp dụng; điều chỉnh cũ cần quyết định riêng |

Khi một ngoại lệ chưa được giải quyết, báo cáo phải hiển thị phạm vi chưa đối soát thay vì trình bày tổng như đã hoàn toàn chốt. Không cho người dùng “sửa cho khớp” bằng cách xóa nguồn hoặc dồn chênh lệch vào phần người bệnh chịu.

## Bài thực hành

### Bài 1: Một căn cứ, nhiều thông điệp

Nguồn giả lập `51fe092a` có sự kiện `af270d61` v1 làm căn cứ cho một khoản dịch vụ trừu tượng 180.000 VND. Chính sách chỉ cho một dòng phí theo căn cứ này. Có bốn thông điệp đến:

1. `af270d61` v1.
2. Gửi lại `af270d61` v1 với nội dung tối thiểu giống lần đầu.
3. `ca018e73` v1 thông báo bản kết quả sửa, không có lần thực hiện mới.
4. `af270d61` v1 nhưng thông điệp ghi số tiền đề nghị 190.000 VND.

Hãy xác định số dòng gốc có hiệu lực, ảnh hưởng của từng thông điệp, tình huống cần đối soát và dữ liệu tối thiểu cần để người có quyền giải trình. Không cộng tiền theo số thông điệp.

### Bài 2: Điều chỉnh trách nhiệm mà không nhầm với số thu

Một ca độc lập khác có tổng phí gốc 600.000 VND, người bệnh chịu 240.000 và bảo hiểm chịu 360.000. Một khoản dịch vụ trừu tượng có dòng gốc `f6a07c19` trị giá 150.000, trong đó người bệnh chịu 60.000 và bảo hiểm chịu 90.000. Sự kiện `8e73a9b0` v1 và quyết định được duyệt cho phép điều chỉnh toàn phần dòng này.

Ảnh chụp sổ cho biết người bệnh đã có số nhận 240.000, chưa có số hoàn; bảo hiểm chưa có số thực nhận. Không có khoản khác, tạm giữ hoặc đối trừ.

Hãy tính phí ròng, phần từng bên chịu, chênh lệch đối soát theo bên; chỉ rõ thông tin nào chưa đủ để nói đã hoàn. Mô tả liên kết dòng điều chỉnh bằng mã nguồn và dòng gốc, không sửa số tiền dòng gốc thành 0.

### Bài 3: Sai ngữ cảnh và thiếu quyền xác minh

Một ca độc lập có dòng `c61e8a04` trị giá 220.000 VND, căn cứ `d140a6c3` v1, thuộc lượt `4ef9102b`. Người bệnh chịu 88.000 và bảo hiểm chịu 132.000. Có hai thông tin mới:

- Ứng viên phí từ `32bd879a` v1 đề nghị thêm 220.000 VND nhưng tham chiếu lượt `095bc42e`. Nhãn hiển thị giống dòng cũ; nguồn hiện tạm không xác minh được nên chưa biết có trùng nghiệp vụ hay không.
- Thông báo `eb9ca801` v2 có xác nhận tối thiểu rằng đây là bản kết quả sửa liên quan dòng cũ, không có lần thực hiện mới hoặc quyết định thay đổi phí. Nhân viên viện phí chỉ có quyền đọc xác nhận tối thiểu, không được mở nội dung kết quả.

Hãy lập bảng gồm từng thông tin mới, trạng thái xử lý, hiệu lực tiền được phép tại ảnh chụp hiện tại và bằng chứng cần giữ. Nêu tổng phí, phần từng bên chịu lúc này và cách xử lý yêu cầu mở kết quả của nhân viên. Không tự kết luận hai lượt là một hoặc xin quyền rộng để bỏ qua kiểm tra.

### Bài 4: Thiết kế nghiệm thu chuỗi sổ cái lịch sử

Đây là ca độc lập, **H chỉ là bản ghi sổ cái lịch sử trừu tượng đã tồn tại**. Không suy diễn nội dung hoặc cách tạo bản ghi H. Dữ kiện cho phép đối chiếu:

| Thành phần | Dữ kiện giả lập |
|---|---|
| Dòng gốc | `f41b06a9`, căn cứ `a8dc301f` v1, phí 400.000 VND; người bệnh chịu 160.000, bảo hiểm chịu 240.000 |
| Ngữ cảnh gốc | Hồ sơ `704a2f81`, lượt `bc69d201`; nguồn có miền định danh `08e1af54` |
| Gửi lại nguồn | Nhận lại `a8dc301f` v1, cùng nội dung tối thiểu |
| Phiên bản lịch sử bổ sung | `a8dc301f` v2 là thông tin sửa của bản ghi H, tự nó không có hiệu lực tiền |
| Quyết định tài chính | `e7f09c32` v1 đã được duyệt, cho phép giảm 100.000 trên dòng gốc; phần người bệnh -40.000, bảo hiểm -60.000; dòng điều chỉnh được cấp mã `9610a4bc` |
| Quy tắc và bản chụp giá | Quy tắc `269c4e1b` v3 đã được duyệt cho các hiệu lực trong ca; bản chụp giá gốc `512d8ce0` được giữ nguyên khi điều chỉnh |
| Dấu vết quyết định | `e7f09c32` v1 giữ tham chiếu người duyệt và thời điểm hiệu lực trong sổ được phân quyền; không yêu cầu sao chép các chi tiết đó ra bảng truy vết |
| Ánh xạ định danh | `34ea9d28` v1 ghi nhận kết quả rà soát và phê duyệt thủ công: hồ sơ `704a2f81` được ánh xạ sang `c0831bd4` |
| Ảnh chụp số thực nhận | Người bệnh đã có số nhận lịch sử 160.000, chưa có số hoàn; bảo hiểm có số thực nhận 0; không có khoản khác hoặc đối trừ |

Hãy lập bảng truy vết đầu ra gồm dòng gốc, dòng điều chỉnh, căn cứ chính và bằng chứng bổ sung; giữ ngữ cảnh gốc và ánh xạ được duyệt. Tính phí ròng, phân bổ và chênh lệch từng bên. Viết **ít nhất sáu tiêu chí Given–When–Then** bao phủ gửi lại nguồn, phiên bản mới, phê duyệt điều chỉnh, hợp nhất định danh, đối soát số thu và quyền truy cập. Chỉ mô hình hóa liên kết hành chính, không thực hiện giao dịch.

### Gợi ý tự đối chiếu

<details>
<summary>Đáp án gợi ý cho bốn bài thực hành</summary>

**Bài 1:** Một dòng gốc 180.000 VND. Thông điệp 2 không thêm hiệu lực tiền; thông điệp 3 bổ sung tham chiếu bằng chứng theo quyền, không tự thêm phí. Thông điệp 4 là xung đột cùng căn cứ và phiên bản, cần đối soát, không cập nhật dòng cũ lên 190.000. Cần giữ miền nguồn, mã và phiên bản căn cứ, quy tắc đã duyệt, ngữ cảnh, lịch sử tiếp nhận, bằng chứng bổ sung và quyết định giải quyết xung đột.

**Bài 2:** Dòng điều chỉnh tham chiếu `f6a07c19`, căn cứ `8e73a9b0` v1, tiền -150.000, phần người bệnh -60.000 và bảo hiểm -90.000. Tổng ròng 450.000; người bệnh chịu 180.000, bảo hiểm chịu 270.000. Chênh lệch người bệnh `180.000 - 240.000 = -60.000`; bảo hiểm `270.000 - 0 = 270.000`. Số âm cần đối soát khoản thừa theo giả định, chưa có bằng chứng hoàn. Không lấy 240.000 đã nhận làm phí người bệnh sau điều chỉnh.

**Bài 3:**

| Thông tin | Trạng thái và hiệu lực tiền hiện tại | Bằng chứng cần giữ |
|---|---|---|
| `32bd879a` v1 | Cần đối soát, chưa được cộng vào lượt `4ef9102b`; chưa đủ bằng chứng để kết luận trùng | Mã, phiên bản, lượt nguồn `095bc42e`, thời điểm nhận và lý do chưa xác minh được; chuyển yêu cầu xác minh cho vai trò có thẩm quyền |
| `eb9ca801` v2 | Thêm liên kết bằng chứng theo lịch sử của `c61e8a04`, không tạo hiệu lực tiền | Tham chiếu bản sửa và xác nhận tối thiểu về quan hệ với dòng cũ; không sao chép nội dung kết quả |

Tổng hiện tại vẫn 220.000 VND, gồm 88.000 người bệnh chịu và 132.000 bảo hiểm chịu. Ứng viên chưa xác minh không được trộn vào tổng có hiệu lực, nhưng báo cáo phải hiển thị có phạm vi đang đối soát. Yêu cầu mở nội dung kết quả bị từ chối và được ghi nhật ký; thông tin căn cứ tài chính tối thiểu vẫn được cung cấp đúng quyền. “Nguồn tạm không xác minh được” không có nghĩa là nguồn không tồn tại.

**Bài 4:**

| Dòng | Căn cứ chính | Liên kết và bằng chứng bổ sung | Tiền / người bệnh / bảo hiểm có dấu, VND |
|---|---|---|---:|
| `f41b06a9` | Miền `08e1af54`, `a8dc301f` v1 | Giữ hồ sơ `704a2f81`, lượt `bc69d201`, quy tắc `269c4e1b` v3, bản chụp `512d8ce0`; tham chiếu lịch sử H v2 và ánh xạ được duyệt `34ea9d28` v1, không viết lại căn cứ gốc | 400.000 / 160.000 / 240.000 |
| `9610a4bc` | Quyết định `e7f09c32` v1 | `adjusts_line_id = f41b06a9`; bằng chứng `a8dc301f` v2; quy tắc `269c4e1b` v3 và tham chiếu dấu vết người duyệt, thời điểm hiệu lực qua quyết định | -100.000 / -40.000 / -60.000 |

Ròng là 300.000; người bệnh chịu 120.000 và bảo hiểm chịu 180.000. Chênh lệch tương ứng `120.000 - 160.000 = -40.000` và `180.000 - 0 = 180.000`. Chưa có số hoàn, nên chỉ kết luận có khoản thừa cần đối soát trong giả định, không báo đã hoàn. Giữ tham chiếu đến dấu vết quyết định đã được cấp quyền thay vì sao chép chi tiết người duyệt hoặc tự điền thông tin chưa được đề cung cấp.

Sáu tiêu chí nghiệm thu gợi ý:

1. **Given** dòng gốc đã có, **When** nhận lại H v1 nhất quán, **Then** không có dòng gốc hoặc hiệu lực tiền mới, kể cả tiếp nhận đồng thời; số lần nhận vẫn truy được.
2. **Given** chỉ nhận H v2, **When** chưa ghi nhận quyết định tài chính, **Then** chỉ bổ sung lịch sử, phí giữ 400.000; phiên bản mới không tự chứng minh nghĩa vụ tiền mới.
3. **Given** quyết định `e7f09c32` v1 hợp lệ, **When** ghi nhận hiệu lực đã duyệt, **Then** chỉ có một dòng `9610a4bc` -100.000 tham chiếu dòng gốc, phí ròng 300.000 và phân bổ cộng đúng 300.000; nhận lại quyết định không trừ lần hai.
4. **Given** ánh xạ `34ea9d28` v1 đã được rà soát và duyệt thủ công, **When** xem theo định danh hiện hành `c0831bd4`, **Then** vẫn truy được `704a2f81` và lượt gốc; ánh xạ không xóa phí hoặc đổi bên chịu.
5. **Given** ảnh chụp số nhận 160.000, số hoàn 0, **When** đối soát sau điều chỉnh, **Then** hiển thị chênh lệch người bệnh -40.000, bảo hiểm 180.000, không gắn nhãn đã hoàn.
6. **Given** người xem chỉ có quyền căn cứ tài chính tối thiểu, **When** tra cứu liên kết H hoặc xuất bảng truy vết, **Then** không lộ nội dung nguồn ngoài phạm vi; quyết định truy cập được ghi nhật ký. Tham chiếu mờ nghĩa không thay thế kiểm tra quyền.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao lịch hẹn được xác nhận vẫn chưa phải căn cứ tự động ghi nhận phí?
2. Căn cứ chính và bằng chứng bổ sung khác nhau ở điểm nào khi có bản kết quả sửa?
3. Vì sao khóa chống lặp có `basis_revision` vẫn cần quy tắc xử lý phiên bản mới?
4. Hai mã sự kiện khác nhau có cùng số tiền có đủ để kết luận trùng nghiệp vụ không? Vì sao?
5. Sau một điều chỉnh giảm, số thực nhận lịch sử chưa đổi. Có được báo đã hoàn khoản chênh lệch âm không?
6. Khi hồ sơ được hợp nhất có phê duyệt, điều gì phải giữ ở dòng phí? Nhật ký truy cập có thay thế lịch sử căn cứ không?

<details>
<summary>Đáp án gợi ý cho sáu câu hỏi tự kiểm tra</summary>

1. Lịch hẹn ghi nhận nhu cầu về thời gian và địa điểm, không chứng minh đã tiếp nhận hoặc có sự kiện nguồn đủ điều kiện tài chính. Cần kiểm tra đúng căn cứ và chính sách được duyệt, nếu không lịch trùng cũng có thể bị tính thành phí trùng.
2. Căn cứ chính giải thích hiệu lực tài chính của dòng; bằng chứng bổ sung giải thích hoặc xác nhận nguồn mà không mặc nhiên đổi tiền. Bản kết quả sửa chỉ tạo hiệu lực tiền khi có quyết định tài chính riêng đủ điều kiện, không phải vì có thêm phiên bản.
3. Phiên bản mới làm thay đổi khóa kỹ thuật nhưng chưa chứng minh một khoản phí mới. Quy tắc phải phân loại là bổ sung bằng chứng, không đổi tiền hoặc cần điều chỉnh được duyệt; nếu không hệ thống chống lặp bản tin vẫn có thể thu lặp nghiệp vụ.
4. Không. Đó có thể là hai lần hợp lệ hoặc hai mã mô tả cùng hoạt động; phải xác minh quan hệ tại nguồn và quyết định theo thẩm quyền. Số tiền bằng nhau chỉ là dấu hiệu để đối soát, không phải bằng chứng cho phép xóa một dòng.
5. Không. Điều chỉnh làm đổi phần chịu, còn số hoàn cần xác nhận từ sổ lịch sử liên quan. Chênh lệch âm trong các giả định của bài chỉ cho biết khoản thừa cần đối soát, không tự chứng minh giao dịch hoàn đã xảy ra.
6. Giữ mã và phiên bản căn cứ, ngữ cảnh gốc, quy tắc đã áp dụng và ánh xạ định danh có phê duyệt; không tự đổi phần các bên chịu. Nhật ký truy cập ghi ai đọc hoặc tác động, còn lịch sử căn cứ giải thích dòng được hình thành hoặc điều chỉnh thế nào; hai lớp không thay thế nhau.

</details>

## Checklist trước khi xuất bản

- [ ] Phân biệt hồ sơ, lịch hẹn, lượt, yêu cầu, lần thực hiện, kết quả và dòng phí; không lấy lịch hẹn làm bằng chứng tự động phát sinh tiền.
- [ ] Mỗi dòng có miền nguồn, mã và phiên bản căn cứ chính, ngữ cảnh lượt và quy tắc đã duyệt; tham chiếu thiếu được đưa ra đối soát, không tự bịa.
- [ ] Bằng chứng bổ sung không bị biến thành dòng gốc mới nếu không có hiệu lực tiền riêng được duyệt.
- [ ] Gửi lại nguồn nhất quán, kể cả đồng thời, chỉ tạo một hiệu lực tiền; cùng khóa khác nội dung bị giữ để đối soát.
- [ ] Phiên bản nguồn mới, hai mã nghi trùng, dữ liệu sai thứ tự và sai lượt có nhánh xử lý riêng, không tự gộp hoặc ghi đè.
- [ ] Dòng điều chỉnh giữ dòng gốc, căn cứ, lý do và thẩm quyền; bản chốt cũ vẫn giải trình được bằng chuỗi phiên bản.
- [ ] Phí ròng bằng tổng phân bổ có dấu; số thu và số hoàn lịch sử được kiểm tra riêng theo cùng ảnh chụp đối soát.
- [ ] Không báo đã hoàn hoặc bảo hiểm đã chấp nhận chỉ từ thông báo hủy, số dư hoặc phân bổ nội bộ.
- [ ] Hợp nhất định danh phải có rà soát, phê duyệt thủ công và ánh xạ; không tự xóa phí, gộp lượt hoặc đổi bên chịu.
- [ ] Kiểm tra quyền ở nơi phân giải liên kết và khi xuất dữ liệu; chỉ cấp căn cứ tối thiểu, lưu dấu vết truy cập và quyết định đúng phạm vi.
- [ ] Các mã, tình huống và số tiền đều giả lập; nguồn H chỉ là tham chiếu sổ cái lịch sử trừu tượng, không mô tả nội dung hay cách tạo ra nó.
- [ ] Đã đối chiếu bốn bài thực hành, sáu câu hỏi, các nhánh ngoại lệ và nguồn chính thống; nội dung không chuyển thành chỉ dẫn chuyên môn hoặc thao tác thanh toán.

## 10. Kết luận

Một dòng phí đáng tin cậy không chỉ có số tiền đúng mà còn có căn cứ nguồn rõ, đúng ngữ cảnh, đúng quy tắc, đúng phần từng bên chịu và lịch sử thay đổi còn nguyên. Mã sự kiện bất biến giúp nối dữ liệu; chính sách nghiệp vụ quyết định hiệu lực tài chính; phân quyền quyết định ai được giải thích đến mức nào.

Khi có gửi lại dữ liệu, hủy nguồn, sửa kết quả hoặc hợp nhất hồ sơ, câu hỏi đầu tiên là **“căn cứ tài chính nào thực sự thay đổi?”**. Chỉ thay đổi được xác minh và phê duyệt mới làm thay đổi khoản phí. Những sự kiện khác phải được lưu vết đúng vai trò, không bị biến thành các khoản thu mới.

## Tài liệu tham khảo

- [HL7 FHIR R4 4.0.1 — ChargeItem](https://hl7.org/fhir/R4/chargeitem.html): tra cứu mục Scope and Usage, Boundaries and Relationships và các tham chiếu ngữ cảnh để phân biệt dữ liệu hành chính phục vụ tính phí với giao dịch tài chính thực tế.
- [HL7 FHIR R4 4.0.1 — Invoice](https://hl7.org/fhir/R4/invoice.html): tra cứu quan hệ giữa chứng từ, tài khoản, `lineItem.chargeItem[x]` và thành phần giá; không dùng tài liệu này để suy ra nghĩa vụ hoặc thủ tục thanh toán tại Việt Nam.
- [HL7 FHIR R4 4.0.1 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra cứu hoạt động tạo hoặc sửa tài nguyên, tác nhân và tham chiếu phiên bản; hỗ trợ phân tích chuỗi căn cứ nguồn và điều chỉnh.
- [HL7 FHIR R4 4.0.1 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra cứu dấu vết an toàn thông tin và quan hệ với Provenance; dùng để phân biệt lịch sử nguồn gốc với nhật ký truy cập.
