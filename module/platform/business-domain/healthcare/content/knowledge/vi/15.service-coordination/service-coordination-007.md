# Chuyển công việc sang đối tác và theo dõi thời hạn bàn giao

> **Trọng tâm bài học:** Mỗi lần chuyển việc phải xác định được công việc nào, đối tác nào, phạm vi và phiên bản nào đã được chấp nhận, ai đang giữ trách nhiệm theo dõi, hạn nào đang chạy và bằng chứng nào cho phép đóng việc. **Nguyên tắc cốt lõi:** Gửi thành công hoặc nhận được phản hồi kỹ thuật chưa đủ để kết luận đối tác đã nhận trách nhiệm thực hiện; phải theo dõi riêng chấp nhận phạm vi, nghiệm thu, quyền và từng lớp nghĩa vụ tài chính.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt gửi gói việc, nhận kỹ thuật, chấp nhận phạm vi, báo hoàn thành và nghiệm thu đầu ra.
- Lập một bản ghi bàn giao có chủ việc nội bộ, đối tác, phiên bản đầu vào, đầu ra và căn cứ cấp quyền.
- Tính hạn hành chính theo lịch làm việc được thỏa thuận, đồng thời giữ dấu vết hạn gốc, thời gian chặn và thay đổi được duyệt.
- Xử lý phản hồi trễ, gửi trùng, phiên bản cũ, hết quyền, hủy việc và phí phát sinh mà không làm mất trách nhiệm theo dõi.
- Đối chiếu công việc đã nghiệm thu với công nợ đối tác và phần thu, phải thu, hoàn của từng bên thanh toán.


Bài thuộc chương **Điều phối dịch vụ**, trong phạm vi vận hành y tế từ lịch, tiếp nhận, lượt, chỉ định, kết quả tới viện phí/bảo hiểm. Nội dung BA nền tảng được học trong `BUSINESS_ANALYSIS`; ở đây tập trung vào những điểm dễ đứt gãy khi công việc đi qua ranh giới tổ chức.

Tất cả cơ sở, đối tác, vai trò, mã, thời gian và số tiền trong bài đều là **giả lập**. Những thời hạn, quyền hạn và quy tắc tài chính dưới đây là chính sách của tình huống học tập, không phải thời hạn pháp lý, cam kết của doanh nghiệp thật hay hướng dẫn xử trí chuyên môn. Không gửi hồ sơ, gọi điện, liên hệ đối tác hoặc thực hiện giao dịch thật. Bài không hướng dẫn chẩn đoán, điều trị hay diễn giải kết quả chuyên môn.

## 1. Đích đến của một lần bàn giao

Một bàn giao tốt trả lời được hai câu hỏi ở mọi thời điểm:

1. **Ai phải hành động tiếp theo, trước lúc nào?**
2. **Nếu người đó chưa hành động, ai bên nội bộ phải phát hiện và xử lý khoảng chờ?**

Có thể giao phần việc thực hiện cho đối tác. Trách nhiệm điều phối đầu cuối của cơ sở chỉ được chuyển cho người nội bộ khác khi việc thay chủ được xác nhận và lưu vết, không biến mất vì đã bấm nút gửi.

## 2. Tách đúng đối tượng trước khi chuyển việc

### 2.1. Một mã bàn giao không thay cho tất cả mã nghiệp vụ

| Đối tượng | Nội dung cần phân biệt | Rủi ro nếu gộp chung |
|---|---|---|
| Hồ sơ người bệnh | Định danh, liên kết hồ sơ đã được kiểm tra | Lấy tên giống nhau làm căn cứ chuyển sai hồ sơ |
| Lịch hẹn | Khung thời gian, địa điểm, trạng thái đặt lịch | Đối tác nhận việc rồi tự tạo thêm lịch trùng |
| Lượt tiếp nhận | Lần phục vụ đã được ghi nhận | Gắn đầu ra của lần này vào lượt khác |
| Chỉ định/yêu cầu dịch vụ | Dòng dịch vụ, phạm vi được phê duyệt và trạng thái hiệu lực | Coi hủy một phần việc là hủy toàn bộ lượt |
| Kết quả/tài liệu đầu ra | Đối tượng nguồn, phiên bản và trạng thái được phép sử dụng | Dùng bản cũ đã bị thay thế làm đầu vào hiện hành |
| Công việc với đối tác | Việc cụ thể cần giao, người nhận, hạn và điều kiện nghiệm thu | Coi đã nhận tệp là đã hoàn thành dịch vụ |
| Chứng từ và phân bổ thanh toán | Khoản thu, phải thu, hoàn và phải trả theo từng bên | Chuyển phí đối tác thành tiền người bệnh phải trả mà chưa có căn cứ |

Ví dụ, một lịch có thể tạo một lượt; lượt có nhiều yêu cầu dịch vụ; một yêu cầu có thể cần nhiều công việc phối hợp. Gửi lại gói dữ liệu không mặc nhiên tạo yêu cầu dịch vụ, lượt hoặc hóa đơn mới.

Nếu phát hiện nghi trùng hồ sơ, phải dừng nhánh bàn giao bị ảnh hưởng để người có thẩm quyền đối chiếu định danh. Không tự hợp nhất hồ sơ, không đổi liên kết bằng suy đoán và không xóa lịch sử các gói đã gửi. Kết quả xác minh được ghi thành một quyết định có người duyệt, liên kết trước/sau và phạm vi ảnh hưởng.

### 2.2. Năm mốc thường bị hiểu nhầm

| Mốc | Bằng chứng tối thiểu trong mô hình học tập | Kết luận được phép rút ra | Điều chưa được kết luận |
|---|---|---|---|
| Đã gửi | Mã lần gửi, bên nhận, phiên bản gói, thời điểm, trạng thái kênh | Bên gửi đã thực hiện một lần chuyển | Bên nhận đã đọc, nhận làm hoặc đồng ý phí |
| Đã nhận kỹ thuật | Biên nhận từ đầu mối/kênh nhận, tham chiếu đúng lần gửi | Gói được phía nhận ghi nhận về mặt truyền nhận | Nội dung đủ, người nhận có quyền, đối tác chấp nhận phạm vi |
| Đã chấp nhận phạm vi | Đại diện đủ thẩm quyền xác nhận việc, phiên bản, đầu ra, hạn và điều kiện | Có cam kết thực hiện trong phạm vi được ghi nhận | Mọi thay đổi sau đó đều được bao gồm miễn phí |
| Đã báo hoàn thành | Đối tác nộp đầu ra có phiên bản, thời điểm và liên kết công việc | Có đầu ra để nội bộ kiểm tra | Đầu ra đã được nội bộ nghiệm thu hoặc được phép công bố |
| Đã nghiệm thu | Người nội bộ đủ quyền ghi nhận đạt/không đạt theo tiêu chí | Có căn cứ đóng phần việc đáp ứng điều kiện | Công nợ đã thanh toán hoặc toàn bộ yêu cầu dịch vụ đã kết thúc |

Trong bài, **chấp nhận phạm vi** là nhận làm đầu vào đã chốt; **nghiệm thu** là nội bộ chấp nhận đầu ra. Hai quyết định này có người thực hiện, mốc thời gian và tiêu chí khác nhau.

## 3. Đóng gói một công việc có thể nhận trách nhiệm

Một lời nhắn “xử lý giúp hồ sơ này” để lại quá nhiều khoảng trống. Gói bàn giao cần đủ thông tin để đối tác quyết định có nhận làm hay không, nhưng chỉ chứa dữ liệu cần cho mục đích đã duyệt.

### 3.1. Trường dữ liệu cần có

| Nhóm | Nội dung cần ghi |
|---|---|
| Nhận diện công việc | Mã công việc ổn định; loại việc; cơ sở gửi; đối tác nhận; mã đối chiếu phía đối tác nếu có |
| Liên kết nghiệp vụ | Mã hồ sơ giả lập, lịch, lượt, yêu cầu dịch vụ liên quan; chỉ liên kết đối tượng thực sự cần |
| Phạm vi | Phần giao, phần loại trừ, số lượng, điều kiện đầu vào, điểm bắt đầu/kết thúc trách nhiệm thực hiện |
| Phiên bản | Phiên bản gói, danh sách tài liệu nguồn và phiên bản, phiên bản danh mục/quy tắc áp dụng |
| Đầu ra | Danh sách sản phẩm bàn giao, định dạng nghiệp vụ, nơi nhận, tiêu chí nghiệm thu, người nghiệm thu |
| Quyền | Mục đích sử dụng, nhóm dữ liệu cho phép, người/vai trò được truy cập, thời điểm hết quyền, căn cứ phê duyệt |
| Thời hạn | Hạn nhận kỹ thuật, hạn chấp nhận phạm vi, hạn nộp đầu ra, hạn kiểm tra nội bộ; múi giờ và lịch tính hạn |
| Chủ thể chịu trách nhiệm | Chủ việc nội bộ, người thay thế, đầu mối thực hiện đối tác, tuyến xử lý khi quá hạn |
| Tài chính | Giá/phạm vi đã duyệt, điều kiện phát sinh, bên chịu chi phí, bằng chứng nghiệm thu cần cho đối soát |
| Dấu vết | Người tạo/duyệt/gửi, mã lần gửi, phản hồi, lý do thay đổi và quyết định xử lý ngoại lệ |

