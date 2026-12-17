# Phân biệt số thứ tự hàng đợi với mã lượt khám

> **Trọng tâm bài học:** Tách token gọi ngắn hạn khỏi mã lượt bền vững để in lại phiếu, đổi quầy hoặc chuyển hàng mà không tạo lượt và phí trùng. **Nguyên tắc cốt lõi:** Mọi thay đổi phải truy ngược được qua bản ghi hàng đợi, giữ lịch sử hiệu lực của token và chỉ hiển thị dữ liệu cần thiết cho từng vai trò.

## Mục tiêu học tập

- Phân biệt hồ sơ, lịch hẹn, lượt, bản ghi hàng đợi, token và đối tượng dịch vụ/kết quả bằng đối tượng được định danh và phạm vi sử dụng.
- Lập ma trận trước/sau cho in lại phiếu, thay token, đổi quầy và chuyển hàng, chỉ rõ mã nào được giữ hoặc tạo mới.
- Viết tiêu chí nghiệm thu kiểm chứng chuyển hàng nhất quán, hai thao tác đồng thời và yêu cầu gửi lại không sinh dữ liệu trùng.
- Tính riêng số lượt, số bản ghi hàng đợi, token, bản in, thời gian chờ và số tiền thuần từ dữ kiện giả lập.
- Thiết kế dữ liệu bảng gọi và quyền tra cứu để token không trở thành bằng chứng sở hữu hồ sơ hay quyền xem kết quả.

## 1. Bài toán tiếp nhận: cùng một lượt có thể được gọi bằng nhiều số

Tại cơ sở giả lập An Hòa, người bệnh nhận phiếu `A-024`, được chuyển sang khu B và nhận số `B-011`. Sau đó họ làm mất phiếu và đề nghị cấp lại. Nếu phần mềm dùng số đang hiển thị làm mã lượt khám, việc đổi hàng có thể tạo một lượt mới, thu tiền lần hai hoặc làm mất liên kết đến dịch vụ đã đăng ký.

Bài học tập trung vào cách phân tích nghiệp vụ để số gọi phục vụ việc điều phối, còn định danh lượt giữ được chuỗi xử lý xuyên suốt tiếp nhận, dịch vụ, kết quả và viện phí. Người học cần mô tả được:

- Đối tượng mà từng mã định danh đại diện, phạm vi duy nhất và thời gian có hiệu lực.
- Quy tắc cấp lại phiếu, đổi token gọi, chuyển hàng và đổi quầy mà không tự tạo lượt khám mới.
- Cách gọi người bệnh kín đáo, phân quyền tra cứu và chỉ trao đổi dữ liệu cần thiết.
- Đối soát lượt, bản ghi hàng đợi, dịch vụ và tiền theo đúng đơn vị đếm.

Toàn bộ mã, thời điểm và số tiền dưới đây là dữ liệu giả lập. Các trạng thái hàng đợi là thiết kế minh họa, không phải bộ mã bắt buộc của ngành. Bài chỉ phân tích vận hành hành chính; không mô tả phân loại lâm sàng, chẩn đoán hoặc điều trị.

## 2. Tách đúng các đối tượng trước khi đặt tên mã

### 2.1. Sáu loại mã dễ bị dùng lẫn

| Đối tượng | Câu hỏi nghiệp vụ | Mã minh họa | Phạm vi sử dụng |
|---|---|---|---|
| Hồ sơ người bệnh | Đang quản lý thông tin của ai? | `PAT-SIM-041` | Theo người bệnh qua nhiều lần sử dụng dịch vụ |
| Lịch hẹn | Đã dự kiến phục vụ khi nào, tại đâu? | `APT-SIM-081` | Quản lý đặt, đổi và hủy lịch |
| Lượt khám/lượt tiếp nhận | Đợt phục vụ cụ thể nào đang được xử lý? | `ENC-SIM-031` | Liên kết vận hành của một lượt theo quy tắc cơ sở |
| Bản ghi tham gia hàng đợi | Lượt này đang hoặc từng chờ công đoạn nào? | `QE-SIM-101` | Theo dõi một lần vào một hàng đợi |
| Token gọi, thường gọi là số thứ tự | Người đang chờ nhận biết lời gọi nào? | `A-024` | Hiển thị/gọi trong một phạm vi và thời hạn xác định |
| Chỉ định/yêu cầu dịch vụ và kết quả | Dịch vụ nào được yêu cầu, kết quả nào phát sinh? | `ORD-SIM-011`, `RES-SIM-011` | Chuỗi thực hiện dịch vụ, trả kết quả và lưu phiên bản |

Mã hồ sơ không đại diện cho một lượt, vì cùng một người có thể có nhiều lượt hợp lệ. Lịch hẹn chưa chứng minh người bệnh đã đến. Số thứ tự không chứng minh người cầm phiếu là chủ của lượt. Mã lượt cũng không thay thế mã riêng của chỉ định, kết quả hay giao dịch viện phí.

Theo [HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html), Encounter và Appointment có mục đích khác nhau; sự kiện mở hoặc mức gộp Encounter còn phụ thuộc tổ chức. Khi áp dụng vào cơ sở, BA phải chốt ranh giới của “lượt khám”, không mặc định mỗi lần đổi phòng hoặc đổi số gọi đều mở Encounter mới.

### 2.2. Một lượt có thể có nhiều lần xếp hàng

Trong tình huống minh họa:

```text
PAT-SIM-041
  └─ ENC-SIM-031  ← liên kết với APT-SIM-081
       ├─ QE-SIM-101: hàng A, token A-024, đã chuyển đi
       ├─ QE-SIM-102: hàng B, token B-011, đã phục vụ xong
       ├─ ORD-SIM-011 → RES-SIM-011, phiên bản 1 rồi phiên bản 2
       └─ Các dòng phí và giao dịch mang định danh riêng
```

Một lần in lại `B-011` không thêm nhánh `QE` mới. Một lần chuyển từ hàng A sang hàng B có thể thêm bản ghi `QE` mới vì đã có lần tham gia một hàng khác. Cả hai thao tác đều không tự sinh lượt `ENC` mới.

Nếu cơ sở phát số tại sảnh trước khi xác minh hồ sơ và mở lượt, số sảnh chỉ gắn với yêu cầu chờ tiếp nhận tạm thời. Sau khi xác minh, hệ thống mới ghi nhận liên kết đến lượt được chọn hoặc được mở hợp lệ. Không buộc mọi số sảnh phải tạo ngay một hồ sơ người bệnh hay một lượt khám để làm đầy dữ liệu.

## 3. Bốn thuộc tính của một mã cần được đặc tả riêng

### 3.1. Phạm vi duy nhất

`024` có thể xuất hiện ở nhiều hàng, nhiều cơ sở hoặc nhiều ngày. Ngay cả `A-024` vẫn có thể lặp vào ngày kế tiếp. Trong ví dụ, khóa chống trùng của token đang dùng là:

```text
cơ_sở + ngày_nghiệp_vụ + hàng_đợi + token_hiển_thị
```

Ngày nghiệp vụ phải được xác định theo múi giờ và giờ chốt của cơ sở, đặc biệt với hoạt động qua nửa đêm. Khu A và khu B có thể đồng thời có số 024, nhưng bảng gọi phải thể hiện khu/hàng đủ rõ để người chờ không đi nhầm.

Phạm vi cụ thể là quyết định thiết kế địa phương. Nếu cơ sở cho phép reset dãy số theo ca, cần thêm ca hoặc phiên phát số vào phạm vi duy nhất, đồng thời giải quyết phiếu ca cũ còn nằm trong khu chờ. Cách đơn giản hơn cho bài này là không tái cấp cùng token trong cùng hàng và ngày nghiệp vụ, kể cả token đã bị thu hồi.

