# Mô hình hóa trạng thái đối tượng và chuyển trạng thái hợp lệ

Trong chương **Kịch bản và chức năng** của module Business Analysis, mô hình trạng thái giúp BA làm rõ một đối tượng đang ở tình huống nào, có thể tiếp nhận sự kiện nào và được phép thay đổi ra sao. Một use case có thể diễn tả người dùng gửi phiếu; mô hình trạng thái bổ sung điều kiện để phiếu được gửi, bị trả lại hay vào đúng hàng chờ duyệt.

Đây là đầu vào hữu ích cho đặc tả yêu cầu, quy tắc quyết định, thiết kế dữ liệu, tiêu chí nghiệm thu và đối soát sau thay đổi. Bài học dùng tình huống phiếu đề nghị để xây mô hình chính; ví dụ sự kiện giao hàng và hoàn tiền giúp nhận ra giới hạn của cách chỉ lưu một cột trạng thái.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt trạng thái của đối tượng với công việc, người thực hiện và dữ liệu mô tả.
- Viết chuyển trạng thái bằng sự kiện, điều kiện bảo vệ và tác động.
- Tách điểm quyết định tức thời khỏi trạng thái mà đối tượng thực sự chờ.
- Chỉ ra chuyển hợp lệ, yêu cầu không được chấp nhận và phần quy tắc còn thiếu.
- Chuyển mô hình thành bảng đặc tả, lịch sử sự kiện và ca nghiệm thu có thể đối chiếu.
- Xác định dữ liệu cần ghi để đo thời gian chờ và tỷ lệ sai cấp.

Phạm vi mô hình chính bắt đầu khi phiếu ở trạng thái nháp và dừng ở lúc cấp duyệt bắt đầu xử lý. Tình huống chưa cung cấp chính sách về kết quả duyệt, từ chối, thanh toán, hủy hay thu hồi phiếu. Vì vậy, các phần đó được giữ thành câu hỏi khai thác yêu cầu, chưa đưa vào sơ đồ như quy tắc đã được chấp thuận.

## 2. Chọn đúng đối tượng trước khi đặt tên trạng thái