Không đưa mật khẩu, mã truy cập còn hiệu lực hoặc bản sao đầy đủ hồ sơ vào nhật ký chỉ để “dễ tra cứu”. Nhật ký lưu tham chiếu và thông tin cần điều tra; người xem nhật ký không mặc nhiên được xem nội dung tài liệu gốc.

### 3.2. Phạm vi phải có ranh giới kiểm tra được

Ví dụ một nhiệm vụ hành chính có thể quy định:

- **Giao:** đối chiếu hai dòng dịch vụ với bộ chứng từ đã duyệt; lập bảng sai khác; đóng gói đúng các tài liệu được phép đính kèm.
- **Không giao:** sửa định danh người bệnh, thay đổi chỉ định, tạo/diễn giải/sửa nội dung kết quả chuyên môn, tự duyệt quyền truy cập, tự thay người thanh toán.
- **Đầu ra:** một bảng đối chiếu có đủ hai dòng; danh mục tệp và phiên bản; danh sách ngoại lệ chưa được giải quyết.
- **Điều kiện đạt:** đúng công việc và lượt; khớp phiên bản được chấp nhận; không có tệp vượt phạm vi quyền; số lượng và số tiền đối chiếu đúng; ngoại lệ có người nhận xử lý.

Nếu đối tác chỉ nhận được một trong hai dòng, cần phản hồi nhận một phần với danh sách dòng cụ thể. Không dùng một trạng thái “đã nhận” chung để che phần chưa có chủ. Nội bộ quyết định tách công việc con hoặc sửa phạm vi; việc bị loại ra vẫn có người theo dõi.

## 4. Quy trình hai chiều và quyền chuyển trạng thái

### 4.1. Luồng chính

```mermaid
flowchart TD
    A["Chủ việc nội bộ chuẩn bị phạm vi"] --> B{"Đủ quyền, đúng liên kết và phiên bản?"}
    B -- Chưa --> C["Giữ tại nội bộ và giao người bổ sung"]
    C --> B
    B -- Đủ --> D["Phê duyệt rồi gửi gói bàn giao"]
    D --> E["Theo dõi biên nhận kỹ thuật theo từng lần gửi"]
    E --> F{"Đối tác chấp nhận phạm vi hiện hành?"}
    F -- Chưa hoặc có điều kiện --> G["Chủ việc xử lý sai khác và chốt lại"]
    G --> D
    F -- Có bằng chứng --> H["Chốt mốc nhận việc và hạn thực hiện"]
    H --> I["Đối tác thực hiện; nội bộ vẫn giám sát"]
    I --> J["Đối tác nộp đầu ra có phiên bản"]
    J --> K{"Nội bộ nghiệm thu đạt?"}
    K -- Chưa đạt --> L["Ghi sai khác, giao sửa và theo dõi hạn sửa"]
    L --> I
    K -- Đạt --> M["Đóng phần việc; liên kết đối soát và xử lý quyền"]
```

Mũi tên quay lại không có nghĩa được xóa lần gửi cũ hoặc tự đặt lại toàn bộ đồng hồ. Mỗi lần sửa gói có phiên bản và quan hệ thay thế; hạn thay đổi phải theo quy tắc riêng ở phần 6.

### 4.2. Ba nhóm trạng thái cần tách

**Trạng thái công việc** có thể gồm: nháp, sẵn sàng gửi, chờ chấp nhận, đã chấp nhận, đang thực hiện, chờ nghiệm thu, cần sửa, hoàn tất, bị từ chối hoặc đã hủy. Đây là mô hình học tập, không phải bộ mã chuẩn bắt buộc.

**Trạng thái lần truyền nhận** gồm: chờ gửi, đã gửi, nhận kỹ thuật, lỗi hoặc chưa rõ kết quả. Một công việc có thể có nhiều lần gửi. Lỗi lần gửi thứ hai không xóa bằng chứng lần gửi thứ nhất.

**Trạng thái đối soát/thanh toán** được quản lý riêng: chưa đủ chứng từ, chờ xác nhận, có tranh chấp, đủ điều kiện ghi nhận phải trả, đã thanh toán. Hoàn tất công việc không tự biến thành đã thanh toán.

Có thể gắn cờ **bị chặn** kèm lý do và người xử lý lên công việc đang thực hiện. Cờ bị chặn không đồng nghĩa đồng hồ SLA đã được tạm dừng. Muốn dừng đồng hồ cần một quyết định đủ quyền theo thỏa thuận.

### 4.3. Những chuyển trạng thái cần bằng chứng

- Từ chờ chấp nhận sang đã chấp nhận: xác nhận của đại diện đối tác đúng phạm vi thẩm quyền, tham chiếu đúng phiên bản gói hiện hành và các điều kiện còn hiệu lực.
- Từ đã chấp nhận sang đang thực hiện: có người thực hiện/đầu mối chịu trách nhiệm và thời điểm bắt đầu được ghi nhận.
- Từ chờ nghiệm thu sang hoàn tất: người nội bộ đủ quyền kiểm tra bộ đầu ra theo tiêu chí đã chốt, ghi kết luận và ngoại lệ được chấp nhận nếu có.
- Từ yêu cầu hủy sang đã hủy: có kết quả xác nhận dừng theo quy tắc, xử lý đầu ra đang đi đường, quyền truy cập và nghĩa vụ tài chính còn lại. Gửi yêu cầu hủy chưa đủ để coi đối tác đã ngừng làm.
- Khi chuyển chủ nội bộ: người mới xác nhận nhận trách nhiệm; thời gian chờ, hạn và các ngoại lệ không bị mất trong lần đổi chủ.