[HL7 FHIR R4 Identifier](https://hl7.org/fhir/R4/datatypes.html#Identifier) phân biệt không gian định danh `system` với giá trị `value`. Đây là căn cứ để không đem một giá trị đơn lẻ sang hệ thống khác rồi coi nó là duy nhất. Cấu trúc khóa hàng đợi ở trên là đề xuất của tình huống, không phải quy định FHIR.

### 3.2. Độ bền của mã lượt

`ENC-SIM-031` phải tiếp tục trỏ đến cùng một lượt dù đổi quầy, cấp lại phiếu, hủy một dịch vụ hay phát hành kết quả điều chỉnh. Trong phạm vi quản lý đã chốt, không tái sử dụng mã của lượt cũ cho một lượt mới.

Có thể tồn tại mã kỹ thuật nội bộ và mã nghiệp vụ dùng khi trao đổi. Nếu dùng FHIR, cần lập ánh xạ rõ giữa mã nghiệp vụ với `Encounter.identifier` và định danh tài nguyên trên từng máy chủ; không giả định chúng luôn là một chuỗi giống nhau.

### 3.3. Hiệu lực của token

Token gọi có vòng đời ngắn hơn lượt. Nó có thể hết hiệu lực khi chuyển hàng, kết thúc công đoạn, bị thay thế hoặc kết thúc ngày nghiệp vụ. Hết hiệu lực không có nghĩa là xóa lịch sử. Truy vấn được kiểm soát vẫn phải giải thích được token cũ từng gắn với bản ghi hàng đợi và lượt nào.

Phân biệt:

- **Bản in phiếu:** một phương tiện mang thông tin; có thể có nhiều bản sao của cùng một token.
- **Token gọi:** nhãn điều phối; có thể bị thay bằng token khác trong cùng lần xếp hàng.
- **Bản ghi hàng đợi:** đối tượng nghiệp vụ có trạng thái, lịch sử chờ và phục vụ riêng.

### 3.4. Quyền sử dụng mã

Số hiển thị dễ đoán không phải mật khẩu. Biết `A-024` không được phép xem hồ sơ, lịch hẹn, số tiền, kết quả hoặc tải giấy tờ của người bệnh. Quét mã QR trên phiếu cũng phải đi qua kiểm tra quyền phù hợp. Phiếu gọi không được trở thành đường tắt vượt qua xác minh danh tính khi thực hiện giao dịch khác.

## 4. Mô hình dữ liệu tối thiểu theo mục đích

Các trường dưới đây mô tả hợp đồng nghiệp vụ, không yêu cầu xây dựng cơ sở dữ liệu theo một công nghệ cụ thể.

| Nhóm | Dữ liệu cần giữ | Lý do cần |
|---|---|---|
| Lượt | `encounter_id`, liên kết hồ sơ đã xác minh, cơ sở, trạng thái lượt, liên kết lịch hẹn nếu có | Giữ ngữ cảnh phục vụ ổn định |
| Bản ghi hàng đợi | `queue_entry_id`, `encounter_id` nếu đã có, hàng, ngày nghiệp vụ, trạng thái, phiên bản cập nhật | Phân biệt các lần chờ và kiểm soát cập nhật đồng thời |
| Token | Mã token nội bộ, giá trị hiển thị, phạm vi duy nhất, thời gian cấp/hết hiệu lực, token bị thay thế | Gọi đúng và giải thích việc cấp lại |
| Điều phối | Thời điểm vào hàng, thời điểm được gọi lần đầu, các lần gọi, bắt đầu/kết thúc phục vụ, quầy đang nhận | Đo chờ và xác định nơi chịu trách nhiệm |
| Chuyển hàng | Bản ghi nguồn/đích, lý do hành chính, người thao tác, thời điểm, quy tắc giữ hoặc đặt lại thứ tự | Bảo toàn chuỗi bàn giao |
| Sự kiện | Mã sự kiện, loại thao tác, định danh đối tượng, trước/sau, kết quả, người/thiết bị, mã yêu cầu chống lặp | Đối soát và truy vết |

Bản ghi trước xác minh có thể chưa có `encounter_id`. Khi liên kết, phải ghi sự kiện rõ ràng; không âm thầm đổi token của người A thành token của người B. Trường hợp liên kết sai cần quy trình sửa sai được phân quyền và giữ dấu vết trước/sau.

Không sao chép toàn bộ hồ sơ người bệnh, nội dung chỉ định hoặc kết quả vào hệ thống bảng gọi chỉ vì có sẵn từ hệ thống nguồn. Dữ liệu vận hành hàng đợi chỉ cần đủ để định tuyến và kiểm soát công đoạn. Các báo cáo thống kê thông thường nên dùng số liệu tổng hợp hoặc mã giả thay cho thông tin định danh trực tiếp.

## 5. Hai vòng đời tách biệt

```mermaid
flowchart TD
    A[Đã xác minh và chọn lượt hợp lệ] --> B[Tạo bản ghi hàng đợi và cấp token]
    B --> C[Đang chờ]
    C --> D[Đã gọi]
    D --> E[Đang phục vụ]
    E --> F[Hoàn tất công đoạn]
    D --> G[Tạm vắng theo quy tắc hành chính]
    G --> C
    C --> H[Chuyển hàng có bàn giao]
    D --> H
    H --> I[Đóng bản ghi nguồn và thu hồi token nguồn]
    I --> J[Mở bản ghi đích với token đích]
    C --> K[Hủy tham gia hàng đợi]
    D --> K
    F --> L[Giữ nguyên định danh lượt để xử lý tiếp]
    J --> L
    K --> L
```

Sơ đồ chỉ minh họa công đoạn hành chính sau xác minh. Nhánh mở lượt, điều kiện xác minh và các quyết định chuyên môn không nằm trong sơ đồ này.

| Trạng thái hàng đợi | Ý nghĩa | Không được suy ra tự động |
|---|---|---|
| Đang chờ | Đã vào hàng và chưa đến công đoạn phục vụ | Đã xác nhận quyền lợi bảo hiểm |
| Đã gọi | Đã phát lời gọi tới token đang có hiệu lực | Đã xác minh người đang đứng ở quầy |
| Tạm vắng | Không có mặt theo quy tắc gọi của cơ sở | Hủy lịch, đóng lượt hoặc bỏ mọi dịch vụ |
| Hoàn tất công đoạn | Xong phần việc của hàng này | Toàn bộ lượt đã hoàn tất hoặc đã thanh toán đủ |
| Đã chuyển | Bản ghi nguồn kết thúc do chuyển hàng | Người bệnh đã được phục vụ ở hàng đích |
| Đã hủy | Dừng tham gia hàng cụ thể | Đã hủy chỉ định và hoàn tiền thành công |

BA phải đặt tên trạng thái đủ rõ trên giao diện. Nút “Hủy số gọi” không nên hiện thành “Hủy lượt” nếu thực chất chỉ dừng một lần xếp hàng. Nếu có nhu cầu hủy toàn bộ lượt, đó là thao tác nghiệp vụ riêng với kiểm tra dịch vụ, kết quả và viện phí liên quan.

## 6. Cấp lại, thay token, đổi quầy và chuyển hàng

### 6.1. Ma trận quyết định

| Tình huống | Bản ghi hàng đợi | Token | Mã lượt | Dấu vết bắt buộc |
|---|---|---|---|---|
| Mất phiếu, chỉ cần in lại | Giữ nguyên | Giữ token còn hiệu lực | Giữ nguyên | Ai in lại, khi nào, lý do; tăng số lần in |
| Token bị lộ, cần thay nhãn gọi | Giữ nguyên nếu vẫn cùng lần chờ | Thu hồi token cũ, cấp token mới | Giữ nguyên | Liên kết token cũ/mới và thời điểm hiệu lực |
| Đổi quầy trong cùng hàng | Giữ nguyên | Giữ nguyên trong ví dụ | Giữ nguyên | Quầy cũ/mới, người điều phối, thời điểm |
| Chuyển sang hàng khác | Đóng nguồn với trạng thái đã chuyển; mở đích | Thu hồi nguồn; cấp token đích | Giữ nguyên nếu vẫn cùng lượt | Liên kết nguồn/đích, lý do và quy tắc thứ tự |
| Người bệnh đến một lượt mới hợp lệ | Tạo bản ghi mới | Cấp theo hàng/ngày mới | Tạo mã lượt mới theo quy tắc | Căn cứ mở lượt; không ghi đè lượt cũ |

Nếu cơ sở chọn quy tắc khác, tài liệu phải mô tả thay đổi ở cả dữ liệu, giao diện và đối soát. Không để mỗi quầy tự hiểu một kiểu “cấp lại”.

### 6.2. In lại không phải phát số mới

Nhân viên xác minh kín đáo người đề nghị và lượt đang xử lý, kiểm tra token còn hiệu lực rồi in lại bản sao. Bản sao nên có nhãn “in lại” và thời điểm in, nhưng không thêm thông tin nhạy cảm. Máy in lỗi và thử in lần nữa cũng không được làm tăng số lượt hoặc tự xếp cuối hàng.

Đối với token cũ đã thu hồi, chức năng in lại không được làm token đó sống lại. Hệ thống cần hướng dẫn đến token hiện hành sau khi kiểm tra quyền, thay vì lặng lẽ in một phiếu đã vô hiệu.

### 6.3. Thay token trong cùng hàng

Giả sử `B-011` bị lộ và được thay bằng `B-019`. Hệ thống giữ `QE-SIM-102`, giữ thời điểm vào hàng và lịch sử đã chờ. `B-011` bị đánh dấu bị thay thế, không còn được gọi; token mới có liên kết về token cũ trong màn hình nội bộ được phân quyền.

Đây là nhánh giả định riêng về thay token, không diễn ra trong chuỗi sự kiện ở mục 8. Vì vậy không cộng `B-019` vào số token của tình huống mẫu đó.

Thao tác thay nhãn không được tự đẩy người bệnh ra cuối hàng. Mọi điều chỉnh thứ tự là quyết định riêng, có quy tắc và người chịu trách nhiệm. Dãy số hiển thị không nhất thiết phản ánh chính xác vị trí hiện tại sau chuyển hàng hoặc cấp lại.

### 6.4. Đổi quầy và chuyển hàng

Đổi từ quầy B1 sang B2 trong cùng hàng B thường chỉ thay nơi phục vụ. Bảng gọi có thể phát lại “B-011 đến quầy B2”; lượt và lần xếp hàng vẫn giữ nguyên.

Chuyển từ hàng A sang hàng B trong mô hình bài này là một nghiệp vụ bàn giao gồm cả đóng nguồn và mở đích. Phải tránh tình trạng nguồn đã đóng nhưng đích chưa tồn tại, hoặc cả hai nơi đồng thời nhận phục vụ. Nếu xử lý liên hệ thống chưa hoàn tất, dùng trạng thái chuyển đang chờ xác nhận và đưa vào danh sách xử lý tồn, không báo “đã chuyển xong”.

Quy tắc giữ thời gian chờ cũ hay tính thứ tự mới phải được cơ sở phê duyệt và giải thích cho người chờ. Chỉ xét các quy tắc hành chính trong phạm vi bài; không suy diễn ưu tiên từ thông tin bệnh hoặc tự thiết kế quy trình phân loại lâm sàng.

### 6.5. Hai thao tác xảy ra gần như cùng lúc

Một nhân viên bấm “chuyển hàng” trong khi quầy khác bấm “bắt đầu phục vụ”. Cả hai không thể cùng thành công dựa trên cùng một trạng thái cũ. Yêu cầu nghiệp vụ cần nêu:

1. Mỗi thao tác phải kiểm tra phiên bản/trạng thái mới nhất của bản ghi.
2. Chỉ một thao tác chiếm quyền xử lý thành công; thao tác sau nhận thông báo đã thay đổi và tải lại.
3. Yêu cầu gửi lại do mất mạng có cùng mã chống lặp phải nhận cùng kết quả, không sinh thêm hàng đợi hoặc token.
4. Nếu phục vụ đã bắt đầu, việc chuyển phải qua bàn giao và điều kiện được phép, không dùng nút chuyển như lúc đang chờ.

Đây là yêu cầu về tính nhất quán nghiệp vụ; BA cần đưa vào tiêu chí nghiệm thu chứ không chỉ mô tả màn hình thuận lợi.

## 7. Gọi số bảo vệ riêng tư nhưng vẫn tìm đúng người

### 7.1. Phân tách dữ liệu theo bề mặt sử dụng

| Bề mặt | Được hiển thị trong tình huống | Không hiển thị |
|---|---|---|
| Bảng gọi công cộng | Token, khu/quầy, hướng dẫn di chuyển chung | Họ tên đầy đủ, ngày sinh, số điện thoại, mã hồ sơ/lượt, dịch vụ nhạy cảm, kết quả, công nợ |
| Phiếu hàng đợi | Token, khu, ngày nghiệp vụ, hướng dẫn; dữ liệu bổ sung chỉ khi có mục đích đã duyệt | Bản sao toàn bộ thông tin hồ sơ hoặc số định danh cá nhân |
| Màn hình nhân viên tiếp nhận | Liên kết lượt và dữ liệu xác minh tối thiểu trong phạm vi công việc | Hồ sơ không liên quan, nội dung kết quả không cần thiết |
| Màn hình thu ngân | Mã lượt, dòng phí, giao dịch và phần các bên chịu theo quyền | Quyền thay đổi danh tính hay sửa kết quả chỉ vì được thu tiền |
| Màn hình giám sát hàng | Bản ghi chờ, trạng thái, thời gian, lịch sử điều phối cần thiết | Quyền mở không giới hạn mọi hồ sơ và lịch sử chi tiết |
| Người rà soát nhật ký | Sự kiện thuộc phạm vi kiểm tra được giao | Quyền sửa/xóa lịch sử để che sai lệch |

Câu gọi ví dụ: “Số B-011, mời đến quầy B2.” Không gọi kèm tên bệnh, lý do sử dụng dịch vụ hoặc số tiền còn thiếu. Tên hàng/khu hiển thị cũng cần đánh giá rủi ro vì tên quá cụ thể có thể tiết lộ loại dịch vụ nhạy cảm. Token là biện pháp giảm lộ thông tin, không làm việc đến cơ sở trở thành hoàn toàn ẩn danh.

### 7.2. Xác minh tại điểm xử lý

Sau khi người cầm phiếu đến quầy, nhân viên thực hiện bước xác minh theo chính sách của cơ sở qua kênh kín đáo và được phân quyền. Không đọc to dữ liệu để người cầm phiếu chỉ việc gật đầu. Không yêu cầu người bệnh nói thông tin riêng trên loa hoặc trước cả khu chờ.

Khi cần hỗ trợ người khó nghe, khó nhìn hoặc không nhận biết token, cung cấp hỗ trợ trực tiếp phù hợp, không dùng cách đọc công khai toàn bộ thông tin cá nhân để bù cho hạn chế của bảng gọi.

[HL7 FHIR R4 Security](https://hl7.org/fhir/R4/security.html) nêu rằng FHIR không tự thay thế hệ thống xác thực và phân quyền. Cơ chế hiển thị tối thiểu, giới hạn tra cứu, thu hồi token và xác minh tại quầy trong bài là các kiểm soát thiết kế của tình huống; việc dùng FHIR không tự làm chúng có hiệu lực.

## 8. Sản phẩm mẫu: đổi hàng, cấp lại phiếu và đối soát tiền

### 8.1. Dữ kiện đã chốt

Cơ sở giả lập `FAC-SIM-01` quản lý ngày nghiệp vụ `2030-04-08`, múi giờ `+07:00`. Hàng A xử lý tiếp nhận ban đầu, hàng B hoàn tất thủ tục. Một người bệnh giả lập có:

- Hồ sơ: `PAT-SIM-041`.
- Lịch hẹn hợp lệ: `APT-SIM-081`.
- Lượt đã được xác minh và mở đúng: `ENC-SIM-031`.
- Quy tắc: tối đa một bản ghi hoạt động cho cùng lượt trong cùng công đoạn tiếp nhận; chuyển A sang B phải đóng nguồn rồi xác nhận đích; không tái cấp token trong cùng hàng/ngày.
- Việc chuyển hàng chỉ do tổ chức lại quầy hành chính, không do đánh giá tình trạng sức khỏe.

### 8.2. Chuỗi sự kiện mong đợi

| Thời điểm cùng ngày, +07:00 | Sự kiện | Kết quả nghiệp vụ |
|---|---|---|
| 08:05 | Tạo `QE-SIM-101` tại A | Token `A-024`, gắn `ENC-SIM-031`, đang chờ |
| 08:07 | Người bệnh làm mất phiếu, xác minh và in lại | Vẫn `QE-SIM-101` và `A-024`; có sự kiện in lại |
| 08:10 | Điều phối chuyển sang B | `QE-SIM-101` đã chuyển; `A-024` thu hồi; `QE-SIM-102` nhận `B-011` |
| 08:11 | Mạng chậm khiến thiết bị gửi lại yêu cầu chuyển cũ | Trả lại kết quả cũ; không tạo `QE-SIM-103` |
| 08:12 | Điều phối quầy B1 sang B2 trong cùng hàng | Vẫn `QE-SIM-102` và `B-011`; đổi quầy nhận |
| 08:15 | Gọi số ở bảng công cộng | Chỉ hiện `B-011`, quầy B2 và hướng dẫn chung |
| 08:16 | Người cầm phiếu đến và được xác minh tại quầy | Bắt đầu phục vụ `QE-SIM-102`; không tạo lượt mới |
| 08:20 | Hoàn tất thủ tục | `QE-SIM-102` hoàn tất; mã lượt vẫn `ENC-SIM-031` |

Các thao tác A sang B phải được kiểm soát như một nghiệp vụ nhất quán; mô tả “đóng rồi mở” không cho phép bỏ mặc lỗi ở giữa. Token `A-024` quét sau 08:10 không được nhận phục vụ tại A. Sau kiểm tra quyền và xác minh cần thiết, nhân viên được hướng dẫn tới trạng thái hiện hành; màn hình công cộng không hiển thị lịch sử liên kết của người bệnh.

### 8.3. Viện phí không thay theo token

Trong nhánh tài chính độc lập của cùng lượt, giả sử có hai yêu cầu dịch vụ hành chính ký hiệu S1 và S2. Không xét nội dung chuyên môn. Đơn vị tiền là đồng giả lập:

| Dòng | Giá gốc | Người bệnh chịu | Bên bảo hiểm chịu theo dữ kiện giả lập | Thu trực tiếp người bệnh |
|---|---:|---:|---:|---:|
| S1 / `ORD-SIM-011` | 200.000 | 80.000 | 120.000 | 80.000 |
| S2 / `ORD-SIM-012` | 100.000 | 100.000 | 0 | 100.000 |
| Tổng ban đầu | 300.000 | 180.000 | 120.000 | 180.000 |

Sau khi được bộ phận có thẩm quyền xác nhận đủ điều kiện hủy S2 và hoàn tiền, ghi giảm dòng S2 là 100.000 đồng, đồng thời lập giao dịch hoàn 100.000 đồng tham chiếu giao dịch thu gốc. Kết quả sau khi hoàn thành công:

```text
Phí ròng                 = 300.000 - 100.000 = 200.000
Người bệnh chịu ròng     = 180.000 - 100.000 =  80.000
Bảo hiểm chịu giả lập    = 120.000
Tiền đã thu              = 180.000
Tiền hoàn thành công     = 100.000
Tiền thuần từ người bệnh =  80.000
Tiền nhận từ bảo hiểm    =       0
Còn phải thu bảo hiểm    = 120.000
```

Phần bảo hiểm ở đây là dữ kiện bài tập đã giả định xác nhận, không phải quy tắc chi trả thực tế. Tổng các bên chịu ròng bằng phí ròng. Tiền thuần người bệnh cộng khoản phải thu bảo hiểm bằng 200.000 đồng. Nếu lệnh hoàn mới ở trạng thái chờ, chưa được ghi “đã hoàn thành công” vào số tiền thực hoàn.

Không dòng phí hoặc giao dịch nào được chuyển khóa liên kết từ `A-024` sang `B-011`. Chúng tham chiếu lượt và đối tượng dịch vụ/giao dịch thích hợp bằng định danh bền vững. Đổi token không sinh lại phí, không đổi phần bảo hiểm, không tạo thu lần hai. Hủy hàng đợi của S2, nếu có, chỉ là một bước liên quan; riêng thao tác đó chưa hủy dịch vụ hay hoàn tiền.

### 8.4. Kết quả nghiệm thu của tình huống

- Có đúng một lượt `ENC-SIM-031`, hai bản ghi tham gia hàng đợi và hai token đã từng được cấp.
- Sau bàn giao 08:10, chỉ bản ghi B còn hoạt động cho công đoạn tiếp nhận đang xét; A không nhận phục vụ lại.
- Có hai bản in của phiếu A do một lần cấp ban đầu và một lần in lại. Hai bản in không được tính thành hai người hoặc hai lượt.
- Thử gửi lại yêu cầu chuyển không tăng số bản ghi đích, token, lượt hoặc phí.
- Đổi quầy B1 sang B2 giữ lịch sử chờ; báo cáo không tính một lần hoàn tất ở mỗi quầy.
- Khoản thu/hoàn liên kết đúng lượt và dịch vụ, không dựa trên giá trị token hiển thị.
- Bảng gọi và loa không phát thông tin nhận dạng trực tiếp hoặc dữ liệu tài chính.

### 8.5. Bộ tiêu chí nghiệm thu đầu-cuối

Đây là sản phẩm đặc tả để BA, tiếp nhận, điều phối và thu ngân cùng kiểm chứng. Mỗi hàng nêu điều kiện ban đầu, thao tác và bằng chứng đầu ra; các thời điểm thuộc ngày nghiệp vụ đã chốt ở mục 8.1.

| Mã | Given: điều kiện | When: thao tác | Then: kết quả phải quan sát được |
|---|---|---|---|
| AC-01 | `ENC-SIM-031` đã xác minh, chưa có bản ghi hoạt động trong công đoạn | Cấp số lúc 08:05, sau đó in lại lúc 08:07 | Chỉ có `QE-SIM-101`, token `A-024`; có hai bản in thành công và dấu vết in lại; thời điểm vào hàng vẫn 08:05 |
| AC-02 | `QE-SIM-101` đang chờ; người thao tác được phép chuyển | Chuyển A sang B thành công lúc 08:10 | Nguồn đã chuyển, `A-024` mất hiệu lực; đích `QE-SIM-102` nhận `B-011`, vẫn liên kết `ENC-SIM-031`; có quan hệ nguồn/đích và người bàn giao |
| AC-03 | AC-02 đã thành công và kết quả gắn mã yêu cầu được lưu | Gửi lại cùng mã yêu cầu và cùng nội dung lúc 08:11 | Trả kết quả đã lưu, không có `QE-SIM-103`, token mới, lượt mới hay dòng phí mới |
| AC-04 | Đích đang chờ, vào hàng lúc 08:10 | Đổi B1 sang B2 lúc 08:12; gọi lúc 08:15 và bắt đầu phục vụ lúc 08:16 | Giữ `QE-SIM-102` và `B-011`; bảng gọi chỉ có token, quầy và hướng dẫn chung; bắt đầu phục vụ sau xác minh kín đáo; chờ tại B đến phục vụ là 6 phút |
| AC-05 | `A-024` đã bị thu hồi sau chuyển | Người cầm phiếu cũ yêu cầu nhận phục vụ tại A | Không phục vụ lại bằng token cũ; nhân viên được phân quyền kiểm tra và hướng dẫn đến trạng thái hiện hành; không công khai hồ sơ hoặc lịch sử chuyển |
| AC-06 | Đang chuyển nhưng đích chưa xác nhận được do lỗi kết nối | Hệ thống nhận kết quả chưa rõ hoặc hết thời gian chờ | Hiện chuyển chờ xác nhận, đưa vào danh sách xử lý tồn; không cho nguồn và đích cùng nhận phục vụ; không phát thêm token bằng một yêu cầu chuyển mới để che lỗi |
| AC-07 | S2 đã được duyệt hủy; giao dịch thu gốc còn nguyên | Điều chỉnh phí S2 và hoàn 100.000 đồng thành công | Phí ròng 200.000, người bệnh chịu/tiền thuần 80.000, bảo hiểm chịu/còn phải thu 120.000; giao dịch hoàn tham chiếu giao dịch thu gốc và dịch vụ, không tham chiếu token làm khóa |
| AC-08 | Công đoạn B kết thúc lúc 08:20 | Lập báo cáo theo từng đơn vị đếm | Một lượt, hai bản ghi hàng đợi, hai token đã cấp và hai bản in phiếu A; không lấy hai quầy hoặc số lần gọi làm số lượt; lịch sử hàng không tự đóng toàn bộ lượt |

AC-06 là nhánh ngoại lệ, không phải sự kiện bổ sung vào chuỗi chuyển thành công ở mục 8.2. Khi tiếp tục xử lý phải tra lại kết quả yêu cầu cũ và trạng thái hai đầu trước khi xác nhận hoặc phục hồi theo quyền; nếu nguồn đã bị khóa/thu hồi token thì không tự kích hoạt lại phiếu nguồn.

### 8.6. Vì sao chọn các điểm thiết kế này?

1. **Mã lượt là điểm neo, không phải số gọi:** Giữ `ENC-SIM-031` giúp truy ngược chỉ định, phiên bản kết quả và khoản thu/hoàn dù người bệnh đã cầm hai token khác nhau. Các đối tượng vẫn có mã riêng; liên kết đến cùng lượt không làm chúng thành một đối tượng.
2. **Tách in lại, thay token và chuyển hàng:** In lại tạo bản sao, thay token thay nhãn, chuyển hàng tạo lần chờ đích. Tách ba thao tác cho phép đo đúng số bản in, số token và số lần xếp hàng thay vì quy mọi thứ thành lượt mới.
3. **Bàn giao có xác nhận và chống lặp:** Quan hệ nguồn/đích, mã yêu cầu và kiểm tra phiên bản giúp tránh hai nơi cùng nhận hoặc tạo đích lặp khi mạng chậm. Trạng thái chờ xác nhận làm lộ khoản bàn giao tồn để có người chịu trách nhiệm xử lý.
4. **Sổ tiền và bề mặt công cộng có ranh giới riêng:** Đổi số không phải sự kiện thu phí; hủy số không chứng minh đã hoàn tiền. Phân quyền theo nhiệm vụ và không công khai mã lượt/tiền/kết quả giúp người cầm phiếu đến đúng nơi mà không nhận quyền truy cập ngoài phạm vi.

## 9. Ngoại lệ phải truy ngược bằng định danh bền vững

### 9.1. Hai lịch hẹn có dấu hiệu trùng

Nếu `PAT-SIM-041` có thêm lịch `APT-SIM-082` trùng khoảng phục vụ với `APT-SIM-081`, hệ thống cảnh báo để người được phân quyền xác minh mục đích và trạng thái. Không tự gộp hai lịch, không tự hủy lịch và không tự mở hai lượt chỉ vì máy kiosk đã in hai phiếu.

Quy tắc chống đặt trùng thuộc quản lý lịch; chống phát trùng token thuộc hàng đợi; chống mở trùng lượt thuộc tiếp nhận. Ba kiểm soát liên quan nhưng không thay thế nhau. Người bệnh có hai lượt hợp lệ trong cùng ngày phải được xử lý theo ranh giới lượt đã chốt, không bị chặn chỉ vì trùng ngày.

### 9.2. Hai hồ sơ có thể thuộc cùng một người

Phát hiện `PAT-SIM-041` và `PAT-SIM-099` nghi trùng không cho phép nhân viên điều phối hàng đợi tự gộp hồ sơ. Cần quy trình xác minh và phê duyệt của bộ phận có thẩm quyền. Sau khi gộp được chấp thuận, giữ bản đồ định danh cũ đến hồ sơ đích, lịch sử quyết định và các mã lượt đã phát sinh. Không viết lại lịch sử token như thể mọi lượt trước đó chưa từng thuộc hồ sơ nguồn.

Trong thời gian chờ xác minh, cơ sở cần quy tắc kiểm soát liên kết và bàn giao; không tự nhận hai người là một chỉ từ tên giống nhau hoặc số thứ tự sát nhau.

### 9.3. Kết quả được điều chỉnh sau khi hàng đợi đã kết thúc

`RES-SIM-011` của `ORD-SIM-011` có phiên bản 1 đã phát hành; sau đó bộ phận có thẩm quyền phát hành phiên bản 2 theo quy trình điều chỉnh. Giữ liên kết cùng dịch vụ/lượt, phiên bản trước, tác giả, thời điểm, lý do và dấu vết phát hành lại. Không sửa nội dung chuyên môn trong hệ thống hàng đợi, không xóa phiên bản 1 và không mở lượt mới chỉ để “có số” trả kết quả lại.

Nếu cần một lần chờ nhận bản phát hành mới, tạo bản ghi hàng đợi cho công đoạn trả kết quả theo chính sách, vẫn giữ liên kết đến đúng lượt và phiên bản kết quả. Token mới không đại diện cho kết quả mới.

### 9.4. Chốt ngày hoặc mất kết nối

Khi qua ngày nghiệp vụ, phiếu hôm trước cần quy tắc hết hạn, tiếp tục chờ hoặc chuyển tồn được phê duyệt. Không reset dãy số rồi cho phiếu cũ và mới cùng được nhận bằng một giá trị mơ hồ. Tra cứu phải xét phạm vi phát số.

Nếu vận hành tạm thời khi mất kết nối, dùng phạm vi số dự phòng riêng đã thống nhất, ghi thời điểm thực tế và người lập. Khi phục hồi, đối chiếu từng bản ghi trước khi gắn lượt; không nhập lại bằng thao tác tạo lượt mới hàng loạt. Đồng bộ lại phải giữ được sự khác nhau giữa thời điểm xảy ra và thời điểm hệ thống tiếp nhận sự kiện.

## 10. Đối soát: đếm đúng đơn vị và tách các loại thời gian

### 10.1. Bốn số đo không được đánh đồng

| Chỉ số | Đơn vị đếm | Áp dụng cho tình huống ở mục 8 |
|---|---|---:|
| Lượt được mở hợp lệ | Mã lượt phân biệt | 1 |
| Lần tham gia hàng đợi | Mã bản ghi hàng đợi phân biệt | 2 |
| Token được cấp | Lần cấp token mới, không tính in lại | 2 |
| Bản in phiếu A | Sự kiện in thành công | 2 |

Số lần gọi có thể lớn hơn số token vì có gọi nhắc. Số token có thể lớn hơn số bản ghi hàng đợi nếu có thay token trong cùng hàng. Đếm người bệnh cần mã hồ sơ đã xử lý quan hệ định danh phù hợp, không đếm token hoặc mặc định một lượt là một người khác nhau.

### 10.2. Thời gian chờ

Trong tình huống mẫu, `QE-SIM-101` chờ từ 08:05 đến 08:10, bằng 5 phút trước khi chuyển. `QE-SIM-102` bắt đầu lúc 08:10, được gọi lần đầu lúc 08:15 và bắt đầu phục vụ lúc 08:16:

- Chờ đến lần gọi đầu tại B: 5 phút.
- Chờ đến bắt đầu phục vụ tại B: 6 phút.
- Khoảng từ vào A đến bắt đầu phục vụ tại B: 11 phút, nếu không có khoảng dừng cần loại trừ theo quy tắc đã chốt.

Không cộng 5 phút ở A với 11 phút toàn hành trình rồi báo 16 phút. In lại phiếu lúc 08:07 và đổi quầy lúc 08:12 không đặt lại đồng hồ chờ. Trường hợp tạm vắng phải thống nhất thời gian nào được giữ trong tổng thời gian trải nghiệm và thời gian nào loại khỏi chỉ số vận hành; báo cáo cần ghi rõ cách tính.

### 10.3. Quy trình rà soát cuối ca

Người giám sát đối chiếu theo chuỗi `lượt → bản ghi hàng đợi → token → sự kiện`, sau đó kiểm tra các liên kết dịch vụ và viện phí trong phạm vi được cấp quyền:

1. Tìm bản ghi hàng đợi không liên kết được với lượt hoặc yêu cầu tiếp nhận tạm hợp lệ.
2. Tìm hai bản ghi còn hoạt động trái quy tắc cho cùng lượt/công đoạn.
3. Tìm chuyển hàng đã đóng nguồn nhưng chưa xác nhận đích; tách khỏi chuyển đã thành công.
4. Tìm token bị thu hồi nhưng vẫn có sự kiện nhận phục vụ thành công sau thời điểm thu hồi.
5. Tìm sự kiện in lại bị tính nhầm thành phát token hoặc tạo lượt.
6. Tìm dòng phí, giao dịch hoặc kết quả chỉ chứa số hiển thị mà thiếu liên kết bền vững cần thiết.
7. Lập danh sách sai lệch, giao người xử lý, giữ bằng chứng và kiểm tra lại sau sửa.

Nhật ký nên giữ chủ thể thao tác, thời điểm, đối tượng, hành động và kết quả; việc sửa nghiệp vụ phải tạo dấu vết mới thay vì xóa dấu vết cũ. [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html) là tài nguyên tham khảo cho ghi nhận sự kiện phục vụ kiểm tra an ninh và truy cập. Nó không tự thay thế sổ giao dịch viện phí hoặc toàn bộ sổ sự kiện điều phối. Nhật ký cũng chứa dữ liệu có thể nhạy cảm và phải được giới hạn truy cập, bảo vệ tính toàn vẹn, lưu giữ theo chính sách được duyệt.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách đặc tả lại |
|---|---|---|
| Dùng `A-024` làm khóa chính của lượt và hóa đơn | Trùng ngày khác, thất lạc khi chuyển hàng | Dùng định danh lượt và giao dịch bền vững; token có phạm vi riêng |
| Nút “cấp lại” luôn tạo bản ghi mới | Tăng lượt ảo, đổi thứ tự và thu trùng | Tách in lại, thay token, chuyển hàng và mở lượt |
| Xóa token cũ sau thay thế | Không giải thích được phiếu cũ hoặc khiếu nại | Giữ lịch sử hiệu lực và quan hệ thay thế |
| Đổi quầy đồng nghĩa kết thúc lượt | Mất liên kết dịch vụ đang tiếp diễn | Tách trạng thái quầy, hàng, công đoạn và lượt |
| Token đủ để mở hồ sơ hoặc lấy kết quả | Người cầm nhầm phiếu có thể truy cập dữ liệu | Xác thực, phân quyền và xác minh phù hợp tại điểm xử lý |
| Hủy số gọi tự ghi đã hoàn tiền | Sai số quỹ và trách nhiệm các bên | Hủy hàng, hủy dịch vụ, điều chỉnh phí và hoàn tiền có trạng thái riêng |
| Reset thời gian chờ khi in lại hoặc thay token | Báo cáo có vẻ tốt hơn thực tế | Gắn thời gian vào bản ghi hàng đợi và lịch sử hành trình |
| Hiện tên dịch vụ nhạy cảm trên bảng gọi | Token vẫn làm lộ thông tin qua ngữ cảnh | Dùng khu/quầy trung tính và dữ liệu tối thiểu đã được duyệt |
| Hai quầy cùng nhận một bản ghi | Phục vụ, lập phí hoặc bàn giao lặp | Kiểm tra trạng thái/phiên bản và xử lý yêu cầu chống lặp |

## Bài thực hành

Các bài dưới đây là các ca độc lập, không cộng dồn số lượt, token hoặc tiền giữa các bài hay với mục 8. Các bài chỉ yêu cầu đặc tả nghiệp vụ và kiểm chứng liên kết, không yêu cầu thiết kế điều trị hoặc quyết định quyền lợi bảo hiểm thực tế.

### Bài 1: Đặc tả thao tác “cấp lại”

Một lượt giả lập `ENC-SIM-080` đang chờ trong `QE-SIM-210`, token `C-017`, ngày nghiệp vụ `2030-04-09`, tại `FAC-SIM-01`. Tất cả thao tác vẫn cùng công đoạn:

Thời điểm vào hàng ban đầu là 09:00 tại quầy C1; token `C-018` chưa từng được cấp trong hàng C/ngày này và được chọn nếu cần thay token.

1. Người bệnh cần một bản in thay phiếu bị ướt.
2. Sau đó nhân viên được phân quyền quyết định thay token vì phiếu bị người khác nhặt được.
3. Quầy C1 tạm đóng, người bệnh được chuyển sang C2 trong cùng hàng C.
4. Mạng chậm làm yêu cầu ở bước 2 được gửi lại với cùng mã yêu cầu.

Hãy lập bảng trước/sau gồm mã lượt, mã bản ghi hàng đợi, token, hiệu lực token cũ, thời điểm bắt đầu chờ, quầy nhận và sự kiện cần ghi. Đề xuất token mới không trùng trong phạm vi; không tự bịa thêm lượt hoặc dịch vụ.

### Bài 2: Tìm sai lệch đối soát

Báo cáo của một ca ghi “10 lượt tiếp nhận” từ 10 sự kiện in: 6 lần in cấp token ban đầu và 4 lần in lại. Trong 6 token ban đầu, có 2 token thuộc hai lần chuyển hàng của các lượt đã có; cả 6 bản ghi đều đã được liên kết và xác nhận, không có lượt tạm chưa xác minh. Các lần chuyển thuộc công đoạn nối tiếp của cùng lượt, không mở lượt mới. Có 4 lượt phân biệt trong dữ liệu, không có người nào có hơn một lượt.

Hãy xác định số lượt, số lần tham gia hàng đợi và số bản in nếu mỗi token ban đầu của bộ dữ liệu này tương ứng một bản ghi hàng đợi riêng và không có thay token trong cùng hàng. Giải thích vì sao phải kiểm tra điều kiện dữ liệu thay vì luôn lấy “số lần in trừ số lần in lại” làm số lượt.

### Bài 3: Ranh giới dữ liệu công cộng

Bảng gọi đang hiện `C-017`, tên đầy đủ, mã lượt, phần người bệnh chưa thanh toán và tên dịch vụ. Hãy chọn dữ liệu cần bỏ, dữ liệu có thể giữ, cách hướng dẫn người đến đúng quầy và bước xác minh cần diễn ra ở màn hình nội bộ. Giải thích tại sao biết token không được dùng làm bằng chứng sở hữu hồ sơ.

### Bài 4: Đối soát tiền khi lệnh hoàn còn chờ

Lượt giả lập `ENC-SIM-088` có hai dòng, đơn vị đồng giả lập. Dịch vụ `ORD-SIM-021` giá 400.000, người bệnh chịu 160.000, bảo hiểm chịu theo dữ kiện đã xác nhận 240.000. Dịch vụ `ORD-SIM-022` giá 100.000, người bệnh chịu toàn bộ. Đã thu người bệnh 260.000 qua giao dịch `PAY-SIM-088`; chưa nhận tiền bảo hiểm. Người có thẩm quyền đã duyệt hủy `ORD-SIM-022` và đã ghi giảm phí 100.000, nhưng lệnh hoàn `REF-SIM-088` 100.000 vẫn đang chờ. Việc đổi token của lượt đã thành công trước đó.

Lập bảng hai cột “hoàn đang chờ” và “hoàn thành công”, gồm phí ròng, phần mỗi bên chịu, tiền thực hoàn, tiền thuần người bệnh, khoản còn phải thu bảo hiểm và khoản chờ trả lại người bệnh. Nêu tham chiếu cần giữ ở lệnh hoàn và giải thích đổi token có làm phát sinh khoản thu mới không.

### Bài 5: Nghiệm thu hai thao tác cùng đọc trạng thái cũ

Tại `FAC-SIM-01`, ngày nghiệp vụ `2030-04-10`, lượt `ENC-SIM-090` có `QE-SIM-310` đang chờ ở hàng D từ 10:00, token `D-005`, phiên bản 7. Điều phối gửi chuyển D sang E bằng mã yêu cầu `XFER-R01`; một quầy gửi bắt đầu phục vụ nguồn bằng `SERV-R01`, cũng dựa trên phiên bản 7. Giả định chuyển đã được xác nhận thành công trước: nguồn kết thúc do chuyển, đích là `QE-SIM-311`, token `E-003` chưa từng cấp trong phạm vi. Sau đó có bản gửi lại `XFER-R01` cùng nội dung.

Viết bốn tiêu chí Given–When–Then cho: thao tác phục vụ thua cuộc, gửi lại yêu cầu chuyển, quét token nguồn sau thu hồi và tình huống thay thế nếu đích chưa xác nhận vì mất mạng. Mỗi tiêu chí phải nêu bản ghi được phép hoạt động, mã được giữ/tạo mới và bằng chứng kiểm tra. Không mở lượt hoặc lập phí mới để giải quyết xung đột.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

### Bài 1

Tất cả các bước giữ `ENC-SIM-080`, `QE-SIM-210` và mốc bắt đầu chờ 09:00. Mã lượt gắn với đợt phục vụ; không thao tác nào ở đây là mở đợt phục vụ khác.

| Sau thao tác | Token hiện hành | Hiệu lực `C-017` | Quầy | Dấu vết cần có |
|---|---|---|---|---|
| In thay phiếu ướt | `C-017` | Còn hiệu lực | C1 | Sự kiện in lại thành công, người thao tác, lý do và thời điểm; không cấp token mới |
| Thay token bị lộ | `C-018` | Thu hồi, liên kết tới `C-018` | C1 | Quyết định được phân quyền, mã yêu cầu, thời điểm thu hồi/cấp và quan hệ token cũ/mới |
| Chuyển quầy trong C | `C-018` | Vẫn thu hồi | C2 | Quầy C1 → C2, người điều phối, thời điểm; không thêm bản ghi hàng đợi |
| Gửi lại yêu cầu thay token cũ | `C-018` | Vẫn thu hồi | Vẫn C2 | Nhận kết quả thay token đã lưu, không cấp thêm token hoặc ghi đè quầy bằng trạng thái C1 cũ |

Kết quả: một lượt, một bản ghi hàng đợi, hai token từng được cấp. Đề không cho số bản in thành công khi thay token nên không suy ra tổng bản in cuối cùng. Kết quả chống lặp của thao tác thay token không phải lệnh khôi phục toàn bộ trạng thái tại thời điểm thao tác lần đầu.

### Bài 2

Có **4 lượt, 6 bản ghi hàng đợi, 6 token được cấp và 10 bản in**. Bốn bản in lại chỉ tăng số bản sao; hai lần chuyển tạo hai bản ghi đích trong sáu bản ghi, không tăng số lượt. Do đề xác nhận không ai có hơn một lượt và dữ liệu đã liên kết đúng, có 4 người bệnh trong tập này, nhưng điều đó không thành công thức chung cho mọi ca.

Phép tính `10 - 4 = 6` cho số lần cấp token mới trong bộ dữ liệu, không cho số lượt. Khi có thay token trong cùng hàng, token có thể nhiều hơn bản ghi hàng đợi; khi còn yêu cầu chờ chưa xác minh, có token nhưng chưa có lượt. Vì vậy phải đếm mã lượt phân biệt sau kiểm tra liên kết.

### Bài 3

Giữ `C-017` nếu còn hiệu lực, thêm quầy/khu trung tính và hướng dẫn chung đã được duyệt. Bỏ tên đầy đủ, mã lượt, phần chưa thanh toán và tên dịch vụ khỏi bảng công cộng; ngay cả tên khu cũng cần rà soát nếu tiết lộ dịch vụ nhạy cảm. Lời gọi có thể là “Số C-017, mời đến quầy C2”.

Tại quầy, nhân viên đăng nhập với quyền theo nhiệm vụ, tra liên kết qua bản ghi hàng đợi và xác minh kín đáo theo chính sách trước khi giao dịch. Thu ngân chỉ xem phí trong phạm vi công việc, không vì biết token mà được sửa hồ sơ hoặc mở nội dung kết quả. Token có thể bị nhìn thấy, nhặt hoặc đoán nên không chứng minh danh tính hay quyền sở hữu.

### Bài 4

| Đại lượng, đồng giả lập | Hoàn đang chờ | Hoàn thành công |
|---|---:|---:|
| Phí ròng | 400.000 | 400.000 |
| Người bệnh chịu ròng | 160.000 | 160.000 |
| Bảo hiểm chịu giả lập | 240.000 | 240.000 |
| Tiền thực hoàn | 0 | 100.000 |
| Tiền thuần người bệnh | 260.000 | 160.000 |
| Còn phải thu bảo hiểm | 240.000 | 240.000 |
| Khoản chờ trả lại người bệnh | 100.000 | 0 |

Khi hoàn đang chờ, `260.000 + 240.000 - 100.000 = 400.000`: số thu vượt phần người bệnh chịu là khoản chờ trả, không phải doanh thu thêm hay nợ bảo hiểm giảm. Khi hoàn thành công, `160.000 + 240.000 = 400.000`. Trạng thái hủy dịch vụ, ghi giảm phí và hoàn tiền được theo dõi riêng.

`REF-SIM-088` cần liên kết `PAY-SIM-088`, `ORD-SIM-022`, `ENC-SIM-088`, số tiền, người duyệt, thời điểm và kết quả. Giữ giao dịch thu gốc, ghi thêm giao dịch hoàn thay vì sửa mất lịch sử. Đổi token không đổi các khóa đó và không cho phép thu thêm vì không có dịch vụ mới.

### Bài 5

| Tiêu chí | Given–When–Then và bằng chứng |
|---|---|
| Phục vụ thua cuộc | Given chuyển đã thành công, nguồn không còn ở phiên bản 7; When xử lý `SERV-R01` dựa trên phiên bản 7; Then từ chối nhận phục vụ nguồn và yêu cầu tải trạng thái mới. Chỉ `QE-SIM-311` được hoạt động trong công đoạn, lượt vẫn `ENC-SIM-090`; giữ dấu vết xung đột, không thêm lượt/phí |
| Chuyển gửi lại | Given `XFER-R01` đã có kết quả thành công; When gửi lại cùng mã và nội dung; Then trả cùng đích `QE-SIM-311`/`E-003`, không tạo bản ghi hay token thứ ba. Đối chiếu mã yêu cầu, số bản ghi đích và sự kiện tác động nghiệp vụ |
| Phiếu nguồn cũ | Given `D-005` đã thu hồi; When quét tại D; Then không nhận phục vụ `QE-SIM-310`. Chỉ người được phân quyền tra được liên kết tới đích hiện hành sau xác minh; không hiện mã hồ sơ hay lịch sử chuyển trên bảng công cộng |
| Nhánh đích chưa xác nhận | Given kết quả chuyển chưa rõ và nguồn đã được khóa để bàn giao; When mất kết nối; Then báo chuyển chờ xác nhận, không đầu nào được nhận phục vụ cho đến khi xác định nhất quán. Giữ `ENC-SIM-090`, mã yêu cầu và quan hệ chuyển đang xử lý; tra lại kết quả cũ trước khi xác nhận/phục hồi, không cấp thêm token bằng yêu cầu mới |

Tiêu chí cuối là nhánh thay thế, không cộng thêm vào kết quả chuyển thành công của ba tiêu chí đầu. Nhật ký phải phân biệt yêu cầu bị từ chối, lần gửi lại và thay đổi nghiệp vụ đã cam kết để báo cáo không đếm các yêu cầu thành các lượt.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao cùng chuỗi `A-024` ở hai ngày khác nhau không đủ để kết luận là cùng một lần chờ?
2. Một lịch hẹn hợp lệ và một phiếu hàng đợi đã in có chứng minh lượt đã được mở, liên kết đúng và người cầm phiếu đã xác minh không?
3. Khi token hết hiệu lực, có được xóa quan hệ với bản ghi hàng đợi cũ để tránh nhầm không? Vì sao?
4. Vì sao “hoàn tất công đoạn ở B” không tự chứng minh mọi dịch vụ đã kết thúc hoặc viện phí đã thanh toán đủ?
5. Nếu có nhiều lần gọi nhắc cùng token, dùng số sự kiện gọi để tính số lượt sẽ sai ở điểm nào?
6. Vì sao hai hệ thống cùng ghi nhật ký một lần chuyển không có nghĩa đã có hai lần chuyển nghiệp vụ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Token chỉ duy nhất trong phạm vi đã chốt, như cơ sở, hàng và ngày nghiệp vụ. Cùng giá trị ở phạm vi khác có thể thuộc bản ghi và lượt khác; cần tra bằng đầy đủ phạm vi hoặc mã token nội bộ.
2. Không. Lịch hẹn là kế hoạch, phiếu là phương tiện gọi và số sảnh có thể tồn tại trước xác minh. Cần bằng chứng mở/chọn lượt hợp lệ, sự kiện liên kết và xác minh kín đáo tại điểm xử lý.
3. Không. Thu hồi kết thúc quyền sử dụng token chứ không xóa sự kiện đã xảy ra. Lịch sử hiệu lực và liên kết cũ giúp giải thích phiếu cũ, khiếu nại và phát hiện phục vụ sai sau thu hồi.
4. Trạng thái hàng đợi chỉ mô tả phần việc của hàng đó. Trạng thái lượt, dịch vụ, kết quả và tiền có quy tắc riêng; phải kiểm tra trên các đối tượng tương ứng thay vì suy từ việc không còn chờ.
5. Một lần chờ có thể được gọi nhiều lần nhưng vẫn là một bản ghi và một lượt. Đếm gọi đo hoạt động gọi; đếm lượt cần mã lượt phân biệt và quy tắc liên kết đã xác nhận.
6. Các bên có thể ghi cùng sự kiện để kiểm tra an ninh và đối soát. Cần liên hệ qua mã yêu cầu/sự kiện, nguồn/đích và kết quả nghiệp vụ; số dòng nhật ký không thay cho số chuyển đã thành công. Nhật ký cũng không thay sổ thu/hoàn.

</details>

## Checklist nghiệm thu

- [ ] Chốt riêng đối tượng được định danh của hồ sơ, lịch hẹn, lượt, bản ghi hàng đợi, token và dịch vụ/kết quả.
- [ ] Kiểm thử tính duy nhất của token theo cơ sở, hàng và ngày nghiệp vụ; phiếu ngày cũ không được nhận bằng một giá trị mơ hồ.
- [ ] In lại phiếu còn hiệu lực giữ nguyên mã lượt, bản ghi hàng và thời điểm bắt đầu chờ; chỉ tăng bản in thành công.
- [ ] Thay token trong cùng hàng thu hồi token cũ, giữ quan hệ cũ/mới và không tạo lượt hoặc bản ghi hàng đợi mới.
- [ ] Đổi quầy trong cùng hàng giữ lần chờ; chuyển hàng có quan hệ nguồn/đích, xác nhận bàn giao và không cho hai đầu cùng nhận phục vụ.
- [ ] Gửi lại cùng mã yêu cầu và nội dung trả kết quả cũ, không tăng bản ghi đích, token, lượt hoặc phí; thao tác dựa trên phiên bản cũ bị chặn.
- [ ] Lỗi bàn giao chưa rõ kết quả xuất hiện trong danh sách chuyển chờ xác nhận, có người phụ trách và không tự làm sống lại token nguồn.
- [ ] Bảng gọi, loa và phiếu không công khai mã hồ sơ/lượt, công nợ hoặc dữ liệu dịch vụ nhạy cảm; quyền tra cứu và xác minh tại quầy được kiểm thử.
- [ ] Báo cáo tách lượt, bản ghi hàng đợi, token, bản in và lần gọi; thời gian chờ không reset do in lại/đổi quầy và không cộng trùng các khoảng bao nhau.
- [ ] Thu, ghi giảm và hoàn tiền gắn mã lượt/dịch vụ/giao dịch bền vững; phân biệt lệnh hoàn chờ với tiền thực hoàn, đối soát riêng phần mỗi bên chịu.
- [ ] Sửa liên kết hồ sơ và điều chỉnh kết quả đi qua đúng vai trò phê duyệt; giữ định danh cũ, phiên bản và dấu vết, không để hàng đợi tự sửa dữ liệu chuyên môn.
- [ ] Nhật ký ghi người/thiết bị, thời điểm, đối tượng và kết quả; quyền xem được giới hạn, việc sửa nghiệp vụ không xóa dấu vết gốc.

## Tài liệu tham khảo

Các trang chính thức dưới đây được dùng để đối chiếu khái niệm. Bài sử dụng bản FHIR R4 4.0.1 cố định; khi triển khai phải thống nhất phiên bản và hồ sơ tích hợp cụ thể:

- [HL7 FHIR R4 Encounter](https://hl7.org/fhir/R4/encounter.html): ranh giới lượt phục vụ, liên hệ với lịch hẹn và định danh nghiệp vụ.
- [HL7 FHIR R4 Identifier](https://hl7.org/fhir/R4/datatypes.html#Identifier): phạm vi định danh, giá trị, thời gian hiệu lực và đơn vị cấp.
- [HL7 FHIR R4 AuditEvent](https://hl7.org/fhir/R4/auditevent.html): mô hình sự kiện phục vụ kiểm tra an ninh và truy cập.
- [HL7 FHIR R4 Security](https://hl7.org/fhir/R4/security.html): xác thực, phân quyền, kiểm toán và trách nhiệm bảo vệ dữ liệu khi tích hợp.

Những tên trạng thái, thời hạn token, cách tổ chức hàng, quy tắc giữ thứ tự, phạm vi một lượt và hạn mức phân quyền trong bài là thiết kế tình huống. Chúng cần được cơ sở xác nhận trước khi áp dụng. Không suy ra quy định pháp lý, bảo hiểm hoặc quy trình chuyên môn từ các số liệu giả lập.