Sơ đồ trạng thái mô tả hành vi của một đối tượng theo các sự kiện trong vòng đời của nó. Một sự kiện có thể phù hợp ở trạng thái này nhưng không phù hợp ở trạng thái khác. Đây là đặc điểm được minh họa trong [hướng dẫn State Machine Diagram của Sparx Systems](https://sparxsystems.com/resources/tutorials/uml2/state-diagram.html).

Trong ví dụ chính, đối tượng là **một phiếu đề nghị**, được nhận diện bằng `phieu_id`. Đối tượng không phải toàn bộ phòng ban, tất cả người duyệt hay toàn bộ quy trình mua sắm. Một phiếu có thể được gửi nhiều lần nhưng vẫn phải biết lần gửi nào dẫn đến quyết định định tuyến nào.

| Thông tin đang xem xét | Cách biểu diễn phù hợp trong bài | Lý do |
|---|---|---|
| Nháp | Trạng thái | Phiếu đang được chuẩn bị, chưa vào hàng chờ duyệt |
| Cần bổ sung chứng từ | Trạng thái | Phiếu được trả lại và có thể chờ người gửi bổ sung |
| Trưởng bộ phận | Vai trò/cấp duyệt | Đây là người có trách nhiệm, chưa diễn tả tình trạng của phiếu |
| Chờ trưởng bộ phận duyệt | Trạng thái | Xác định được trách nhiệm hiện tại và sự kiện tiếp theo |
| Kiểm tra số tiền | Công việc hoặc điểm quyết định | Nếu xử lý tức thời thì không cần tạo một trạng thái chờ |
| Số tiền 20.000.000 đồng | Dữ liệu | Dùng để đánh giá điều kiện và chọn cấp |
| Số phút đã chờ | Giá trị tính toán | Suy ra từ các mốc thời gian, không thay thế trạng thái |

Một phép thử hữu ích: nếu để đối tượng ở tình huống này trong một giờ, có ý nghĩa nghiệp vụ để hỏi “đang chờ điều gì, ai có thể tác động, điều kiện nào phải giữ đúng” hay không? Đây là cách gợi ý tìm trạng thái ổn định, không phải định nghĩa rằng mọi trạng thái đều phải kéo dài.

BPMN có thể mô tả chuỗi công việc và sự phối hợp giữa các bên. Mô hình trạng thái tập trung vào những thay đổi hợp lệ của phiếu. Bảng quyết định có thể diễn tả cách chọn cấp duyệt; mô hình trạng thái chỉ rõ lúc nào được phép gọi quyết định đó và kết quả dẫn phiếu đến đâu. BA cần giữ các mô hình nhất quán về cùng một quy tắc.

## 3. Đọc một chuyển trạng thái

Dùng dạng nhãn sau trong bài:

```text
Sự kiện [điều kiện bảo vệ] / tác động
```

Trong một chuyển trạng thái, trigger là nguyên nhân kích hoạt, guard là điều kiện cần đúng và effect là hành động gắn với chuyển đó. Các thành phần này được mô tả trong [phần Transitions của hướng dẫn Sparx Systems](https://sparxsystems.com/resources/tutorials/uml2/state-diagram.html).

Ví dụ do bài học đề xuất:

```text
Chờ giám đốc duyệt
  -- Bắt đầu xử lý [người thực hiện thuộc đúng cấp được giao]
     / ghi thời điểm bắt đầu của lượt chờ -->
Đang được giám đốc xử lý
```

Có bốn câu hỏi cần trả lời:

1. Phiếu có đang ở đúng trạng thái nguồn không?
2. Sự kiện nào vừa xảy ra và có thể nhận diện lần gửi của sự kiện không?
3. Những điều kiện nào phải đúng tại thời điểm chấp nhận sự kiện?
4. Trạng thái và dữ liệu nào thay đổi khi chấp nhận?

“Đủ chứng từ” là điều kiện. “Người gửi bấm gửi lại phiếu” là sự kiện. “Tạo lượt chờ và ghi thời điểm vào hàng chờ” là tác động. Trộn ba loại này sẽ làm đặc tả khó kiểm tra: nhóm phát triển có thể không biết chỉ cần tải lên tệp là được vào hàng chờ hay phải có một lần xác nhận và gửi lại.

Trong đặc tả này, điều kiện bảo vệ chỉ kiểm tra dữ liệu, không tự gửi thông báo, tạo hàng chờ hoặc cập nhật trạng thái. Đưa các việc có tác động vào phần hành động giúp tránh trường hợp chỉ đánh giá điều kiện đã làm thay đổi hệ thống.

### Trạng thái chờ và điểm lựa chọn

Điểm lựa chọn `choice` dùng điều kiện tại thời điểm chạy để quyết định nhánh đi tiếp. Nó không đại diện cho một nơi đối tượng lưu lại chờ người khác hành động. Nếu nhiều điều kiện cùng đúng, nhánh được chọn có thể không xác định theo ý định nghiệp vụ; nếu không nhánh nào đúng, mô hình có vấn đề. Cần thiết kế các nhánh rõ ràng và bao phủ miền dữ liệu đã xác định. Xem [mô tả Choice của Sparx Systems](https://sparxsystems.com/enterprise_architect_user_guide/17.2/modeling_languages/choice.html).

Trong bài, kiểm tra số tiền và chọn cấp được mô hình hóa bằng điểm lựa chọn. “Cần bổ sung chứng từ” là trạng thái chờ vì người gửi phải thực hiện hành động tiếp theo. Nếu việc xác minh chứng từ thực tế cần một bộ phận xử lý nhiều giờ, BA phải bổ sung trạng thái chờ xác minh cùng sự kiện có kết quả; không nên giấu thời gian chờ đó trong một hình thoi.

### Không đổi trạng thái vẫn có thể có xử lý

Nhận lại một sự kiện đã xử lý có thể chỉ tạo phản hồi xác nhận đã nhận, không thay đổi trạng thái nghiệp vụ. Yêu cầu bị từ chối do sai cấp cũng có thể được ghi nhật ký. Vì vậy, “trạng thái trước bằng trạng thái sau” chưa đủ để kết luận không có hành vi.

Cần phân biệt xử lý nội bộ không rời trạng thái với một chuyển đi ra rồi quay lại chính trạng thái đó. Nếu tác động khi vào hàng chờ là ghi thời điểm mới, việc vẽ một vòng quay lại để xử lý thông điệp trùng có thể vô tình làm đặt lại thời gian chờ. Hãy mô tả trực tiếp hành vi mong muốn của trường hợp trùng.

## 4. Dữ kiện bắt buộc và giả định thực hành

### 4.1. Quy tắc được cung cấp

Tất cả số tiền dưới đây tính bằng đồng Việt Nam:

| Mã | Quy tắc |
|---|---|
| R1 | Trước tiên kiểm tra số tiền phải là số nguyên dương |
| R2 | Nếu số tiền hợp lệ nhưng phiếu thiếu chứng từ, trả lại để bổ sung trước khi chọn cấp duyệt |
| R3 | Chỉ với phiếu hợp lệ, đủ chứng từ: dưới 20.000.000 đồng do trưởng bộ phận duyệt; từ 20.000.000 đồng do giám đốc duyệt |
| R4 | Cần đo thời gian chờ và tỷ lệ sai cấp |

Tại đúng **20.000.000 đồng**, cấp đúng là giám đốc. Số tiền `0`, số âm hoặc số không nguyên không qua R1. Phiếu 30.000.000 đồng thiếu chứng từ phải được trả lại bổ sung, chưa được vào hàng chờ giám đốc.

“Dưới 20 triệu” chỉ là nhánh chọn cấp sau khi đã qua hai điều kiện đầu vào. Nếu dùng điều kiện đó trực tiếp trên mọi phiếu thì số âm cũng có thể bị định tuyến vào trưởng bộ phận.

### 4.2. Giả định để có một mô hình thực hành cụ thể

Các điểm sau do bài học **đề xuất để minh họa**, cần được nghiệp vụ xác nhận trước khi dùng làm yêu cầu thật:

| Mã | Giả định thực hành |
|---|---|
| A1 | Phiếu bị yêu cầu sửa hoặc bổ sung vẫn giữ `phieu_id`; mỗi lần gửi lại có mã lần gửi mới và được kiểm tra lại toàn bộ từ R1 |
| A2 | Khi đánh giá một lần gửi, dữ liệu cần cho lựa chọn đã có; kết quả chứng từ trong miền ví dụ chỉ gồm `ĐỦ` hoặc `THIẾU` đã được xác định |
| A3 | Cho phép sửa nội dung trước khi vào hàng chờ. Sau khi vào hàng chờ, nội dung dùng để định tuyến được giữ theo phiên bản; sửa, thu hồi hay định tuyến lại cần quy tắc riêng |
| A4 | Khi người đúng cấp bắt đầu xử lý, hệ thống ghi mốc bắt đầu một lần cho lượt chờ hiện hành; việc mở màn hình xem phiếu chưa mặc nhiên là bắt đầu xử lý |
| A5 | Yêu cầu không được phép tại trạng thái hiện tại hoặc do sai cấp không làm thay đổi trạng thái, dữ liệu cấp duyệt hay mốc thời gian; trả kết quả không chấp nhận kèm lý do |

A2 không có nghĩa là “tải lên tệp = đủ chứng từ”. Tệp có thể sai loại, không đọc được hoặc còn thiếu thành phần. Người/cơ chế nào xác định đủ chứng từ là một phần cần khai thác.

Nếu có giá trị “chưa xác minh” trong hệ thống thật, không tự coi nó là `ĐỦ`. BA cần hỏi phải chờ xác minh, trả lại hay thực hiện hành động nào khác rồi mới hoàn thiện nhánh xử lý. Sơ đồ dưới đây chỉ bao phủ miền dữ liệu của A2.

## 5. Xây dựng mô hình trạng thái của phiếu

### 5.1. Danh mục trạng thái ổn định

| Trạng thái | Ý nghĩa | Điều kiện quan trọng phải giữ |
|---|---|---|
| Nháp | Người gửi đang chuẩn bị phiếu | Chưa có lượt chờ duyệt |
| Cần sửa số tiền | Lần gửi gần nhất không qua R1 | Chưa chọn cấp duyệt và chưa tạo lượt chờ |
| Cần bổ sung chứng từ | Số tiền hợp lệ nhưng chứng từ thiếu | Chưa chọn cấp duyệt và chưa tạo lượt chờ |
| Chờ trưởng bộ phận duyệt | Phiếu đủ điều kiện, số tiền dưới ngưỡng | Cấp được giao là trưởng bộ phận; có mốc vào hàng chờ |
| Chờ giám đốc duyệt | Phiếu đủ điều kiện, số tiền từ ngưỡng | Cấp được giao là giám đốc; có mốc vào hàng chờ |
| Đang được trưởng bộ phận xử lý | Người đúng cấp đã bắt đầu xử lý | Có mốc bắt đầu của lượt chờ |
| Đang được giám đốc xử lý | Người đúng cấp đã bắt đầu xử lý | Có mốc bắt đầu của lượt chờ |

Hai trạng thái đang xử lý được thêm để quan sát điểm kết thúc của khoảng chờ theo A4. Chúng chưa nói phiếu đã được duyệt hay đã được chi tiền.

### 5.2. Sơ đồ trong phạm vi bài

```mermaid
stateDiagram-v2
    state "Nháp" as Nhap
    state "Cần sửa số tiền" as CanSuaTien
    state "Cần bổ sung chứng từ" as CanBoSung
    state "Chờ trưởng bộ phận duyệt" as ChoTBP
    state "Chờ giám đốc duyệt" as ChoGD
    state "Đang được trưởng bộ phận xử lý" as XuLyTBP
    state "Đang được giám đốc xử lý" as XuLyGD
    state KiemTraTien <<choice>>
    state KiemTraHoSo <<choice>>
    state ChonCap <<choice>>

    [*] --> Nhap
    Nhap --> KiemTraTien: Gửi phiếu
    CanSuaTien --> KiemTraTien: Gửi lại phiếu
    CanBoSung --> KiemTraTien: Gửi lại phiếu

    KiemTraTien --> CanSuaTien: [số tiền không hợp lệ]
    KiemTraTien --> KiemTraHoSo: [số tiền là số nguyên dương]
    KiemTraHoSo --> CanBoSung: [thiếu chứng từ]
    KiemTraHoSo --> ChonCap: [đủ chứng từ]
    ChonCap --> ChoTBP: [số tiền < 20000000] / tạo lượt chờ
    ChonCap --> ChoGD: [số tiền >= 20000000] / tạo lượt chờ

    ChoTBP --> XuLyTBP: Bắt đầu xử lý [đúng cấp] / ghi mốc bắt đầu
    ChoGD --> XuLyGD: Bắt đầu xử lý [đúng cấp] / ghi mốc bắt đầu
```

Đọc một đường đi đầy đủ: nhận sự kiện gửi phiếu → kiểm tra số tiền → kiểm tra chứng từ → chọn cấp → ghi nhận vào hàng chờ. Ba điểm lựa chọn không phải ba trạng thái để lưu phiếu chờ xử lý trong mô hình này.

Sơ đồ không dùng nút kết thúc ở trạng thái đang xử lý vì vòng đời còn tiếp diễn ngoài phạm vi bài. Muốn bổ sung kết quả duyệt phải khai thác rõ ai được quyết định, có được trả lại hay không, phiếu đã quyết định có thể sửa hay không và ảnh hưởng đến những đối tượng liên quan.

Có thể thiết kế một trạng thái “Chờ duyệt” cùng thuộc tính `cap_duyet` thay cho hai trạng thái chờ riêng. Khi đó phải giữ được các bất biến về cấp và điều kiện của sự kiện bắt đầu xử lý. Bài tách riêng hai trạng thái để dễ đọc và dễ tìm lỗi định tuyến; không yêu cầu mọi hệ thống phải dùng cùng một cấu trúc lưu trữ.

### 5.3. Bảng chuyển trạng thái là phần đặc tả cần đi kèm

Bảng gộp đường đi qua các điểm lựa chọn thành kết quả từ một trạng thái ổn định đến trạng thái ổn định kế tiếp:

| Mã | Nguồn và sự kiện | Điều kiện | Tác động khi chấp nhận | Đích | Căn cứ |
|---|---|---|---|---|---|
| T1 | Nháp / cần sửa / cần bổ sung; gửi hoặc gửi lại | Số tiền không là số nguyên dương | Ghi lần gửi và lý do số tiền; không chọn cấp, không tạo lượt chờ | Cần sửa số tiền | R1, A1 |
| T2 | Cùng nhóm nguồn trên; gửi hoặc gửi lại | Số tiền hợp lệ, thiếu chứng từ | Ghi lần gửi và nội dung cần bổ sung; không chọn cấp, không tạo lượt chờ | Cần bổ sung chứng từ | R1–R2, A1–A2 |
| T3 | Cùng nhóm nguồn trên; gửi hoặc gửi lại | Số tiền hợp lệ, đủ chứng từ, dưới 20.000.000 | Ghi phiên bản định tuyến; giao cấp trưởng bộ phận; tạo lượt chờ và mốc vào hàng | Chờ trưởng bộ phận duyệt | R1–R3, A1–A3 |
| T4 | Cùng nhóm nguồn trên; gửi hoặc gửi lại | Số tiền hợp lệ, đủ chứng từ, từ 20.000.000 | Ghi phiên bản định tuyến; giao cấp giám đốc; tạo lượt chờ và mốc vào hàng | Chờ giám đốc duyệt | R1–R3, A1–A3 |
| T5 | Chờ trưởng bộ phận; bắt đầu xử lý | Người thực hiện thuộc đúng cấp được giao | Ghi mốc bắt đầu của lượt chờ hiện hành | Đang được trưởng bộ phận xử lý | A4 |
| T6 | Chờ giám đốc; bắt đầu xử lý | Người thực hiện thuộc đúng cấp được giao | Ghi mốc bắt đầu của lượt chờ hiện hành | Đang được giám đốc xử lý | A4 |
| T7 | Đang chờ duyệt; người sai cấp yêu cầu bắt đầu | Không thỏa điều kiện cấp | Không thực hiện chuyển; trả lý do, có thể ghi nhật ký yêu cầu bị từ chối | Giữ nguyên | A5 |
| T8 | Đang chờ duyệt; yêu cầu gửi lại nội dung | Không thuộc tập thao tác cho phép trong mô hình | Không thực hiện chuyển hay ghi đè phiên bản đang chờ | Giữ nguyên | A3, A5 |

T7–T8 mô tả kết quả khi yêu cầu không được chấp nhận, không phải các mũi tên chuyển nghiệp vụ mới. Quyền sửa sau khi vào hàng chờ hiện là giả định giới hạn của bài, không suy ra từ riêng R1–R3.

Một ô không có trong bảng chưa tự động có nghĩa “cho phép” hoặc “cấm”. BA cần phân loại rõ: đã xác định không được chấp nhận, xử lý nội bộ không chuyển trạng thái, hay còn thiếu yêu cầu. Đặc tả phải hướng dẫn nhóm triển khai cách phản hồi; tránh để mỗi kênh tự chọn hành vi.

## 6. Bất biến và dấu vết qua nhiều lần gửi

Bất biến là điều kiện cần giữ đúng ở những trạng thái hoặc thời điểm đã nêu. Với phạm vi ví dụ:

- Phiếu không qua kiểm tra số tiền chưa có cấp duyệt được giao và chưa có lượt chờ duyệt.
- Phiếu có số tiền hợp lệ nhưng thiếu chứng từ cũng chưa có cấp duyệt được giao và chưa có lượt chờ duyệt.
- Mỗi lượt chờ được tạo từ một phiên bản hợp lệ, đủ chứng từ và có đúng một cấp được giao.
- Với phiên bản đang chờ, dưới 20 triệu gắn với trưởng bộ phận; từ 20 triệu gắn với giám đốc.
- Mốc bắt đầu xử lý của một lượt không được trước mốc vào hàng chờ; gửi lại thông điệp bắt đầu không được đặt lại mốc đã ghi.

Các bất biến về không chọn cấp trước khi đủ điều kiện được áp dụng cho cấp **được giao để duyệt**, không ngăn hệ thống hiển thị một kết quả dự kiến có nhãn rõ ràng. Tuy nhiên, kết quả dự kiến không được dùng để tạo hàng chờ thật hoặc tính như lần định tuyến thực tế.

### Một chuỗi sự kiện giả lập thêm

Giả sử cùng phiếu `PH-101` được xử lý theo A1–A5:

| Bước | Dữ liệu hoặc sự kiện | Trạng thái sau bước | Giải thích |
|---|---|---|---|
| 1 | Gửi lần 1: số tiền 0, thiếu chứng từ | Cần sửa số tiền | Dừng ở R1, chưa chọn cấp |
| 2 | Gửi lần 2: 19.999.999 đồng, thiếu chứng từ | Cần bổ sung chứng từ | Qua R1, dừng ở R2 |
| 3 | Người gửi tải thêm tệp | Cần bổ sung chứng từ | Tải tệp chưa đồng nghĩa kết quả chứng từ đã là đủ |
| 4 | Sau khi xác định đủ chứng từ, gửi lần 3 với số tiền 20.000.000 đồng | Chờ giám đốc duyệt | Kiểm tra lại từ R1 theo A1; đúng ngưỡng thuộc giám đốc |
| 5 | Trưởng bộ phận yêu cầu bắt đầu xử lý | Chờ giám đốc duyệt | Sai cấp, không ghi mốc bắt đầu |
| 6 | Người đúng cấp giám đốc bắt đầu xử lý | Đang được giám đốc xử lý | Ghi mốc bắt đầu cho lượt chờ |

Bước 4 thay đổi cả số tiền so với bước 2, nên không thể chỉ kiểm tra “đã có thêm chứng từ” rồi dùng lại cấp dự kiến cũ. Đây là giá trị của việc gắn quyết định với phiên bản dữ liệu.

## 7. Dữ liệu cần có để mô hình kiểm chứng được

Một cột `status` hiện tại giúp hiển thị phiếu nhưng không trả lời được phiếu từng đi sai cấp hay đã chờ bao lâu trước khi sửa lỗi. Có thể đề xuất bộ dữ liệu sau; cách lưu bảng hoặc nhật ký cụ thể do nhóm thiết kế quyết định.

| Nhóm | Dữ liệu gợi ý | Câu hỏi được trả lời |
|---|---|---|
| Nhận diện | Mã phiếu, mã lần gửi, phiên bản dữ liệu | Quyết định đang xét thuộc lần gửi nào? |
| Đầu vào | Số tiền, kết quả kiểm tra chứng từ, tham chiếu chứng từ | Có đủ căn cứ để vào hàng chờ không? |
| Chuyển trạng thái | Mã sự kiện/lệnh, trạng thái trước và sau, lý do, người/hệ thống tác động | Điều gì dẫn đến thay đổi? |
| Quyết định | Phiên bản quy tắc, cấp thực tế được chọn, cấp đúng được đối chiếu | Định tuyến có đúng quy tắc tại thời điểm đó không? |
| Lịch sử định tuyến | Cấp và thời điểm của lần định tuyến đầu, các lần sửa sau đó | Có từng chọn sai cấp lần đầu không? |
| Lượt chờ | Mã lượt chờ, mốc vào hàng, mốc bắt đầu xử lý, lý do rời hàng nếu có | Đo đúng khoảng chờ nào? |
| Tiếp nhận thông điệp | Thời điểm sự kiện xảy ra và thời điểm hệ thống nhận | Sự kiện đến muộn hay xảy ra muộn? |

Đừng ghi đè cấp chọn lần đầu bằng cấp hiện tại khi sửa lỗi. Nếu chỉ nhìn cấp hiện tại sau khi điều chỉnh thì phiếu từng định tuyến sai có thể biến mất khỏi chỉ số chất lượng.

### Thông điệp trùng và thao tác đồng thời

Một đề xuất bổ sung cho triển khai là nhận diện mỗi lệnh bằng mã duy nhất. Cùng mã lệnh và cùng nội dung gửi lại thì không tạo thêm lượt chờ hay ghi lại mốc bắt đầu; cùng mã nhưng nội dung khác cần được nhận diện là xung đột để xử lý theo hợp đồng tích hợp. Đây là đề xuất kỹ thuật cần thống nhất, không phải dữ kiện đã cho về vòng đời phiếu.

Hai yêu cầu bắt đầu xử lý có thể đến gần như đồng thời. Tiêu chí nghiệp vụ cần đạt là chỉ một yêu cầu làm phát sinh chuyển hợp lệ và mốc bắt đầu đầu tiên được giữ nguyên. Việc kiểm tra trạng thái và ghi thay đổi phải bảo đảm tính nhất quán khi thực hiện đồng thời; chỉ kiểm tra ở giao diện là chưa đủ để chứng minh tiêu chí này.

## 8. Đo thời gian chờ và tỷ lệ sai cấp

R4 yêu cầu đo nhưng chưa quy định công thức. Hai cách định nghĩa dưới đây là **đề xuất cần nghiệp vụ xác nhận**, không phải công thức mặc định cho mọi tổ chức.

### 8.1. Thời gian chờ của một lượt

```text
Thời gian chờ duyệt của một lượt
= Thời điểm bắt đầu xử lý − Thời điểm vào hàng chờ duyệt
```

Ví dụ bổ sung: lượt chờ giám đốc bắt đầu lúc 09:30, người đúng cấp bắt đầu xử lý lúc 10:00 cùng ngày. Theo thời gian liên tục, lượt đó chờ 30 phút. Nếu phiếu đã bị trả lại bổ sung từ 09:00 thì 30 phút trước khi vào hàng chờ không nằm trong chỉ số này; có thể đo riêng thời gian bổ sung hoặc tổng thời gian xuyên suốt.

Thời điểm phê duyệt cuối cùng không thay thế mốc bắt đầu xử lý. Lấy lúc quyết định trừ lúc vào hàng sẽ bao gồm cả thời gian xử lý và có thể cả các khoảng gián đoạn khác.

Trước khi tổng hợp, cần chốt:

- Dùng thời gian liên tục hay lịch làm việc; múi giờ và nguồn thời gian nào được áp dụng.
- Một lần trả lại, chuyển cấp hoặc vào hàng lại tạo lượt mới ra sao; đo từng lượt hay toàn bộ vòng đời.
- Lượt còn mở được báo tuổi chờ tại thời điểm chốt dữ liệu hay xử lý theo phương pháp nào khác; không tự ghi thời gian chờ bằng 0.
- Lượt thiếu mốc hoặc có mốc ngược được tách là dữ liệu cần xử lý, không âm thầm tính vào trung bình.

Nếu lượt rời hàng do chuyển cấp mà chưa có ai bắt đầu xử lý, không gán thời điểm rời hàng thành thời điểm bắt đầu. Cần có lý do kết thúc lượt và định nghĩa phép đo tương ứng. Nếu chỉ báo các lượt đã bắt đầu, nên báo thêm số lượt còn mở để người đọc hiểu phạm vi số liệu.

### 8.2. Tỷ lệ sai cấp lần định tuyến đầu

```text
Tỷ lệ sai cấp lần định tuyến đầu
= Số phiếu hợp lệ, đủ chứng từ bị chọn sai cấp lần đầu
  / Tổng số phiếu hợp lệ, đủ chứng từ được định tuyến lần đầu
  × 100%
```

Ví dụ bộ log giả lập có 4 phiếu đủ điều kiện được định tuyến lần đầu, trong đó 1 phiếu chọn sai cấp: tỷ lệ là `1 / 4 × 100% = 25%`. Việc sửa cấp sau đó không xóa lỗi lần đầu.

Giả sử còn 2 phiếu chưa đủ điều kiện vẫn bị đẩy vào hàng chờ, gồm 1 phiếu số tiền không hợp lệ và 1 phiếu thiếu chứng từ. Hai phiếu này là vi phạm điều kiện tiếp nhận, cần được báo riêng; không đưa chúng vào mẫu số 4 theo định nghĩa đang dùng. Cách tách này giúp không che lỗi bỏ qua bước kiểm tra bằng một tỷ lệ sai cấp có vẻ thấp.

Cần thống nhất kỳ đo, cách nhận diện lần đầu, quy tắc tại thời điểm định tuyến và cách xử lý thiếu bằng chứng. Nếu mẫu số bằng 0 thì chưa có tập phiếu để đánh giá tỷ lệ, không tự kết luận tỷ lệ bằng 0%. Nếu muốn đo mọi lần định tuyến, phải đặt tên và định nghĩa một chỉ số khác với chỉ số lần đầu này.

## 9. Mở rộng tư duy sang sự kiện API giao hàng

Tình huống được cung cấp yêu cầu đối soát sự kiện API giao hàng đến sai thứ tự, gửi trùng hoặc thất lạc theo **mã vận đơn và mã sự kiện**. Ở đây đối tượng theo dõi là vận đơn, tách khỏi phiếu đề nghị của mô hình chính.

Ví dụ bổ sung dưới đây giả định đối tác đã xác nhận một tuyến đơn giản có “đang vận chuyển → đã giao”, và thông tin thời điểm phát sinh có ý nghĩa theo hợp đồng sự kiện:

| Mã vận đơn | Mã sự kiện | Nội dung | Phát sinh | Hệ thống nhận |
|---|---|---|---|---|
| VD-01 | E-02 | Đã giao | 10:00 | 10:01 |
| VD-01 | E-01 | Đang vận chuyển | 09:00 | 10:03 |
| VD-01 | E-02 | Bản gửi lại cùng nội dung đã giao | 10:00 | 10:05 |

Sau dòng đầu, thông tin hiện tại đã là đã giao. Dòng hai đến sau nhưng mô tả sự kiện xảy ra trước; không được tự động lùi trạng thái chỉ vì đây là thông điệp nhận mới nhất. Lưu sự kiện để đối soát lịch sử và áp dụng quy tắc dựng trạng thái đã thống nhất với đối tác. Dòng ba có cùng cặp `(VD-01, E-02)` và cùng nội dung nên không gây tác động nghiệp vụ lần hai.

Thời điểm phát sinh hỗ trợ phân tích nhưng không tự nó giải quyết mọi trường hợp sai thứ tự. Cần biết nguồn có đáng tin cậy về thứ tự không, có phiên bản hoặc số thứ tự do nguồn cung cấp không, có sự kiện điều chỉnh hợp lệ không và cách đối tác định nghĩa vòng đời. Không tự đặt một bảng xếp hạng trạng thái tăng mãi vì nghiệp vụ thật có thể có giao thất bại, giao lại hoặc hoàn hàng.

Nếu cùng cặp mã nhưng nội dung khác nhau, không âm thầm coi là bản trùng giống hệt. Cần lưu bằng chứng và áp dụng quy tắc xử lý xung đột được thống nhất.

Không thấy một sự kiện cũng chưa đủ để kết luận đã thất lạc. Muốn xác nhận thiếu, cần biết sự kiện nào được kỳ vọng từ nguồn nào và đã quá khoảng chờ hoặc điều kiện đối soát đã thỏa thuận hay chưa. Không suy ra mất `E-03` chỉ từ cách đặt mã E-01, E-02. Nếu nguồn có API truy vấn lịch sử hoặc trạng thái, BA cần đặc tả trách nhiệm đối soát và cách xử lý chênh lệch.

## 10. Phân biệt trạng thái với số dư trong hoàn tiền

Tình huống được cung cấp có đơn hàng 900.000 đồng, hai lần hoàn 300.000 và 200.000 đồng; yêu cầu thứ hai được gửi trùng. Cần phân biệt trạng thái của đơn hàng với trạng thái của từng yêu cầu hoàn tiền.

Nếu cả hai lần hoàn đều hợp lệ và **đã hoàn thành**, còn bản gửi trùng của yêu cầu thứ hai không có thêm tác động, thì:

```text
Tổng đã hoàn = 300.000 + 200.000 = 500.000 đồng
Số tiền còn lại sau hoàn = 900.000 − 500.000 = 400.000 đồng
```

Không cộng bản gửi trùng thành một lần hoàn mới. Cũng không lấy một yêu cầu mới tiếp nhận hoặc đang xử lý để khẳng định tiền đã hoàn xong. Muốn kết luận số đã hoàn, phải có sự kiện xác nhận hoàn thành và quy tắc nhận diện yêu cầu trùng. Số tiền còn lại sau hoàn không đồng nghĩa lợi nhuận.

Ví dụ này cho thấy một trạng thái chung “đã hoàn tiền” có thể làm mất thông tin hoàn một phần, từng yêu cầu và từng lần gửi lại. Mô hình đối tượng, lịch sử sự kiện và dữ liệu số tiền cần hỗ trợ nhau.

## 11. Bài tập thực hành

Dùng R1–R4 và A1–A5 của bài. Không tự bổ sung chính sách phê duyệt cuối cùng.

### Bài 1. Phân loại thành phần

Phân loại từng mục thành trạng thái, sự kiện, điều kiện hoặc tác động: “chờ giám đốc duyệt”, “gửi lại phiếu”, “số tiền là số nguyên dương”, “ghi thời điểm vào hàng chờ”. Với “kiểm tra chứng từ”, hãy giải thích khi nào đó là một bước xử lý tức thời và khi nào cần mô hình một trạng thái chờ riêng.

### Bài 2. Xác định đường đi hợp lệ

Các phiếu sau đều đang ở nháp và được gửi lần đầu:

| Phiếu | Số tiền, đồng | Chứng từ |
|---|---:|---|
| P1 | 0 | Đủ |
| P2 | 19.999.999 | Thiếu |
| P3 | 19.999.999 | Đủ |
| P4 | 20.000.000 | Đủ |
| P5 | 20.000.000,5 | Đủ |
| P6 | 30.000.000 | Thiếu |

Ghi trạng thái sau xử lý, cấp duyệt được giao nếu có và quy tắc quyết định kết quả. Với P5, giá trị được hiểu là số có phần thập phân, không phải lỗi trình bày dấu phân cách.

### Bài 3. Tìm lỗi ở điều kiện chọn cấp

Một nhóm đề xuất hai nhánh ngay sau khi người dùng gửi: `[số tiền < 20 triệu] → chờ trưởng bộ phận` và `[số tiền >= 20 triệu] → chờ giám đốc`. Hãy nêu ít nhất hai lỗi nghiệp vụ và viết lại thứ tự kiểm tra.

### Bài 4. Phân tích gửi lại và thao tác sai cấp

Phiếu 20.000.000 đồng đang cần bổ sung chứng từ. Người gửi tải lên tệp rồi trưởng bộ phận bấm bắt đầu xử lý. Có được chuyển sang đang xử lý không? Cần những sự kiện và điều kiện nào để đi đến đang được giám đốc xử lý? Có được dùng mốc thao tác sai cấp làm mốc bắt đầu chờ hoặc kết thúc chờ không?

### Bài 5. Định nghĩa và tính chỉ số

Một lượt vào hàng lúc 09:30, bắt đầu xử lý đúng cấp lúc 10:00 cùng ngày. Tính thời gian chờ liên tục. Trong cùng kỳ, có 4 phiếu đủ điều kiện được định tuyến lần đầu, 1 phiếu sai cấp; có thêm 2 phiếu chưa đủ điều kiện bị định tuyến. Tính tỷ lệ theo định nghĩa ở mục 8 và nêu cách báo hai phiếu còn lại. Nếu không có phiếu đủ điều kiện nào được định tuyến lần đầu thì báo thế nào?

### Bài 6. Sự kiện đến muộn và gửi trùng

Dùng ba dòng sự kiện VD-01 ở mục 9. Nêu vì sao dòng thứ hai không tự động làm lùi trạng thái, khóa dùng nhận diện bản trùng và điều kiện cần có trước khi kết luận một sự kiện bị thất lạc. Nếu E-02 gửi lại nhưng khác nội dung thì xử lý như bản trùng giống hệt có phù hợp không?

### Bài 7. Hoàn tiền và phạm vi mô hình

Với đơn hàng 900.000 đồng ở mục 10, tính tổng đã hoàn và số còn lại khi cả hai lần hoàn đã hoàn thành, bản trùng không có tác động mới. Nếu lần hoàn 200.000 đồng mới được tiếp nhận, vì sao chưa đủ căn cứ khẳng định tổng đã hoàn là 500.000 đồng? Nêu ba câu hỏi cần khai thác trước khi bổ sung trạng thái kết quả duyệt vào mô hình phiếu.

## 12. Tự đối chiếu

### Bài 1

“Chờ giám đốc duyệt” là trạng thái; “gửi lại phiếu” là sự kiện; “số tiền là số nguyên dương” là điều kiện; “ghi thời điểm vào hàng chờ” là tác động. Nếu kiểm tra chứng từ có kết quả ngay trong lần gửi theo A2 thì dùng điểm quyết định. Nếu phải chờ bộ phận xác minh, cần xem xét trạng thái chờ xác minh và sự kiện trả kết quả, kèm quy tắc xử lý chưa xác định.

### Bài 2

| Phiếu | Trạng thái kết quả | Cấp được giao | Căn cứ |
|---|---|---|---|
| P1 | Cần sửa số tiền | Chưa có | 0 không là số nguyên dương |
| P2 | Cần bổ sung chứng từ | Chưa có | R2 được xét trước chọn cấp |
| P3 | Chờ trưởng bộ phận duyệt | Trưởng bộ phận | Hợp lệ, đủ chứng từ, dưới 20 triệu |
| P4 | Chờ giám đốc duyệt | Giám đốc | Hợp lệ, đủ chứng từ, đúng ngưỡng 20 triệu |
| P5 | Cần sửa số tiền | Chưa có | Có phần thập phân, không qua R1 |
| P6 | Cần bổ sung chứng từ | Chưa có | Số tiền lớn không cho phép bỏ qua chứng từ |

### Bài 3

Hai nhánh bỏ qua tính nguyên dương và tình trạng chứng từ. Phiếu số tiền âm có thể bị đưa vào trưởng bộ phận; phiếu thiếu chứng từ có thể bị đưa vào một cấp duyệt. Cách sửa là kiểm tra R1, sau đó R2, rồi mới áp dụng ngưỡng R3 trên tập phiếu đủ điều kiện.

### Bài 4

Không được chuyển chỉ vì tải lên tệp; chưa có căn cứ chứng từ đã đủ và chưa có lần gửi lại được kiểm tra. Theo A1–A2, cần xác định chứng từ đủ, gửi lại, kiểm tra lại số tiền, kiểm tra chứng từ, chọn giám đốc và tạo lượt chờ. Sau đó sự kiện bắt đầu xử lý do người đúng cấp mới đưa phiếu sang đang được giám đốc xử lý. Thao tác sai cấp không tạo mốc vào hàng hoặc mốc bắt đầu xử lý theo A5.

### Bài 5

Thời gian chờ là 30 phút. Tỷ lệ sai cấp lần đầu là 25%. Hai phiếu chưa đủ điều kiện bị định tuyến được báo riêng như vi phạm điều kiện tiếp nhận, không thêm vào mẫu số 4. Khi mẫu số bằng 0, báo chưa có tập phiếu để đánh giá tỷ lệ và nêu số lượng, không thay bằng 0%.

### Bài 6

Dòng đến lúc 10:03 mô tả một sự kiện phát sinh lúc 09:00; thời điểm nhận không quyết định thứ tự nghiệp vụ. Với tuyến giả lập và quy tắc đối tác đã thống nhất, cần giữ kết quả đã giao đồng thời bổ sung lịch sử đến muộn. Nhận diện bản trùng bằng cặp mã vận đơn và mã sự kiện, đồng thời kiểm tra nội dung. Thiếu sự kiện chỉ được kết luận khi có nguồn kỳ vọng và điều kiện chờ/đối soát đã thỏa thuận. Cùng mã khác nội dung là xung đột cần xử lý, không phải bản trùng giống hệt.

### Bài 7

Tổng đã hoàn là 500.000 đồng; còn lại sau hoàn là 400.000 đồng. Nếu yêu cầu 200.000 đồng mới tiếp nhận, sự kiện đó chưa chứng minh việc hoàn đã hoàn thành; không đủ căn cứ tính khoản này vào số đã hoàn. Ba câu hỏi có thể là: ai có quyền ra quyết định; có được trả lại hoặc từ chối và vì lý do nào; phiếu đã quyết định có được sửa, thu hồi hoặc mở lại không. Cần làm rõ thêm tác động đến thanh toán nếu mở rộng đến giai đoạn đó.

## 13. Dùng kết quả trong hồ sơ BA

Một bộ tài liệu thực hành có thể gồm danh mục trạng thái kèm ý nghĩa, sơ đồ trong phạm vi xác định, bảng chuyển, bất biến, dữ liệu lịch sử và ca nghiệm thu. Mỗi giả định nên có người cần xác nhận và quyết định sau khai thác yêu cầu; phần chưa biết vẫn được giữ rõ để tiếp tục xử lý.

Khi trao đổi với người phát triển hoặc người nghiệm thu, chọn một phiếu cụ thể và đi hết chuỗi sự kiện. Ở mỗi bước, cùng kiểm tra trạng thái trước, đầu vào, quy tắc, tác động và bằng chứng sau xử lý. Cách đọc này giúp tìm ra những khoảng trống mà một danh sách trạng thái đơn lẻ chưa thể diễn tả.