Nguồn tham khảo về cách tách hoạt động cần thực hiện, trạng thái công việc và đối tượng nghiệp vụ mà công việc phục vụ là [HL7 FHIR R4: Task](https://hl7.org/fhir/R4/task.html). Bài này vận dụng ở mức phân tích nghiệp vụ, không yêu cầu ánh xạ các nhãn minh họa thành mã FHIR hay coi `Task` là thay thế cho mọi đối tượng lịch, lượt, yêu cầu và kết quả.

## 5. Ai giữ việc trong khoảng chờ?

| Vai trò giả lập | Trách nhiệm trong bàn giao | Không được tự quyết |
|---|---|---|
| Chủ việc nội bộ | Theo dõi đầu cuối, xử lý phần chưa có người nhận, cập nhật bước kế tiếp và báo nguy cơ trễ | Tự cấp quyền vượt phạm vi hoặc chấp thuận mọi phí phát sinh |
| Người thay thế nội bộ | Nhận ca/bàn giao trách nhiệm khi được xác nhận, tiếp tục theo dõi các hạn đang chạy | Tạo hạn mới chỉ vì vừa nhận ca |
| Đầu mối đối tác | Xác nhận phạm vi, giao người thực hiện, phản hồi tiến độ, nộp đầu ra và báo trở ngại | Tự mở rộng phạm vi sử dụng dữ liệu hoặc chuyển cho đối tác phụ |
| Người quản lý quyền/dữ liệu | Kiểm tra và phê duyệt quyền đúng mục đích; xử lý thu hồi, hết hạn và sai đối tượng | Sửa nội dung chuyên môn để giải quyết lỗi giao nhận |
| Người nghiệm thu nội bộ | Đánh giá đầu ra theo tiêu chí và phiên bản đã chốt | Dùng nghiệm thu hành chính để thay kết luận chuyên môn |
| Người duyệt chi/đối soát | Xác nhận nghĩa vụ với đối tác, phí hủy/phát sinh và phân bổ trách nhiệm tài chính | Đẩy chi phí sang người bệnh hoặc bảo hiểm khi chưa có căn cứ |
| Người quản lý điều phối | Quyết định ưu tiên, nguồn lực dự phòng, chuyển đối tác trong thẩm quyền | Tự coi im lặng là đồng ý nhận việc |

Một người có thể giữ nhiều vai trò trong mô phỏng nhỏ, nhưng hệ thống vẫn phải lưu họ đang quyết định với tư cách nào. Những quyết định cần kiểm soát độc lập theo chính sách không được bỏ qua vì ít nhân sự.

### Bảng điều hành tối thiểu khi chờ

Mỗi công việc đang mở hiển thị:

- Chủ việc hiện tại và người thay thế.
- Đối tác, phiên bản đang có hiệu lực, mốc chấp nhận gần nhất hợp lệ.
- Bước tiếp theo, người phải thực hiện, hạn hành động và thời điểm kiểm tra tiếp theo.
- Hạn gốc, hạn điều chỉnh đã duyệt, thời gian còn lại hoặc đã quá hạn.
- Cờ chặn, nguyên nhân, người gỡ chặn, quyết định có/không tính thời gian chặn vào SLA.
- Tình trạng quyền truy cập, tranh chấp phí và kết quả đối soát liên quan.

Nếu đối tác chưa chấp nhận, dòng việc vẫn nằm trong hàng đợi theo dõi của chủ việc nội bộ. Một hộp thư chung không thay cho người chịu trách nhiệm. Nhắc việc tự động trong hệ thống học tập chỉ hỗ trợ phát hiện; không thay cho hành động xử lý và không được coi đã liên hệ thật.

## 6. Thiết kế SLA hành chính có thể tính lại

### 6.1. Chốt ý nghĩa từng đồng hồ

SLA trong bài là thỏa thuận mức phục vụ hành chính của tình huống giả lập. Nó không xác định mức độ khẩn cấp chuyên môn và không cho phép trì hoãn hành động chuyên môn. Trường hợp có dấu hiệu vượt phạm vi hành chính phải được chuyển đúng vai trò theo quy trình của cơ sở, thay vì tự quyết dựa vào đồng hồ trong bài.

| Đồng hồ | Điểm bắt đầu minh họa | Điểm kết thúc minh họa | Không được dùng thay thế |
|---|---|---|---|
| Nhận kỹ thuật | Một lần gửi được ghi nhận | Biên nhận đúng lần gửi và phiên bản | Phản hồi cho một gói khác |
| Chấp nhận phạm vi | Nhận kỹ thuật đầu tiên theo quy tắc đã chốt | Xác nhận hợp lệ cho phạm vi hiện hành | Tin “đã nhận tệp” hoặc xác nhận có điều kiện chưa giải quyết |
| Thực hiện hành chính | Chấp nhận phạm vi hợp lệ | Nộp đầu ra hợp lệ để kiểm tra | Một ghi chú tiến độ hoặc tệp sai phiên bản |
| Nghiệm thu nội bộ | Nhận đủ đầu ra hợp lệ | Có kết luận nghiệm thu hoặc yêu cầu sửa | Im lặng sau khi đối tác gửi |
| Khắc phục | Gửi yêu cầu sửa đã được xác nhận theo quy tắc | Đầu ra sửa được nộp đúng phạm vi | Tự xóa lần nộp lỗi và coi như chưa từng trễ |

“Đầu ra hợp lệ để kiểm tra” chỉ có nghĩa vượt qua điều kiện tiếp nhận hành chính: đúng mã, đủ thành phần bắt buộc, đúng phiên bản và truy cập được trong phạm vi quyền. Việc đạt tiêu chí nội dung được kết luận ở bước nghiệm thu. Thỏa thuận phải nói rõ đầu ra bị từ chối vì lỗi tiếp nhận hoặc vì không đạt nghiệm thu ảnh hưởng đến đồng hồ nào.

### 6.2. Lịch tính hạn là dữ liệu nghiệp vụ

Phải ghi rõ:

- Múi giờ; giờ làm việc từng ngày; ngày nghỉ; lịch riêng của từng đối tác.
- Hạn tính theo phút liên tục hay phút làm việc; không trộn hai loại.
- Độ chính xác và cách xử lý mốc đúng giờ đóng/mở ca.
- Sự kiện nào đủ điều kiện tạm dừng, ai duyệt, bắt đầu/kết thúc lúc nào.
- Sửa phạm vi có được đặt lại đồng hồ không; ai được duyệt; hạn tổng thể liên quan có còn khả thi không.
- Cách xử lý phản hồi ghi nhận muộn và bằng chứng thời điểm xảy ra thực tế.

Một cách biểu diễn ở mức nghiệp vụ:

```text
hạn_gốc = cộng_thời_gian_làm_việc(mốc_bắt_đầu, thời_lượng_cam_kết, lịch_đã_chốt)
thời_gian_tạm_dừng_được_tính = tổng phần giao với giờ làm việc của các khoảng đã duyệt
hạn_điều_chỉnh = cộng_thời_gian_làm_việc(hạn_gốc, thời_gian_tạm_dừng_được_tính, lịch_đã_chốt)
```

Công thức minh họa áp dụng khi chính sách cho phép cộng thời gian tạm dừng vào hạn. Các khoảng chồng lấn chỉ được tính một lần; phần nghỉ trưa/ngày nghỉ không được cộng thêm lần nữa. Nếu có thay đổi phạm vi hoặc lịch áp dụng, lưu một bản điều chỉnh riêng có căn cứ thay vì âm thầm sửa dữ liệu lịch cũ.

Giữ tối thiểu `hạn gốc`, `hạn điều chỉnh`, `người duyệt`, `lý do`, `thời điểm quyết định`, `khoảng thời gian được loại trừ`. Nếu đã vượt hạn trước khi được điều chỉnh, vẫn giữ sự kiện vượt hạn để báo cáo đúng lịch sử; quyết định gia hạn không xóa sự kiện cũ.

### 6.3. Cảnh báo cần gắn với hành động

Ví dụ chính sách mô phỏng:

| Điều kiện | Việc nội bộ phải làm |
|---|---|
| Sắp hết hạn nhận kỹ thuật nhưng chưa có biên nhận | Kiểm tra trạng thái lần gửi; xác minh chưa rõ trước khi gửi lại |
| Còn 15 phút làm việc tới hạn chấp nhận | Chủ việc rà ngoại lệ và đầu mối nhận; ghi bước xử lý tiếp theo |
| Quá hạn chấp nhận | Chuyển cấp quản lý điều phối, quyết định chờ có kiểm soát hoặc rút/chuyển việc |
| Còn 60 phút làm việc tới hạn nộp đầu ra | Đánh giá nguy cơ không đáp ứng hạn tổng thể, không chỉ gửi thêm lời nhắc |
| Quá hạn nộp đầu ra hoặc quyền hết hạn | Ghi nhận sự kiện, giao người xử lý, rà tác động đến công việc liên quan |

Không tự chuyển đối tác khi công việc cũ còn đang được thực hiện mà chưa kiểm soát việc dừng. Cần ngăn hai đối tác cùng làm một phạm vi, cùng sử dụng dữ liệu và cùng xuất chứng từ tính phí.

## 7. Sản phẩm mẫu: một gói đối chiếu hành chính được bàn giao đầu-cuối

### 7.1. Dữ kiện và chính sách mô phỏng

Cơ sở **Điểm Tiếp nhận Mô Phỏng** giao cho **Đối tác Dữ liệu Minh Họa** đối chiếu bộ chứng từ và danh mục tài liệu của hai dòng dịch vụ. Đối tác không được tạo, sửa hoặc diễn giải kết quả chuyên môn.

| Dữ kiện | Giá trị giả lập |
|---|---|
| Công việc / chủ nội bộ | `CV-007` / Điều phối viên Nội bộ A |
| Hồ sơ / lịch / lượt | `HS-041` / `LH-018` / `LT-026`; đây là ba đối tượng riêng |
| Yêu cầu dịch vụ | `YC-061`, gồm dòng `DV-A` và `DV-B` |
| Nguồn tài liệu liên quan | `KQ-044`; chỉ dùng tham chiếu và phiên bản đã được phê duyệt cho mục đích này |
| Gói ban đầu | `BG-007/v1`, tham chiếu `KQ-044/v1` |
| Gói thay thế | `BG-007/v2`, tham chiếu `KQ-044/v2`; quan hệ thay thế được giữ |
| Đầu ra | Bảng đối chiếu đủ hai dòng, danh mục tài liệu đúng phiên bản, danh sách ngoại lệ |
| Phí đối tác đã duyệt | 300.000 đồng cho toàn bộ phạm vi; cơ sở chịu khoản chi này |
| Phần người bệnh / bảo hiểm | 200.000 / 400.000 đồng theo bảng phân bổ giả lập đã duyệt; không coi đây là quyết định bảo hiểm thực tế |
| Trạng thái thu ban đầu | Đã thu người bệnh 200.000; còn phải thu bảo hiểm 400.000; chưa nhận tiền bảo hiểm |

Lịch mô phỏng có hai ngày làm việc liên tiếp **D1, D2**, mỗi ngày **08:00–12:00 và 13:00–17:00**, múi giờ UTC+07:00, không có ngày nghỉ xen giữa. Các khoảng thời gian được tính liên tục đến mốc kết thúc, không làm tròn thêm một phút ở ranh giới ca.

Quy tắc riêng của ca:

1. Nhận kỹ thuật: tối đa 10 phút liên tục sau mỗi lần gửi.
2. Chấp nhận phạm vi: tối đa 60 phút làm việc tính từ lần nhận kỹ thuật đầu tiên của công việc. Gửi bản sửa để khắc phục lỗi phiên bản không tự đặt lại hạn này.
3. Nộp đầu ra hợp lệ: tối đa 4 giờ làm việc từ khi chấp nhận phạm vi hiện hành.
4. Nghiệm thu nội bộ: tối đa 30 phút làm việc từ khi nhận đủ đầu ra hợp lệ.
5. Chỉ thời gian chặn được người quản lý điều phối duyệt mới được loại trừ khỏi đồng hồ thực hiện. Cờ chặn chưa duyệt vẫn tính thời gian.
6. Mục tiêu điều phối đầu cuối: có kết luận nghiệm thu trước **D2 09:00**. Gia hạn đối tác không tự gia hạn mục tiêu đầu cuối này.
7. Đối tác chỉ được dùng gói hiện hành, đúng người nhận và mục đích. Thay đổi tài liệu nguồn phải qua người quản lý tài liệu có thẩm quyền; điều phối viên không sửa nguồn để làm khớp chứng từ.

### 7.2. Nhật ký diễn biến

| Mốc giả lập | Sự kiện và bằng chứng | Trạng thái/trách nhiệm |
|---|---|---|
| D1 11:30 | Nội bộ gửi `BG-007/v1`, lần gửi `G-01` | Chờ nhận kỹ thuật; Nội bộ A theo dõi |
| D1 11:35 | Nhận biên nhận kỹ thuật cho `G-01`, đúng `v1` | Đã nhận kỹ thuật, vẫn chưa chấp nhận phạm vi |
| D1 11:45 | Chủ nguồn phát hành `KQ-044/v2`, thay thế `v1` | Nội bộ phải rà ảnh hưởng và ngăn dùng bản đã bị thay thế |
| D1 11:50 | Đối tác phản hồi cần bản hiện hành, chưa nhận làm `v1` | Chờ xử lý phiên bản; không ghi đã chấp nhận |
| D1 13:05 | Có phê duyệt phạm vi tài liệu; nội bộ gửi `BG-007/v2`, lần gửi `G-02` | Giữ `v1` trong lịch sử, đánh dấu không dùng cho thực hiện |
| D1 13:08 | Nhận kỹ thuật `G-02`, đúng `v2` | Chờ chấp nhận `v2`; hạn chấp nhận ban đầu không đổi |
| D1 13:20 | Đại diện đối tác xác nhận đủ hai dòng, `v2`, đầu ra và phí đã duyệt | Chấp nhận phạm vi; bắt đầu đồng hồ 4 giờ làm việc |
| D1 14:10 | Quyền truy cập hết hiệu lực; đối tác báo bị chặn | Ngừng truy cập ngoài quyền; Nội bộ A giao xử lý quyền, đồng hồ chưa tự dừng |
| D1 14:15 | Quản lý duyệt tạm dừng từ 14:15 vì chờ cấp lại quyền phù hợp | Bắt đầu khoảng tạm dừng được tính vào điều chỉnh |
| D1 14:45 | Quyền mới được phê duyệt, kiểm tra hợp lệ và khôi phục công việc | Kết thúc khoảng tạm dừng 30 phút; ghi lại căn cứ quyền mới |
| D2 08:40 | Đối tác nộp bộ đầu ra `BT-007/v1`, qua kiểm tra tiếp nhận hành chính | Chờ nghiệm thu; Nội bộ A tiếp tục giữ việc |
| D2 08:55 | Người nghiệm thu xác nhận đủ hai dòng, đúng nguồn `KQ-044/v2`, không có tệp vượt quyền | Hoàn tất phần việc; chuyển bằng chứng cho đối soát |

`BG-007/v2` là phiên bản gói đầu vào. `BT-007/v1` là phiên bản đầu tiên của bộ đầu ra hành chính, còn `KQ-044/v2` là phiên bản của tài liệu nguồn. Ba số phiên bản không cần giống nhau; quan hệ tham chiếu giữa chúng phải rõ.

### 7.3. Tính hạn và đánh giá

**Nhận kỹ thuật:**

- `G-01`: hạn D1 11:40, thực nhận 11:35, đạt.
- `G-02`: hạn D1 13:15, thực nhận 13:08, đạt.

**Chấp nhận phạm vi:** bắt đầu D1 11:35. Đến 12:00 có 25 phút làm việc; còn 35 phút sau giờ nghỉ trưa. Hạn là **D1 13:35**. Đối tác chấp nhận `v2` lúc 13:20 nên đạt. Phản hồi 11:50 không phải chấp nhận; lần nhận kỹ thuật 13:08 không làm hạn dịch sang 14:08.

**Nộp đầu ra:** từ D1 13:20 đến 17:00 có 3 giờ 40 phút; còn 20 phút vào D2. Hạn gốc là **D2 08:20**. Khoảng 14:15–14:45 được duyệt là 30 phút làm việc; hạn điều chỉnh thành **D2 08:50**. Khoảng 14:10–14:15 vẫn tính vào đồng hồ vì không có quyết định loại trừ. Nộp đủ đầu ra lúc D2 08:40 đáp ứng hạn điều chỉnh, nhưng báo cáo vẫn hiển thị cả hạn gốc 08:20 và quyết định điều chỉnh.

**Nghiệm thu:** nhận đủ đầu ra D2 08:40, hạn nội bộ **D2 09:10**. Nghiệm thu 08:55 đáp ứng đồng hồ nội bộ và mục tiêu đầu cuối trước 09:00. Nếu nội bộ chờ tới 09:05, đồng hồ nghiệm thu riêng vẫn đạt nhưng mục tiêu đầu cuối không đạt. Cần theo dõi đồng thời hai lớp hạn, không kết luận toàn luồng tốt chỉ từ SLA của đối tác.

### 7.4. Tiêu chí nghiệm thu hành chính cho `CV-007`

- Đầu ra liên kết đúng `CV-007`, `YC-061`, `LT-026`; không suy luận bằng tên tệp.
- Có đủ `DV-A`, `DV-B` với số lượng đúng phạm vi được chấp nhận.
- Bộ đầu ra dùng `BG-007/v2` và tham chiếu nguồn `KQ-044/v2`; không đính kèm bản nguồn đã bị thay thế như bản hiện hành.
- Danh mục tài liệu và quyền sử dụng còn phù hợp tại thời điểm nhận/nghiệm thu; tài liệu không được phép phải được xử lý trước khi chấp nhận.
- Có bảng sai khác hoặc xác nhận không có sai khác; mọi ngoại lệ có người quyết định.
- Không phát sinh dòng dịch vụ, lịch, lượt hay khoản thu mới chỉ do gửi lại hoặc đóng gói lại.
- Bằng chứng chấp nhận phạm vi, tạm dừng/khôi phục, nộp đầu ra và nghiệm thu tra được theo cùng mã công việc.

Một bộ đủ tệp nhưng tham chiếu `KQ-044/v1` không đạt. Điều phối viên yêu cầu sửa gói hành chính và xác minh phạm vi ảnh hưởng; không tự sửa nội dung nguồn hoặc coi nghiệm thu hành chính là xác nhận tính đúng đắn chuyên môn của kết quả.

### 7.5. Bộ đầu ra bàn giao cho người vận hành và kiểm thử

Bảng dưới là bản kiểm soát tổng hợp của ca, không phải một tệp mở chung cho mọi vai trò. Các chứng cứ được liên kết bằng mã; người tra cứu chỉ mở phần mình có quyền. Bảng diễn biến ở mục 7.2, bảng hạn ở 7.3 và bản kiểm soát này tạo thành bộ sản phẩm đầu-cuối; không cần sao chép nội dung kết quả chuyên môn vào sổ điều phối.

| Hạng mục cần bàn giao | Giá trị kết luận tại D2 08:55 | Chứng cứ hoặc việc tiếp theo |
|---|---|---|
| Định danh và phạm vi | Một công việc `CV-007`, liên kết `HS-041/LH-018/LT-026`, yêu cầu `YC-061`, đủ `DV-A/DV-B` | Bản xác nhận phạm vi của đại diện đối tác lúc D1 13:20 |
| Chủ trách nhiệm | Điều phối viên Nội bộ A giữ điều phối đầu-cuối; đối tác chịu phần thực hiện đã nhận | Không xóa chủ nội bộ sau G-01/G-02; thay chủ cần xác nhận riêng |
| Đầu vào hiện hành | `BG-007/v2` tham chiếu `KQ-044/v2` | Giữ quan hệ thay thế từ v1; phản hồi của v1 không xác nhận cho v2 |
| Đầu ra được nghiệm thu | `BT-007/v1`: đủ hai dòng, đúng danh mục và phiên bản, không còn sai khác hành chính chưa được xử lý | Kết luận của người nghiệm thu đủ quyền D2 08:55; không kết luận tính đúng đắn chuyên môn |
| Nhận kỹ thuật và chấp nhận | G-01 nhận D1 11:35; G-02 nhận D1 13:08; chấp nhận v2 D1 13:20 | Hạn kỹ thuật 11:40/13:15; hạn chấp nhận 13:35; cả ba mốc đều đạt |
| Nộp đầu ra | Nộp hợp lệ D2 08:40; đạt hạn điều chỉnh 08:50 | Hạn gốc 08:20 và phê duyệt tạm dừng 14:15–14:45 D1 vẫn được hiển thị |
| Nghiệm thu và mục tiêu đầu-cuối | Nghiệm thu 08:55, đạt hạn nội bộ 09:10 và mục tiêu trước 09:00 | Hai kết luận đạt riêng, không lấy kết quả một đồng hồ thay đồng hồ khác |
| Quyền sau đóng phần thực hiện | Quyền phục vụ giai đoạn thực hiện cần được rà lại theo mục đích và chính sách lưu giữ | Người quản lý quyền nhận việc chặn/thu hẹp truy cập không còn cần; giữ đầu mối và bằng chứng xử lý bản đã nhận |
| Nghĩa vụ thu dịch vụ | Phí 600.000 = NB 200.000 + BH 400.000; NB đã trả 200.000, BH đã trả 0, còn phải thu BH 400.000 | Viện phí theo dõi công nợ; nghiệm thu hành chính không tạo khoản thu mới |
| Nghĩa vụ chi đối tác | Đủ căn cứ đối soát 300.000 sau nghiệm thu; chưa có bằng chứng đã thanh toán đối tác | Người duyệt chi/đối soát xử lý; đề nghị thêm 80.000 chưa được duyệt không nhập vào nghĩa vụ đã chốt |

**Vì sao thiết kế bộ sản phẩm như vậy?**

1. **Một mã việc, nhiều lần gửi:** G-01 và G-02 chỉ là dấu vết chuyển gói; giữ `CV-007` ngăn việc đổi phiên bản bị đếm thành hai dịch vụ hoặc hai khoản phải trả 300.000.
2. **Ba chuỗi phiên bản riêng:** v2 của gói đầu vào có thể tạo v1 của đầu ra; bắt số phiên bản bằng nhau sẽ làm người nghiệm thu từ chối nhầm hoặc chấp nhận nhầm tài liệu. Quan hệ tham chiếu mới là điều cần kiểm tra.
3. **Bảo toàn hạn gốc và phần điều chỉnh có quyền:** tách cờ chặn lúc 14:10 khỏi quyết định tạm dừng lúc 14:15 giữ đúng 5 phút vẫn phải tính; chỉ lưu hạn 08:50 sẽ che mất lý do thay đổi hạn 08:20.
4. **Đóng phần thực hiện, không đóng mọi nghĩa vụ:** bảng giữ riêng công nợ BH 400.000, nghĩa vụ đối tác 300.000, đề nghị 80.000 và việc rà quyền. Nhờ đó nghiệm thu 08:55 không bị hiểu thành đã thu đủ, đã chi hoặc đã thu hồi mọi bản sao.

### 7.6. Bộ kiểm chứng hành vi của sản phẩm mẫu

| Mã | Given — dữ kiện có sẵn | When — sự kiện cần kiểm chứng | Then — kết quả phải quan sát được |
|---|---|---|---|
| KT-01 | BG-007/v2 là gói hiện hành; chưa có chấp nhận v2 | Có thêm biên nhận kỹ thuật cho G-01/v1 | Chỉ bổ sung lịch sử v1; không bắt đầu đồng hồ thực hiện, không xóa chủ nội bộ |
| KT-02 | G-01 đã nhận D1 11:35; G-02 nhận D1 13:08 do sửa phiên bản | Tính lại hạn chấp nhận | Vẫn là D1 13:35; không đẩy thành 14:08; lưu quy tắc lịch UTC+07:00 |
| KT-03 | Đã chấp nhận D1 13:20; chặn 14:10; chỉ duyệt dừng từ 14:15 đến 14:45 | Đối chiếu đầu ra hợp lệ D2 08:40 | Hạn gốc 08:20, điều chỉnh 08:50; đạt hạn điều chỉnh; giữ toàn bộ mốc và căn cứ 30 phút |
| KT-04 | Bộ đầu ra đủ tệp nhưng tham chiếu KQ-044/v1 đã bị thay thế | Người nghiệm thu kiểm tra | Không nghiệm thu đạt; giữ chủ xử lý sai khác và bằng chứng phiên bản, không tự sửa nguồn |
| KT-05 | BT-007/v1 đã nghiệm thu đúng phạm vi, chưa có chứng từ trả đối tác | Chạy đối soát các khoản thu/chi | NB đã thu 200.000, BH phải thu 400.000, đối tác đủ căn cứ 300.000 nhưng chưa ghi đã chi; 80.000 chỉ là đề nghị |

**Nhánh biên độc lập:** nếu quyết định tạm dừng chưa được duyệt, hạn nộp vẫn là D2 08:20. Nộp 08:40 trễ 20 phút làm việc dù nghiệm thu 08:55 vẫn đạt mục tiêu đầu-cuối; phải ghi cả hai kết luận, không sửa lịch sử để báo toàn bộ đạt. Các nhánh hủy ở mục 9.3 được đối soát riêng, không cộng vào ca thành công trên.

## 8. Kiểm soát phiên bản, quyền và phản hồi không theo thứ tự

### 8.1. Gửi trùng và chưa rõ kết quả

Nếu `G-02` không hiện biên nhận, không tạo `CV-008` để “cho chắc”. Chủ việc tra cứu theo mã công việc và mã lần gửi qua kênh được duyệt, xác định bên nhận đã có gói hay chưa. Nếu cần gửi lại, tạo lần gửi mới nhưng giữ quan hệ với cùng `CV-007` và `BG-007/v2`.

Đối tác phải có quy tắc nhận diện cùng một ý định nghiệp vụ để tránh làm hai lần. Nếu thực sự muốn giao thêm phạm vi, cần quyết định thay đổi rõ ràng; không tận dụng thao tác gửi lại để giao thêm việc.

### 8.2. Phản hồi cũ đến sau phản hồi mới

Một xác nhận cho `BG-007/v1` đến sau khi `v2` đã được chấp nhận vẫn là bằng chứng cho `v1`, không được áp lên `v2`. Lưu phản hồi, đánh dấu không làm chuyển trạng thái hiện hành và giao chủ việc xử lý nếu cho thấy đối tác còn đang dùng bản cũ.

Nếu đối tác đã làm trên `v1`, phải xác định phần đầu ra bị ảnh hưởng, giữ cách ly phần chưa đủ điều kiện sử dụng và yêu cầu xác nhận dừng/thay thế. Việc giữ lịch sử không đồng nghĩa tiếp tục cho mọi người truy cập bản cũ.

### 8.3. Hết quyền, thu hồi quyền và sai người nhận

- Có hợp đồng hoặc đã chấp nhận công việc không mặc nhiên có quyền truy cập toàn bộ hồ sơ.
- Mỗi thay đổi nhóm dữ liệu, người nhận hoặc mục đích cần được đánh giá lại theo chính sách.
- Hết quyền: dừng truy cập bị cấm; không dùng tài khoản của người khác, không gửi bản sao qua kênh cá nhân để né kiểm soát.
- Thu hồi: chặn truy cập tiếp theo trong khả năng hệ thống, ghi thời điểm; xác minh với đầu mối được phép về các bản sao đã nhận và xử lý theo quy định áp dụng. Không tuyên bố thu hồi đường dẫn đã bảo đảm xóa mọi bản tải xuống.
- Sai người nhận: dừng chuyển tiếp, ghi sự cố, hạn chế truy cập trong phạm vi thẩm quyền và chuyển người phụ trách bảo vệ dữ liệu xử lý. Không gửi thêm toàn bộ hồ sơ để giải thích sai sót.

Các thao tác này cần bằng chứng riêng với quyết định tạm dừng đồng hồ. Không cộng tự động toàn bộ thời gian mất quyền vào phần loại trừ SLA.

### 8.4. Thay đổi phạm vi hoặc chuyển sang đối tác khác

Lập một yêu cầu thay đổi nêu phần thêm/bớt, phiên bản mới, ảnh hưởng đầu ra, quyền, hạn, chi phí và người duyệt. Trong thời gian chờ, nêu rõ phần nào được tiếp tục, phần nào phải dừng; không để đối tác tự đoán.

Khi chuyển đối tác, cần xác nhận trạng thái dừng/không tiếp tục của bên cũ, đầu ra dở dang, quyền còn hiệu lực và phí có căn cứ. Công việc mới liên kết công việc cũ, giữ cả hai lịch sử; đối tác mới xác nhận nhận phạm vi của mình. Một dòng “đã chuyển” không đủ để xóa phần nghĩa vụ đang tranh chấp.

## 9. Chi phí và đối soát không đi chung một trạng thái

### 9.1. Ba lớp tiền của ca chính

Đơn vị: đồng giả lập.

| Lớp đối chiếu | Số liệu ca chính | Cách hiểu |
|---|---|---|
| Giá dịch vụ và phân bổ | 600.000 = người bệnh 200.000 + bảo hiểm 400.000 | Bảng phân bổ đã duyệt trong bài; cần kiểm tra hiệu lực khi áp dụng |
| Thu và phải thu | Đã thu 200.000; còn phải thu 400.000 | Không được ghi đã thu đủ 600.000 khi bảo hiểm chưa chuyển tiền |
| Nghĩa vụ với đối tác | 300.000 sau nghiệm thu đủ điều kiện | Khoản phải trả của cơ sở, độc lập với khoản phải thu bảo hiểm |

Phí đối tác 300.000 là một khoản chi của cơ sở theo giả định. Không cộng thêm vào 600.000 thành tiền người bệnh/bảo hiểm phải thanh toán. Bảng này chưa đủ dữ liệu để kết luận lợi nhuận vì còn các chi phí khác.

Đối soát đối tác cần liên kết tối thiểu: công việc, phạm vi/phiên bản đã chấp nhận, đơn giá đã duyệt, đầu ra nghiệm thu, dòng chứng từ yêu cầu thanh toán và các điều chỉnh. Nếu một chứng từ bao nhiều công việc, kiểm tra từng dòng; không duyệt toàn bộ chỉ vì có một công việc đã xong.

### 9.2. Phí phát sinh được đề nghị không phải khoản đã được duyệt

Giả sử đối tác đề nghị thêm **80.000 đồng** vì xử lý lại gói. Chủ việc cần ghi nhận là đề nghị, không sửa ngay phí từ 300.000 thành 380.000. Người duyệt chi kiểm tra:

1. Phần xử lý lại do thay đổi phạm vi được yêu cầu hay do lỗi thuộc trách nhiệm ai?
2. Điều kiện tính phí đã được thỏa thuận chưa, ai có quyền duyệt?
3. Có bằng chứng tránh tính trùng lần gửi và cùng một sản phẩm không?
4. Nếu được duyệt, cơ sở hay bên nào chịu; có cần sửa phân bổ thanh toán không?

Trong ca chính không có phê duyệt thêm phí, nên căn cứ phải trả vẫn là **300.000 đồng** sau nghiệm thu; đề nghị 80.000 tiếp tục được theo dõi ở trạng thái chưa được duyệt. Việc chấp nhận kỹ thuật một gói mới không phải chấp nhận phí.

### 9.3. Nhánh hủy độc lập sau khi đã thu

Nhánh sau **thay thế ca chính kể từ thời điểm hủy**, không cộng thêm vào kết quả của ca chính:

- Công việc bị yêu cầu hủy D1 14:00, trước khi có đầu ra nghiệm thu.
- Theo quy tắc giả lập được người đủ quyền xác nhận, toàn bộ giá dịch vụ 600.000 được hủy; người bệnh được hoàn đủ khoản đã thu 200.000; phần phải thu bảo hiểm 400.000 được đảo giảm.
- Hợp đồng giả lập với đối tác cho phép phí hủy **100.000**, đã được người duyệt chi chấp thuận; cơ sở chịu phí này. Khoản 300.000 cho hoàn thành toàn bộ không còn là căn cứ phải trả trong nhánh hủy.

Khi đã có bằng chứng hoàn và ghi nhận điều chỉnh:

```text
Giá dịch vụ thuần:                 600.000 - 600.000 = 0
Tiền người bệnh đã thu trừ hoàn:   200.000 - 200.000 = 0
Phải thu bảo hiểm còn lại:         400.000 - 400.000 = 0
Phải trả đối tác theo nhánh hủy:   100.000
Bên chịu phí hủy:                 Cơ sở
```

Nếu mới lập yêu cầu hoàn, trạng thái là **chờ hoàn**, chưa được nói tiền đã hoàn. Nếu đối tác nộp đầu ra sau yêu cầu hủy, ghi nhận là đầu ra đến muộn để xử lý, không tự nghiệm thu và tính thêm 300.000. Cần đối chiếu thời điểm thực hiện, xác nhận dừng và điều kiện hợp đồng giả lập để tránh thanh toán hai lần.

Hủy công việc phối hợp cũng không tự hủy mọi đối tượng liên quan. Lịch, lượt, yêu cầu dịch vụ, công việc con và chứng từ có quy tắc chuyển trạng thái riêng; chủ việc kiểm tra từng liên kết và ghi rõ cái nào thay đổi, cái nào vẫn giữ nguyên.

## 10. Nhật ký đủ để dựng lại quyết định

Mỗi sự kiện quan trọng nên có: mã sự kiện; mã công việc; đối tượng và phiên bản liên quan; thời điểm xảy ra; thời điểm hệ thống ghi nhận; người/vai trò; hành động; kết quả; lý do; tham chiếu bằng chứng; người duyệt nếu cần.

Phân biệt:

- **Lịch sử công việc:** đã gửi, chấp nhận phạm vi, bị chặn, nộp đầu ra, nghiệm thu, hủy.
- **Nguồn gốc/phiên bản:** bộ đầu ra được tạo từ tài liệu nào, phiên bản nào, do ai tạo/sửa, thay thế bộ nào.
- **Nhật ký truy cập và bảo mật:** ai được phép, ai đã truy cập hoặc bị từ chối, lúc nào, trên tài liệu nào, theo mục đích nào.
- **Lịch sử tài chính:** đề nghị phí, phê duyệt, nghiệm thu làm căn cứ, điều chỉnh phải thu/phải trả, bằng chứng hoàn/thanh toán.

Có thể liên kết các loại nhật ký bằng mã công việc nhưng không gộp mọi nội dung nhạy cảm vào một màn hình ai cũng xem được. Ghi bổ sung/đính chính có truy vết khi sai dữ liệu, không xóa bằng chứng cũ để làm đẹp thời gian xử lý.

Hai tài liệu tham khảo phân biệt nguồn gốc phiên bản và sự kiện truy cập là [HL7 FHIR R4: Provenance](https://hl7.org/fhir/R4/provenance.html) và [HL7 FHIR R4: AuditEvent](https://hl7.org/fhir/R4/auditevent.html). Chúng cung cấp khái niệm tham khảo; không tự thiết lập chính sách cấp quyền, lịch lưu giữ, hợp đồng đối tác hoặc nghĩa vụ pháp lý cho cơ sở.

## Lỗi thường gặp và cách sửa

| Lỗi | Hậu quả vận hành | Cách sửa |
|---|---|---|
| Đánh dấu đã nhận làm ngay khi có biên nhận kỹ thuật | Không ai thực sự cam kết đầu ra | Thêm mốc chấp nhận phạm vi có người xác nhận và phiên bản |
| Xóa việc khỏi bảng nội bộ sau khi gửi | Khoảng chờ không được giám sát | Giữ chủ việc nội bộ tới khi đóng hoặc đổi chủ có xác nhận |
| Dùng một trường “hạn” và ghi đè mỗi lần nhắc | Mất lịch sử trễ và nguyên nhân | Tách từng đồng hồ, hạn gốc, điều chỉnh và bằng chứng duyệt |
| Tự tạm dừng SLA khi đối tác báo bận | Báo cáo thời gian không phản ánh cam kết | Tách cờ chặn với quyết định loại trừ thời gian |
| Áp phản hồi cho phiên bản khác | Đối tác làm theo phạm vi cũ | Đối chiếu mã công việc, phiên bản gói và hiệu lực phản hồi |
| Gửi lại thành một công việc/dịch vụ mới | Làm trùng, trùng lịch, trùng phí | Giữ mã ý định nghiệp vụ; ghi riêng từng lần gửi |
| Gửi đầy đủ hồ sơ vì “đối tác cần đủ” | Lộ dữ liệu ngoài mục đích | Chốt tập dữ liệu tối thiểu, người nhận và thời hạn quyền |
| Bỏ kiểm tra quyền ở bước trả đầu ra | Nhận hoặc phát hành tài liệu vượt quyền | Kiểm tra quyền cho cả gửi, nhận, nghiệm thu và chia sẻ tiếp |
| Đóng việc khi đối tác tự báo hoàn thành | Đầu ra lỗi vẫn thành căn cứ chi | Giữ bước nghiệm thu nội bộ độc lập |
| Gộp phải trả đối tác với tiền người bệnh phải trả | Sai trách nhiệm tài chính | Tách ba lớp tiền, liên kết bằng chứng từng dòng |
| Hủy việc rồi xóa lịch sử và chứng từ | Không xử lý được phí hủy/đầu ra muộn | Dùng trạng thái hủy có dấu vết và điều chỉnh liên kết |

## Bài thực hành

Bốn bài sau là **ảnh chụp giả lập độc lập**, đủ dữ kiện để giải riêng; không cộng các khoản tiền, thời gian hoặc quyết định giữa các bài hay vào ca chính. Chỉ lập sản phẩm mô phỏng, không gửi nội dung tới đối tác thật.

### Bài 1. Đọc đúng một phản hồi

**Đầu vào:** CV-007 do Nội bộ A phụ trách. G-01 gửi BG-007/v1; sau đó BG-007/v2 đã được duyệt và là gói hiện hành. Lúc D1 13:10, nhận phản hồi “đã nhận” tham chiếu đúng G-01 và BG-007/v1, nhưng không có nội dung nhận làm. Chưa có xác nhận chấp nhận v2. Quy tắc của bài chỉ bắt đầu đồng hồ thực hiện khi đại diện đủ quyền chấp nhận đúng phạm vi, đầu ra và phiên bản hiện hành.

**Đầu ra:** Lập một dòng xử lý phản hồi gồm mốc được bổ sung bằng chứng, trạng thái công việc, chủ việc, rủi ro cần kiểm tra và dữ kiện còn thiếu để bắt đầu đồng hồ thực hiện. Không tự coi 13:10 là thời điểm đối tác nhận làm.

### Bài 2. Tính hạn với thời gian chặn chưa duyệt

**Đầu vào:** D1/D2 là hai ngày làm việc liên tiếp, cùng lịch 08:00–12:00 và 13:00–17:00, UTC+07:00, không ngày nghỉ. Công việc EX-SLA được chấp nhận D1 13:20; được nộp đầu ra sau tối đa 4 giờ làm việc. Bị chặn D1 14:10–14:45 nhưng **không có quyết định tạm dừng SLA**. Đầu ra hợp lệ đến D2 08:40; nghiệm thu D2 08:55. Nghiệm thu nội bộ được tối đa 30 phút làm việc sau khi nhận đủ đầu ra; mục tiêu đầu-cuối là trước D2 09:00. Không làm tròn phút ở ranh giới ca.

**Đầu ra:** Tính hạn nộp, số phút trễ, hạn nghiệm thu và kết luận riêng ba lớp nộp/nghiệm thu/đầu-cuối. Nêu ai tiếp tục xử lý ngoại lệ trễ và vì sao không dùng thời gian chặn chưa duyệt để sửa hạn.

### Bài 3. Chứng từ đòi phí không khớp

**Đầu vào:** CV-EX-F đã nghiệm thu đủ hai dòng đúng gói hiện hành v2. Giá đối tác đã duyệt 300.000 đồng cho một phạm vi, cơ sở chịu. Chứng từ đối tác đề nghị ba dòng: 300.000 đúng phạm vi; 80.000 xử lý lại chưa được duyệt; 300.000 mô tả cùng phạm vi và cùng đầu ra nhưng gắn lần gửi lại G-02. Chưa xác minh dòng thứ ba; chưa trả tiền đối tác. Dịch vụ của cơ sở có giá riêng 600.000, NB chịu và đã nộp 200.000; BH chịu 400.000, chưa nộp. Nội bộ A điều phối; người duyệt chi/đối soát xác minh chứng từ và phí phát sinh.

**Đầu ra:** Phân loại từng dòng thành đủ căn cứ đối soát, chờ quyết định bổ sung hoặc nghi trùng cần xác minh; tính tổng đang bị đề nghị và phần hiện đủ căn cứ. Lập một dòng việc theo dõi cho hai ngoại lệ, xác định người phụ trách và bằng chứng đóng. Nêu vì sao không chuyển tổng chứng từ thành nghĩa vụ NB hoặc tự báo đã trả đối tác.

### Bài 4. Hủy sau thu và đầu ra đến muộn

**Đầu vào:** CV-EX-C do Nội bộ A theo dõi; đã gửi yêu cầu hủy lúc D1 14:00, chưa có xác nhận dừng. Người có quyền đã duyệt hủy toàn bộ giá dịch vụ 600.000 theo chính sách giả lập, gồm NB 200.000 đã nộp và BH 400.000 chưa nộp; chưa có bằng chứng ghi điều chỉnh sổ BH. Hoàn NB 200.000 mới được yêu cầu, chưa có phê duyệt chi hoặc chứng từ hoàn thành công. Người duyệt chi đã chấp thuận phí hủy đối tác 100.000 do cơ sở chịu theo điều kiện xác nhận dừng; chưa có chứng từ trả. Phí hoàn thành toàn bộ 300.000 không còn được áp đồng thời. Đối tác gửi đầu ra sau 14:00, chưa xác minh thời điểm thực hiện. Quyền thực hiện cũ cần được người quản lý quyền rà lại; chưa biết đối tác có bản tải nào. Không có khoản tiền khác.

**Đầu ra:** Thiết kế bảng sáu việc còn mở: xác nhận dừng, đầu ra muộn, quyền, hoàn NB, giảm phải thu BH, đối soát phí hủy. Mỗi dòng có người phụ trách, chứng cứ cần có, điều kiện đóng. Tính riêng nghĩa vụ dịch vụ sau điều chỉnh, tiền đang giữ, khoản còn cần hoàn, BH phải giảm và phí hủy; viết hai tiêu chí Given–When–Then chống hoàn/thanh toán trùng và chống ghi đã dừng khi chưa xác nhận.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Ghi thêm một biên nhận kỹ thuật của G-01/BG-007/v1 lúc 13:10; công việc vẫn chờ chấp nhận phạm vi hiện hành, Nội bộ A vẫn giữ theo dõi. Phản hồi không đủ để bắt đầu đồng hồ thực hiện vì không xác nhận nhận làm và không tham chiếu v2. Kiểm tra có phải tín hiệu gửi lại của biên nhận cũ, đối tác có còn sử dụng v1 và phần nào đã bị ảnh hưởng. Cần đại diện đủ quyền xác nhận v2, đủ phạm vi/đầu ra, điều kiện và mốc chấp nhận; lưu phản hồi v1 trong lịch sử, không áp thay cho v2. Thời điểm nhận phản hồi cũng không tự chứng minh đó là thời điểm thực tế nhận gói nếu nguồn chưa nói rõ.

**Bài 2.** D1 13:20–17:00 có 220 phút làm việc; còn 20 phút của 240 phút cam kết. Hạn nộp là **D2 08:20**; nộp 08:40 trễ **20 phút làm việc**. Chặn 35 phút chưa được duyệt không làm hạn thành 08:55 hay dùng hạn 08:50 của ca chính. Hạn nghiệm thu là **D2 09:10**; nghiệm thu 08:55 đạt riêng đồng hồ này và đạt mục tiêu trước 09:00. Bảng phải thể hiện nộp trễ/nghiệm thu đạt/đầu-cuối đạt. Chủ nội bộ giữ việc phân tích nguyên nhân, tác động và xử lý với đúng người quản lý; không tự thêm một phê duyệt hồi tố hoặc xóa sự kiện trễ.

**Bài 3.** Tổng đối tác đang đề nghị là **680.000**, không phải nghĩa vụ đã được chấp nhận. Dòng 300.000 thứ nhất đủ căn cứ đối soát sau kiểm tra liên kết nghiệm thu; dòng 80.000 cần quyết định phí bổ sung; dòng 300.000 gắn G-02 phải xác minh nghi trùng theo công việc/phạm vi/đầu ra, không kết luận chỉ từ mô tả giống nhau. Hiện chỉ **300.000** đủ căn cứ. Chưa có chứng từ chi thì số đã trả đối tác vẫn **0**.

| Ngoại lệ | Người xử lý và vai trò nội bộ | Bằng chứng để kết luận |
|---|---|---|
| Phí thêm 80.000 | Người duyệt chi/đối soát; Nội bộ A giữ theo dõi | Căn cứ phát sinh, trách nhiệm, thỏa thuận và quyết định có thẩm quyền chấp nhận/từ chối |
| Dòng nghi trùng 300.000 | Người đối soát xác minh với đầu mối được phép theo quy trình giả lập; Nội bộ A theo dõi | Mã CV-EX-F, phiên bản phạm vi, đầu ra nghiệm thu, các lần gửi và dòng chứng từ; kết luận trùng thì yêu cầu điều chỉnh có lưu vết |

G-02 không tự tạo thêm phạm vi. Giá 600.000 vẫn tách NB 200.000/BH 400.000; BH chưa trả nên còn phải thu 400.000. Không cộng 680.000 vào giá dịch vụ hay đổi phần NB vì chứng từ đối tác thuộc nghĩa vụ chi của cơ sở theo giả định, không phải căn cứ tự động sửa phân bổ thu.

**Bài 4.** Bảng thiết kế có thể là:

| Việc | Chủ xử lý; Nội bộ A vẫn điều phối | Bằng chứng và điều kiện đóng |
|---|---|---|
| Xác nhận dừng | Đầu mối đối tác và người quản lý điều phối | Phản hồi đúng công việc/phiên bản, phần đã làm/chưa làm, thời điểm có hiệu lực; chưa có thì chỉ ghi yêu cầu hủy |
| Đầu ra đến muộn | Người nghiệm thu cùng chủ việc | Ghi nhận tiếp nhận riêng, đối chiếu thời điểm thực hiện và phạm vi hủy; quyết định đủ quyền về dừng/cách ly/xử lý; không tự nghiệm thu để cộng 300.000 |
| Quyền và bản đã nhận | Người quản lý quyền/dữ liệu | Phạm vi chặn/thu hẹp truy cập thực thi được, thời điểm và xác nhận xử lý bản đã nhận; không tuyên bố mọi bản tải đã xóa chỉ vì khóa đường dẫn |
| Hoàn NB | Người duyệt hoàn và thu ngân theo quyền tách biệt | Quyết định hoàn, liên kết khoản thu gốc, đúng người nhận và giao dịch thành công đã đối soát; mới yêu cầu thì hoàn thực tế 0 |
| Giảm phải thu BH | Viện phí/đối soát | Điều chỉnh -400.000 tham chiếu phí gốc, căn cứ hủy và readback sổ; chưa ghi sổ thì giữ việc mở, không giả đã giảm |
| Phí hủy đối tác | Người duyệt chi/đối soát | Quyết định 100.000, xác nhận dừng đủ điều kiện, chứng từ ghi nhận và đối soát không cộng 300.000; số đã chi chỉ tăng khi có chứng từ thanh toán thành công |

Nghĩa vụ dịch vụ được duyệt điều chỉnh về **0**; đích sau ghi sổ là **600.000 − 600.000 = 0**, NB 0 và BH 0. Hiện tiền NB cơ sở còn giữ **200.000**, tiền đã hoàn **0**, còn cần duyệt/xử lý hoàn **200.000**; BH chưa trả nên **400.000** là phần phải giảm, không phải tiền hoàn BH. Việc giảm sổ BH chưa có chứng cứ thì không hiển thị đã hạch toán xong. Phí hủy **100.000** cơ sở chịu đã có phê duyệt nhưng còn điều kiện xác nhận dừng; không coi đã trả và không cộng vào nghĩa vụ NB. Không kết hợp nhánh này với khoản 300.000 hoàn thành.

- **AC1:** Given yêu cầu hoàn hoặc lệnh chi chưa rõ kết quả, When nhận thao tác gửi lại, Then tra hồ sơ/giao dịch nguồn và phần tiền đang xử lý, không tạo quyền hoàn/chi mới; chỉ ghi số thực hoàn/chi một lần khi chứng từ thành công được đối soát.
- **AC2:** Given chỉ có yêu cầu hủy 14:00 và đầu ra đến muộn, When lập kết luận bàn giao, Then giữ trạng thái chờ xác minh dừng và chủ nội bộ, ghi thời điểm nguồn/ghi nhận; không tự báo đã dừng hoặc nghiệm thu để trả cả 100.000 và 300.000.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một công việc có thể đã nhận kỹ thuật nhưng vẫn chưa có cam kết thực hiện?
2. Chủ việc nội bộ có được xóa khỏi bảng theo dõi ngay khi đối tác chấp nhận phạm vi không?
3. Cờ “bị chặn” khác quyết định tạm dừng SLA ở điểm nào?
4. Vì sao số phiên bản gói đầu vào, tài liệu nguồn và bộ đầu ra không cần bằng nhau?
5. Nếu đổi người phụ trách nội bộ giữa chừng, hạn gốc có được tính lại từ đầu không?
6. Nghiệm thu đủ điều kiện có chứng minh BH đã trả hoặc cơ sở đã thanh toán đối tác không?
7. Khóa đường dẫn sau thu hồi có đủ để báo mọi bản tải xuống ở đối tác đã bị xóa không?

<details>
<summary>Đáp án gợi ý cho 7 câu hỏi tự kiểm tra</summary>

1. Biên nhận kỹ thuật chỉ chứng minh phía nhận đã ghi nhận gói/lần truyền. Cam kết cần đại diện đủ quyền xác nhận phạm vi, phiên bản, đầu ra và điều kiện; một bằng chứng không thay bằng chứng kia.
2. Không. Đối tác nhận phần thực hiện, còn nội bộ giữ trách nhiệm điều phối đầu-cuối; nếu chuyển chủ nội bộ thì cần người mới nhận và giữ nguyên các hạn, ngoại lệ, bằng chứng.
3. Cờ chặn ghi trở ngại có thật cần xử lý; tạm dừng SLA là một quyết định về tính thời gian theo thỏa thuận. Không có phê duyệt phù hợp thì thời gian vẫn chạy dù công việc đang chặn.
4. Chúng là ba đối tượng có vòng đời độc lập. Quan hệ tham chiếu xác định đầu ra dùng gói/tài liệu nào; bắt số phiên bản giống nhau có thể làm sai tính hiện hành.
5. Không tự đặt lại. Hạn thuộc cam kết công việc; người mới tiếp nhận cả khoảng chờ và rủi ro. Nếu được thay hạn thì lưu quyết định, hạn gốc và ảnh hưởng mục tiêu đầu-cuối.
6. Không. Nghiệm thu cung cấp căn cứ đối soát theo điều kiện; thu BH, phải trả và chi đối tác cần sổ cùng chứng từ riêng. Chưa có giao dịch không được ghi đã nhận/chi tiền.
7. Không. Khóa chặn được truy cập mới trong khả năng hệ thống; phải xác minh phạm vi bản đã nhận và xử lý theo quy trình có thẩm quyền. Báo đúng phần đã thực thi và phần chưa kiểm chứng, giữ việc theo dõi thay vì tuyên bố xóa tuyệt đối.

</details>

## Checklist nghiệm thu

- [ ] Mã công việc, hồ sơ, lịch, lượt, yêu cầu và đầu ra được tách, liên kết đúng nguồn.
- [ ] Phạm vi giao/loại trừ, số lượng, phiên bản và đại diện chấp nhận được chốt rõ.
- [ ] Đã tách gửi, nhận kỹ thuật, chấp nhận phạm vi, nộp đầu ra và nghiệm thu.
- [ ] Mọi khoảng chờ đều có chủ nội bộ, người hành động tiếp, bước tiếp và hạn rà soát.
- [ ] Từng đồng hồ có điểm bắt đầu/kết thúc, lịch, múi giờ và quy tắc biên được kiểm tra.
- [ ] Hạn gốc không bị ghi đè; thời gian chặn chỉ loại trừ trong phạm vi quyết định hợp lệ.
- [ ] Ca CV-007 tính đúng hạn chấp nhận 13:35, hạn nộp gốc 08:20, điều chỉnh 08:50 và nghiệm thu 09:10.
- [ ] Phản hồi cũ, gửi lặp và đổi đối tác không tạo trùng công việc/phạm vi/phí hoặc để mất chủ.
- [ ] Quyền được kiểm tra khi gửi/nhận/nghiệm thu; thu hồi ghi đúng giới hạn với bản đã tải.
- [ ] Nghiệm thu hành chính không bị dùng thay quyết định chuyên môn hoặc công bố kết quả.
- [ ] Thu NB, phải thu BH, phí đối tác và đề nghị phí bổ sung được đối soát riêng từng dòng.
- [ ] Nhánh hủy giữ lịch sử, xử lý đầu ra muộn và chỉ ghi thực hoàn/thực chi khi có chứng từ thành công.

## Tóm tắt để áp dụng

Trước khi gửi, chốt đúng đối tượng, phạm vi, phiên bản, quyền, đầu ra, chi phí và người chịu trách nhiệm. Sau khi gửi, theo dõi riêng biên nhận kỹ thuật và chấp nhận phạm vi. Trong lúc chờ, nội bộ luôn có chủ việc, bước tiếp theo và hạn kiểm tra. Khi đầu ra về, nghiệm thu đúng thẩm quyền rồi mới dùng làm căn cứ đối soát.

Một công việc chỉ có thể đóng minh bạch khi các phần chưa xong đã được giải quyết hoặc chuyển sang đầu việc riêng có chủ rõ ràng. Đóng phần thực hiện không che khoản hoàn đang chờ, khoản phí còn tranh chấp, sự cố quyền truy cập hay phiên bản đầu ra cần sửa.

## Tài liệu tham khảo

Các nguồn chính thức sau dùng để tra mô hình dữ liệu, không quy định lịch SLA, thẩm quyền, biểu phí hay điều kiện hợp đồng giả lập trong bài:

1. [HL7 FHIR R4 — Task](https://hl7.org/fhir/R4/task.html): tra Scope and Usage, trạng thái, đầu vào/đầu ra và ranh giới giữa công việc với đối tượng mà công việc phục vụ.
2. [HL7 FHIR R4 — Provenance](https://hl7.org/fhir/R4/provenance.html): tra nguồn gốc của việc tạo/sửa một phiên bản tài nguyên và quan hệ với thực thể, tác nhân tham gia.
3. [HL7 FHIR R4 — AuditEvent](https://hl7.org/fhir/R4/auditevent.html): tra sự kiện kiểm toán, tác nhân, thời điểm, kết quả thao tác và phân biệt nhật ký sử dụng với nguồn gốc phiên bản.
