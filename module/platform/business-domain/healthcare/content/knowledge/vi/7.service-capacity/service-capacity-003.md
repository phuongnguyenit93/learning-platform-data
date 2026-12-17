# Công suất danh nghĩa và số chỗ thực tế được mở đặt

> **Trọng tâm bài học:** Giải thích được vì sao công suất danh nghĩa, năng lực khả dụng, hạn mức đã phát hành và số chỗ còn nhận đặt là bốn con số khác nhau. **Nguyên tắc cốt lõi:** Chỉ cam kết một lịch khi còn hạn mức và đủ toàn bộ nguồn lực trong khoảng chiếm dụng; mọi thay đổi chỗ phải truy được trạng thái, quyền thao tác và phiên bản chính sách.

## Mục tiêu học tập

- Phân biệt bốn lớp năng lực và hai loại giữ chỗ bằng số liệu đối chiếu cùng phạm vi, đơn vị và thời điểm.
- Tính số chỗ mở đặt từ lịch nguồn lực, quỹ dự phòng, lịch xác nhận và lượt tạm giữ còn hiệu lực.
- Thiết kế quy tắc nhận chỗ qua nhiều kênh để không vượt nguồn lực, không trừ hoặc trả một chỗ hai lần.
- Kiểm chứng tác động của đặt trùng, gộp hồ sơ, hủy dịch vụ đã thu tiền và điều chỉnh kết quả đến số chỗ.
- Xây dựng tiêu chí nghiệm thu có tách quyền điều phối, quyền viện phí và quyền quản lý kết quả.

## 1. Vì sao có phòng trống nhưng vẫn không đặt được lịch?

Một cơ sở y tế có hai phòng tiếp nhận dịch vụ không đồng nghĩa với việc có thể mở đặt đồng thời hai người ở mọi thời điểm. Một phòng có thể chưa có nhân sự phụ trách; hai phòng có thể dùng chung thiết bị; một phần thời gian được dành cho công việc nội bộ hoặc xử lý phát sinh. Ngược lại, phần chỗ không hiển thị trên ứng dụng có thể vẫn tồn tại trong một hạn mức được giữ riêng, chứ không phải đã có người đặt.

Bài học này tập trung vào cách phân tích và biểu diễn khoảng cách giữa **công suất danh nghĩa**, **năng lực thực sự có thể vận hành** và **số chỗ được công bố cho đặt lịch**. Mục tiêu là giúp người làm phân tích nghiệp vụ giải thích được số chỗ trên từng kênh, kiểm chứng việc phân bổ nguồn lực và ngăn hệ thống nhận vượt khả năng phục vụ.

Các con số về thời lượng, hạn mức, giờ làm việc và phí trong bài đều là **dữ liệu giả lập để kiểm thử chính sách vận hành**. Chúng không phải định mức chuyên môn, tiêu chuẩn bố trí nhân sự hay hướng dẫn phân loại, chẩn đoán hoặc điều trị. Trong hệ thống thực tế, đầu vào về thời lượng và yêu cầu nguồn lực phải do đơn vị có thẩm quyền của cơ sở cung cấp, phê duyệt và quản lý phiên bản.

### Các đối tượng không được đánh đồng

| Đối tượng | Ý nghĩa trong bài toán năng lực phục vụ |
|---|---|
| Hồ sơ người bệnh | Định danh người được phục vụ. Một người có thể có nhiều lịch hẹn, nhiều lượt khám và nhiều hồ sơ bị tạo trùng cần đối chiếu. |
| Lịch hẹn | Cam kết hoặc yêu cầu giữ một khoảng nguồn lực trong tương lai, theo trạng thái và chính sách đặt lịch. Không phải bằng chứng đã khám. |
| Lượt khám | Một lần tiếp nhận và thực hiện quy trình phục vụ. Có thể bắt nguồn từ lịch hẹn hoặc tiếp nhận không hẹn. |
| Chỉ định dịch vụ | Yêu cầu thực hiện một dịch vụ trong quy trình, có thể cần nguồn lực riêng. Không được mặc định mỗi chỉ định tương đương một lịch hẹn mới. |
| Kết quả | Đầu ra của việc thực hiện dịch vụ. Việc trả hoặc sửa kết quả không tự động mở thêm một chỗ đặt lịch. |

Ví dụ, một lịch hẹn có thể dẫn tới một lượt khám và nhiều chỉ định. Cộng số lịch hẹn với số chỉ định để báo cáo tổng số “chỗ khám” sẽ đếm lẫn các đơn vị khác nhau.

## 2. Bốn lớp năng lực cần đặt tên rõ ràng

### 2.1. Công suất danh nghĩa

Đây là giới hạn lý thuyết theo một bộ giả định đã công bố: số dây chuyền phục vụ, độ dài ca, loại dịch vụ, thời gian chiếm dụng và khả năng chạy song song. Nó hữu ích cho thiết kế và so sánh, nhưng chưa phản ánh lịch nhân sự thực tế hay các khoảng không thể nhận đặt.

Ví dụ giả lập: hai dây chuyền độc lập, mỗi dây chuyền hoạt động liên tục 240 phút, mỗi lịch chiếm đúng 20 phút của dây chuyền. Công suất danh nghĩa là:

```text
2 × 240 / 20 = 24 lịch trong ca
```

Con số 24 chỉ đúng trong mô hình này. Nó không có nghĩa là cứ có hai phòng thì phục vụ được 24 người, cũng không áp dụng nguyên xi khi cơ cấu dịch vụ thay đổi.

### 2.2. Năng lực khả dụng theo lịch vận hành

Đây là phần năng lực có đủ nguồn lực bắt buộc, sau khi xét lịch làm việc được duyệt, thời gian nghỉ, công việc nội bộ, dừng thiết bị và các khoảng không thể sử dụng.

Một phòng mở cửa nhưng thiếu một nguồn lực bắt buộc vẫn không tạo thành chỗ có thể nhận đặt. Năng lực khả dụng có thể thay đổi khi lịch trực hoặc tình trạng thiết bị đổi, nhưng không nên bị thay đổi chỉ vì có nhiều người muốn đặt hơn.

### 2.3. Hạn mức mở đặt

Đây là phần năng lực khả dụng được phép đưa vào quy trình đặt lịch theo chính sách. Cơ sở có thể giữ một phần cho nhu cầu phát sinh, tiếp nhận không hẹn hoặc mục đích nội bộ đã được duyệt. Phần giữ riêng vẫn thuộc năng lực khả dụng, nhưng chưa phải tồn kho công khai để mọi kênh cùng bán.

Cần tách hai khái niệm thường cùng được gọi là “giữ chỗ”:

- **Quỹ chỗ dự phòng:** phần năng lực chưa phát hành, được giữ theo chính sách vận hành.
- **Lượt tạm giữ của người đặt:** phần đã phát hành nhưng đang bị một giao dịch đặt lịch khóa tạm thời, có thời điểm hết hạn.

### 2.4. Số chỗ còn có thể đặt ngay

Đây là số chỗ của một dịch vụ, địa điểm, ngày, khung giờ và kênh cụ thể còn có thể nhận giao dịch mới tại thời điểm truy vấn. Nó phụ thuộc vào hạn mức đã phát hành, lịch đã xác nhận, lượt tạm giữ còn hiệu lực, các khóa vận hành và khả năng bố trí đủ tài nguyên.

Với cùng một loại dịch vụ, các khung tương đương và không có ràng buộc phát sinh khác, có thể dùng phép kiểm tra:

```text
Hạn mức đã phát hành
= Lịch đang chiếm chỗ + Lượt tạm giữ còn hiệu lực + Chỗ còn nhận đặt
```

Nếu có phần tạm ngừng bán sau khi đã phát hành, phải thể hiện nó thành một nhóm riêng trong phép đối chiếu. Không dùng công thức đơn giản để bỏ qua xung đột nguồn lực theo thời gian hoặc cơ cấu dịch vụ khác nhau.

### 2.5. Sơ đồ từ nguồn lực đến một cam kết lịch hẹn

```mermaid
flowchart TD
    A["Cấu hình S01 và lịch nguồn lực đã duyệt"] --> B["Xác định khung đủ mọi nguồn lực"]
    B --> C["Tách quỹ dự phòng và hạn mức phát hành"]
    C --> D["Nhận yêu cầu từ website, tổng đài hoặc quầy"]
    D --> E{"Còn hạn mức, đủ nguồn lực và đúng quyền?"}
    E -->|Không| F["Từ chối nhận chỗ và nêu lý do phù hợp"]
    E -->|Có| G["Kiểm tra và tạo tạm giữ trong cùng thao tác"]
    G --> H{"Xác nhận trước hạn giữ?"}
    H -->|Có| I["Chuyển sang lịch xác nhận, không trừ chỗ lần nữa"]
    H -->|Không| J["Giải phóng đúng một lần nếu khung vẫn được mở"]
    I --> K["Đối chiếu kho và lưu nhật ký"]
    J --> K
    F --> K
```

Sơ đồ mô tả quy tắc nghiệp vụ giả lập, không áp đặt cách cài đặt hoặc mã trạng thái của một chuẩn trao đổi dữ liệu. Khung hiển thị trống chỉ là đầu vào cho kiểm tra; nó chưa bảo đảm giao dịch nhận chỗ sẽ thành công khi có cạnh tranh đồng thời.

## 3. Đếm bằng đơn vị nào và tại thời điểm nào?

Một báo cáo năng lực phải nêu tối thiểu: địa điểm, loại dịch vụ, ngày/ca, nguồn lực hoặc nhóm nguồn lực, đơn vị đo, thời điểm chốt và phiên bản chính sách.

### 3.1. Số lịch không thay thế được phút nguồn lực

Giả sử một dây chuyền có 200 phút khả dụng. Theo cấu hình giả lập:

- Dịch vụ S01 chiếm 20 phút mỗi lịch.
- Dịch vụ S02 chiếm 40 phút mỗi lịch.
- Hai dịch vụ dùng cùng một dây chuyền, không chạy đồng thời trên dây chuyền đó.

Giới hạn theo tải là:

```text
20 × số lịch S01 + 40 × số lịch S02 ≤ 200 phút
```

Có thể bố trí 10 lịch S01, hoặc 5 lịch S02, hoặc 6 lịch S01 và 2 lịch S02. Phương án cuối có 8 lịch, không phải 10. Không được mở đồng thời cả 10 chỗ S01 lẫn 5 chỗ S02 như hai kho độc lập trên cùng 200 phút.

Ngay cả khi tổng phút vừa đủ, lịch vẫn có thể không xếp được do thời gian bị chia nhỏ. Hai khoảng trống 10 phút tách rời không đáp ứng một lịch cần 20 phút liên tục.

### 3.2. Khoảng thời gian phải có quy ước biên

Nên quy định khoảng chiếm dụng dạng `[bắt đầu, kết thúc)`. Khi không có thời gian chuyển tiếp, một lịch kết thúc lúc 08:20 có thể được nối bằng lịch bắt đầu lúc 08:20. Nếu cấu hình yêu cầu thêm thời gian chuẩn bị hoặc chuyển tiếp, khoảng chiếm dụng phải bao gồm phần đó.

Không được vừa cộng phần chuyển tiếp vào thời lượng lịch, vừa trừ thêm chính khoảng đó khỏi lịch nguồn lực. Tương tự, nếu hai khoảng dừng trùng nhau, chỉ loại trừ phần hợp của chúng, không trừ hai lần.

### 3.3. Quy tắc khả thi theo nguồn lực

Với mỗi thời điểm, tổng nhu cầu chiếm dụng trên một nguồn lực không được lớn hơn số đơn vị nguồn lực khả dụng tại thời điểm đó. Một lịch chỉ hợp lệ khi tất cả nguồn lực bắt buộc đều được bố trí trong các khoảng tương ứng.

Ví dụ, một lịch dùng phòng và nhân sự trong cùng khoảng thời gian phải kiểm tra cả hai. Một quy trình gồm nhiều công đoạn có thể chiếm dụng các nguồn lực ở những khoảng khác nhau; không nên khóa toàn bộ nguồn lực suốt lượt khám nếu cấu hình nghiệp vụ không yêu cầu.

Công thức lấy giá trị nhỏ nhất giữa các năng lực thành phần chỉ cho một giới hạn trên trong những giả định phù hợp. Nó không thay thế việc kiểm tra giao nhau của lịch nguồn lực.

## 4. Sản phẩm mẫu: từ 24 chỗ danh nghĩa đến 4 chỗ còn đặt được

### 4.1. Dữ kiện

Cơ sở giả lập CS-A phục vụ dịch vụ S01 vào ngày D, ca 08:00–12:00. Đây là một dịch vụ vận hành giả lập, không mô tả thao tác khám hoặc điều trị.

- Có hai dây chuyền độc lập A và B. Mỗi dây chuyền gồm một bộ phòng và nhân sự cần thiết theo cấu hình đã duyệt.
- Mỗi lịch S01 chiếm một khoảng liên tục 20 phút trên một dây chuyền. Không có nguồn lực dùng chung trong ví dụ cơ sở này.
- Công suất danh nghĩa giả định cả hai dây chuyền hoạt động đủ ca.
- Dây chuyền A không nhận đặt từ 09:40–10:00 và 11:40–12:00 do các công việc vận hành đã được duyệt.
- Dây chuyền B chỉ có đủ nguồn lực từ 08:40; không nhận đặt từ 10:20–10:40.
- Không có khoảng dừng chồng lấn. Mọi mốc đều khớp lưới 20 phút.
- Trong phần khả dụng, A giữ riêng 2 chỗ, B giữ riêng 1 chỗ cho nhu cầu phát sinh. Các chỗ này nằm ở những khung hợp lệ, được chỉ rõ trên lịch nguồn lực.
- Ảnh chụp dữ liệu tại 07:50: A có 5 lịch xác nhận và 1 lượt tạm giữ còn hiệu lực; B có 6 lịch xác nhận. Các lịch và lượt tạm giữ đều nằm trong hạn mức đã phát hành, không trùng nhau.

### 4.2. Bảng đối chiếu

| Chỉ tiêu trong ca | Dây chuyền A | Dây chuyền B | Tổng |
|---|---:|---:|---:|
| Phút danh nghĩa | 240 | 240 | 480 |
| Phút không khả dụng | 40 | 60 | 100 |
| Phút khả dụng | 200 | 180 | 380 |
| Số chỗ khả dụng theo cấu hình S01 | 10 | 9 | 19 |
| Quỹ chỗ dự phòng chưa phát hành | 2 | 1 | 3 |
| Hạn mức đã phát hành | 8 | 8 | 16 |
| Lịch xác nhận đang chiếm chỗ | 5 | 6 | 11 |
| Lượt tạm giữ còn hiệu lực | 1 | 0 | 1 |
| Chỗ còn nhận đặt | 2 | 2 | 4 |

Kiểm tra:

```text
Công suất danh nghĩa:             24 chỗ
Năng lực khả dụng:                19 chỗ = 24 - 5
Hạn mức đã phát hành:             16 chỗ = 19 - 3
Chỗ còn nhận đặt tại 07:50:         4 chỗ = 16 - 11 - 1
Đối chiếu phần khả dụng:          19 = 3 + 11 + 1 + 4
```

Đơn vị ở đây là chỗ S01 có cùng cấu hình 20 phút. Nếu quy đổi sang nhiều loại dịch vụ, bảng số chỗ phải được thay bằng bảng phân bổ tải và kiểm tra lịch tương ứng.

### 4.3. Vì sao không thể lấy 24 trừ 11 để hiển thị còn 13?

Phép tính đó bỏ qua 5 chỗ không có đủ điều kiện vận hành, 3 chỗ dự phòng chưa phát hành và 1 lượt tạm giữ còn hiệu lực. Nếu công bố còn 13 chỗ, hệ thống sẽ tạo kỳ vọng sai và có thể nhận lịch không bố trí được nguồn lực.

Ngược lại, hiển thị “hết năng lực” khi 16 chỗ đã được dùng hết cũng có thể gây hiểu lầm: đó là hết hạn mức đang mở, chưa chắc đã dùng hết 19 chỗ khả dụng. Giao diện nội bộ cần phân biệt rõ hai lý do.

### 4.4. Khi xuất hiện nguồn lực dùng chung

Nếu đổi giả định để mọi lịch S01 đều cần thêm nguồn lực X, và lịch X chỉ bố trí được 12 lượt trong ca, tổng năng lực không còn là 19. Giới hạn trên sẽ không vượt 12, và số lịch thực sự xếp được còn tùy các khung X có khớp với A/B hay không.

Không được chỉ thay số tổng từ 19 thành 12 rồi vẫn giữ toàn bộ khung đặt cũ. Cần tạo lại phương án bố trí nguồn lực, xác định chỗ đã cam kết bị ảnh hưởng và xử lý ngoại lệ theo thẩm quyền.

### 4.5. Bộ đặc tả đầu ra cho ca CS-A

Để kiểm chứng ở mức từng khung, chọn một phương án bố trí cụ thể đúng với ảnh chụp 07:50. Mỗi giờ trong bảng là giờ bắt đầu một khoảng 20 phút trên ngày D; múi giờ giả lập của cơ sở là `Asia/Ho_Chi_Minh`. Chính sách P1 và lịch nguồn lực V1 có hiệu lực cho toàn ca. Đây là dữ liệu thử bổ sung, không phải dữ liệu người bệnh thật.

| Trạng thái tại 07:50 | Các khung của A | Các khung của B |
|---|---|---|
| Xác nhận | 08:00; 08:20; 08:40; 09:00; 09:20 | 08:40; 09:00; 09:20; 09:40; 10:00; 10:40 |
| Tạm giữ còn hiệu lực | 10:00 | Không có |
| Dự phòng chưa phát hành | 11:00; 11:20 | 11:40 |
| Đã phát hành, còn nhận đặt | 10:20; 10:40 | 11:00; 11:20 |
| Không khả dụng | 09:40; 11:40 | 08:00; 08:20; 10:20 |

Lượt giữ ban đầu tại A/10:00 hết hạn lúc 08:00, nên còn hiệu lực ở tất cả các mốc 07:51–07:56 bên dưới. Không có thay đổi khác ngoài sự kiện được nêu cho từng nhánh.

Nhánh giao dịch sau bắt đầu từ ảnh chụp trên và **không chuyển số liệu sau giao dịch sang các ví dụ độc lập khác**:

1. Lúc 07:51, nhân viên đặt lịch có quyền tạo yêu cầu cho hồ sơ giả lập NB-201 lấy A lúc 10:20, qua quầy, mã chống lặp `K-CS-A-01`. Kiểm tra chính sách P1, lịch V1, đủ bộ nguồn lực và không có lịch xung đột của NB-201 theo quy tắc đã duyệt.
2. Hệ thống nhận chỗ và tạo lượt giữ TG-201 hết hạn lúc 07:56 trong cùng thao tác kiểm tra. Kho sau giữ có 11 lịch xác nhận, 2 lượt giữ, 3 chỗ còn nhận: `16 = 11 + 2 + 3`.
3. Lúc 07:52, NB-201 xác nhận hợp lệ. TG-201 chuyển thành lịch LH-201; cùng cam kết tài nguyên được giữ nguyên, không tạo thêm lần trừ chỗ. Kho sau xác nhận có 12 lịch xác nhận, 1 lượt giữ, 3 chỗ còn nhận: `16 = 12 + 1 + 3`.
4. Gửi lại yêu cầu với cùng khóa và cùng nội dung trả về LH-201 hiện có; không tạo lịch mới. Nhật ký giữ dấu vết mã yêu cầu, khung A/10:20, tác nhân, thời điểm, trạng thái trước/sau và P1/V1. Nếu cùng khóa nhưng nội dung khác, từ chối để đối soát thay vì ghi đè.
5. Kết thúc giao dịch đặt: hồ sơ NB-201 có liên kết lịch LH-201 trong tương lai; chưa tạo lượt khám, chỉ định hay kết quả. Ví dụ chưa phát sinh thu tiền nên không tạo khoản phải thu hoặc hoàn tiền chỉ từ thay đổi số chỗ.

**Tiêu chí nghiệm thu Given–When–Then:**

| Mã | Given: trạng thái ban đầu | When: sự kiện | Then: đầu ra phải nghiệm thu |
|---|---|---|---|
| AC-A1 | Ảnh chụp 07:50; A/10:20 còn mở; người thao tác đủ quyền | Nhận yêu cầu hợp lệ K-CS-A-01 | Tạo duy nhất TG-201; còn 3 chỗ; tất cả nguồn lực của khung cùng được cam kết. |
| AC-A2 | TG-201 còn hạn; kho là 11 xác nhận, 2 giữ, 3 trống | Xác nhận lúc 07:52 | Có LH-201; kho là 12 xác nhận, 1 giữ, 3 trống; không trừ thêm chỗ. |
| AC-A3 | K-CS-A-01 đã tạo LH-201 | Gửi lại cùng yêu cầu hoặc có thông báo lặp | Trả cùng kết quả xử lý; số lịch và số chỗ không đổi. |
| AC-A4 | Một kênh khác đã xem A/10:20 trống trước 07:51 | Kênh đó nhận chỗ sau khi TG-201 có hiệu lực | Từ chối khung đã bị giữ, không tạo lịch thứ hai; nếu muốn đổi khung phải có yêu cầu mới và kiểm tra lại. |
| AC-A5 | Nhánh riêng: TG-201 không được xác nhận và hết hạn lúc 07:56; nguồn lực, hạn mức vẫn mở | Tác vụ hết hạn chạy hai lần | TG-201 hết hiệu lực một lần; trở lại 11 xác nhận, 1 giữ, 4 trống; yêu cầu xác nhận muộn không phục hồi quyền giữ cũ. |

**Ba quyết định thiết kế cần giải thích được:**

- **Đối chiếu cả tổng và khung:** Bảng tổng 4 chỗ không nói được A/10:20 còn hay hết. Bảng bố trí xác định đúng khoảng, dây chuyền và bộ nguồn lực để tránh nhận nhầm một chỗ ở nơi khác.
- **Tách chuyển trạng thái khỏi tạo cam kết mới:** TG-201 và LH-201 là hai bước của một lần chiếm dụng. Nhờ vậy xác nhận không đếm đôi, còn tác vụ hết hạn có thể trả đúng phần từng giữ.
- **Dùng phiên bản và quyền ngay khi nhận chỗ:** Khóa chống lặp xử lý gửi lại, nhưng không thay kiểm tra nguồn lực. Nếu lịch V1 đã bị thay đổi hoặc nguồn lực bị đóng trước lúc nhận, phải kiểm tra trạng thái mới và từ chối phần xung đột; không lấy tổng còn chỗ cũ để bỏ qua.

## 5. Từ chính sách mở đặt đến quy tắc hệ thống

### 5.1. Các quyết định phải có chủ sở hữu

| Câu hỏi nghiệp vụ | Nội dung phải chốt |
|---|---|
| Khi nào tính là một chỗ khả dụng? | Bộ nguồn lực bắt buộc, thời lượng chiếm dụng, điều kiện hoạt động, thời gian chuyển tiếp nếu có. |
| Khi nào được phát hành? | Thời điểm mở lịch, thời hạn đặt trước, phiên bản lịch vận hành và người phê duyệt. |
| Phần nào giữ riêng? | Số lượng hoặc các khung cụ thể, mục đích, bên được sử dụng và điều kiện giải phóng. |
| Các kênh cùng dùng kho nào? | Kho dùng chung, hạn mức con theo kênh, hoặc quy tắc chuyển hạn mức có lưu vết. |
| Một người có thể giữ mấy lịch? | Phạm vi phát hiện trùng, ngoại lệ được phép và vai trò phê duyệt. |
| Khi nào hoàn lại chỗ? | Trạng thái lịch, thời điểm trước/sau giờ phục vụ, tình trạng thực hiện dịch vụ và khả năng giải phóng tài nguyên. |
| Ai được nhận vượt hạn mức? | Nếu có cơ chế ngoại lệ, phải quy định thẩm quyền, giới hạn, lý do và cách thể hiện phần vượt. Mặc định không tự nhận vượt. |

Nhu cầu lớn hoặc tỷ lệ không đến trong quá khứ không tự cấp quyền nhận vượt. Nếu cơ sở có chính sách riêng, hệ thống phải biểu diễn rõ chỗ vượt và nguồn phê duyệt thay vì làm cho số tồn kho âm một cách âm thầm.

### 5.2. Đặt qua nhiều kênh không tạo thêm nguồn lực

Website, tổng đài và quầy tiếp nhận có thể cùng truy cập một kho chỗ. Có hai phương án phổ biến:

- **Kho chung:** mọi kênh trừ vào cùng số chỗ còn lại; hạn mức theo kênh nếu có chỉ là ràng buộc bổ sung.
- **Phân bổ kho con:** một phần chỗ được dành cho từng kênh; tổng kho con và phần chưa phân bổ không vượt số chỗ được phát hành. Chuyển chỗ giữa kênh phải là một thao tác nhất quán.

Không sao chép “16 chỗ” cho từng kênh rồi cộng thành 48 chỗ. Không trả chỗ về cả kho chung lẫn kho con như hai nguồn cung độc lập khi hủy một lịch.

### 5.3. Giải phóng quỹ dự phòng không phải thao tác hiển thị đơn thuần

Một chỗ dự phòng chỉ được mở thêm sau khi kiểm tra nguồn lực vẫn khả dụng, điều kiện phát hành đã đạt, người thao tác có quyền và các hạn mức liên quan được cập nhật cùng nhau.

Trong ví dụ, nếu trước giờ bắt đầu ca, tại 07:55, cơ sở phê duyệt phát hành thêm 1 chỗ dự phòng của A thì:

```text
Khả dụng vẫn là 19.
Dự phòng còn 2; hạn mức đã phát hành tăng từ 16 lên 17.
Nếu 11 lịch xác nhận và 1 lượt tạm giữ không đổi, còn 5 chỗ nhận đặt.
```

Đây là chuyển phân bổ, không phải tăng công suất danh nghĩa. Nếu mở chỗ đã nằm trong quá khứ hoặc không còn đủ nguồn lực thì kết quả phải bị từ chối, dù còn quỹ dự phòng trên báo cáo tổng ca.

## 6. Vòng đời chỗ đặt và giao dịch đồng thời

Số chỗ phải được suy ra từ các trạng thái có ý nghĩa thống nhất, không chỉ từ một trường đếm trên giao diện.

| Trạng thái lịch/giao dịch | Có chiếm chỗ không? | Điểm cần kiểm soát |
|---|---|---|
| Bản nháp hoặc tìm kiếm | Không | Không giữ chỗ chỉ vì một người mở màn hình. |
| Tạm giữ còn hiệu lực | Có | Có thời điểm hết hạn, người/giao dịch sở hữu và nguồn lực đã khóa. |
| Xác nhận | Có | Việc chuyển từ tạm giữ sang xác nhận không trừ thêm một chỗ lần nữa. |
| Đã tiếp nhận/đang phục vụ | Có theo lịch nguồn lực hiện hành | Không tự tạo thêm chỗ chỉ vì lịch hẹn đổi thành lượt khám. |
| Hủy trước phục vụ | Có thể giải phóng khi đủ điều kiện | Phải hủy đúng lịch, trả đúng tài nguyên và áp dụng điều kiện mở lại. |
| Không đến hoặc hoàn tất | Không đồng nghĩa với chỗ mới để đặt | Giữ lịch sử sử dụng; khoảng đã qua không quay thành tồn kho tương lai. |

Với lịch trong tương lai, trạng thái hoàn tất, không đến và các khoảng bị đóng bán phải được xử lý riêng; không áp dụng một phép trừ chung cho cả ngày đã qua và ngày sắp tới.

### Thử hai người cùng lấy chỗ cuối cùng

Tại 07:50 còn đúng một chỗ ở khung T:

1. Giao dịch G1 và G2 cùng đọc thấy còn một chỗ.
2. G1 tạo lượt tạm giữ hợp lệ trên đủ nguồn lực và hạn mức.
3. G2 phải kiểm tra lại tính khả dụng trong cùng thao tác nhận chỗ. Nếu G1 đã chiếm chỗ, G2 không được xác nhận thêm.
4. Khi G1 xác nhận, lượt tạm giữ được chuyển trạng thái, không tạo một lần chiếm chỗ thứ hai.
5. Nếu G1 hết hạn trước khi xác nhận, chỗ chỉ được trả lại một lần. Yêu cầu xác nhận đến muộn phải được kiểm tra lại, không được dùng dữ liệu cũ để vượt kho.

Kỳ vọng nghiệp vụ là **tối đa một giao dịch thành công đối với một chỗ**. Cách triển khai có thể khác nhau, nhưng phải bảo đảm thao tác kiểm tra và nhận chỗ có tính nguyên tử trên các ràng buộc liên quan. Khóa chống xử lý lặp giúp một lần bấm lại hoặc thông báo thanh toán gửi lại không tạo hai lịch.

## 7. Dữ liệu tối thiểu và quyền truy cập

### 7.1. Dữ liệu để giải thích được con số

| Nhóm dữ liệu | Các thông tin cần có |
|---|---|
| Cấu hình dịch vụ | Mã, thời lượng chiếm dụng, bộ nguồn lực, khả năng chạy song song, thời gian hiệu lực và phiên bản được duyệt. |
| Lịch nguồn lực | Địa điểm, ngày/giờ, múi giờ, nguồn lực, khoảng hoạt động và khoảng bị chặn, lý do, phiên bản. |
| Phân bổ mở đặt | Hạn mức, khung áp dụng, kênh, quỹ dự phòng, điều kiện giải phóng và người phê duyệt. |
| Lịch hẹn và lượt tạm giữ | Mã định danh, người bệnh tham chiếu, dịch vụ, khoảng chiếm dụng, nguồn lực đã gán, trạng thái, thời hạn giữ và mã giao dịch chống lặp. |
| Liên kết thực hiện | Lượt khám, chỉ định và trạng thái thực hiện có liên quan; không suy diễn từ trạng thái thanh toán đơn lẻ. |
| Nhật ký thay đổi | Giá trị trước/sau, tác nhân, thời điểm, lý do, phiên bản và mã liên kết giữa các thao tác. |

Bản ghi nguồn lực không nhất thiết chứa toàn bộ thông tin sức khỏe. Màn hình còn chỗ cho người ngoài chỉ cần dữ liệu công khai về dịch vụ và khung giờ; không được tiết lộ danh sách người đã đặt hoặc lý do sức khỏe khiến một lịch chiếm nhiều thời gian.

### 7.2. Tách quyền xem, phân bổ và thực hiện

- Nhân viên đặt lịch xem thông tin định danh tối thiểu và tính khả dụng cần thiết để đặt đúng người, đúng dịch vụ. Không mặc định được đọc mọi kết quả.
- Điều phối vận hành quản lý lịch nguồn lực và đề xuất phân bổ; thay đổi hạn mức đã được duyệt phải theo quyền được cấp.
- Người có quyền phê duyệt được mở quỹ dự phòng hoặc chấp nhận ngoại lệ trong phạm vi cho phép. Không dùng tài khoản đặt lịch thông thường để ghi đè giới hạn.
- Bộ phận viện phí xử lý khoản thu và điều chỉnh theo quyền tài chính; không tự sửa trạng thái thực hiện dịch vụ hay kết quả để hợp thức hóa hoàn tiền.
- Người được phân quyền chuyên môn quản lý kết quả theo quy trình riêng; điều chỉnh kết quả không cấp cho họ quyền tăng hạn mức đặt lịch.
- Tài khoản báo cáo ưu tiên số liệu tổng hợp. Nếu cần dữ liệu người bệnh, phải có phạm vi và mục đích được phép.

Đối với mỗi thao tác làm tăng số chỗ hoặc giải phóng tài nguyên đã cam kết, nhật ký cần cho biết ai thực hiện, ai phê duyệt nếu có và vì sao thực hiện.

## 8. Những sự kiện dễ làm sai số chỗ

### 8.1. Đặt trùng lịch và gộp hồ sơ trùng

Hai hồ sơ NB-101 và NB-102 có thể thuộc cùng một người. Nếu mỗi hồ sơ giữ một lịch vào cùng khoảng thời gian, việc đếm theo mã hồ sơ riêng sẽ không phát hiện trùng người. Đồng thời, hai lịch vẫn là hai cam kết tài nguyên cho đến khi được xử lý đúng quy trình.

Khi xác minh và gộp hồ sơ:

1. Chọn định danh chuẩn theo quy trình được phép; giữ dấu vết các mã cũ và nguồn dữ liệu.
2. Liên kết lại các lịch, lượt khám, chỉ định và kết quả theo cơ chế có lưu vết, không xóa lịch sử.
3. Chạy lại kiểm tra lịch trùng trên định danh chuẩn và báo cho vai trò xử lý.
4. Không tự gộp hai lịch hẹn, hai lượt khám hay hai chỉ định chỉ vì hồ sơ người bệnh đã gộp.
5. Chỉ khi một lịch được hủy hợp lệ và nguồn lực được giải phóng thì kho mới tăng. Gộp hồ sơ tự nó không trả chỗ.

Kiểm tra trùng cần phân biệt **cùng tài nguyên bị đặt hai lần** với **cùng người có hai lịch xung đột**. Một trường hợp có thể vi phạm giới hạn nguồn lực, trường hợp kia có thể còn đủ hai nguồn lực nhưng vi phạm chính sách đặt của cùng người. Ngoại lệ được phép phải có lý do, không dựa vào việc tên hiển thị khác nhau.

### 8.2. Hủy dịch vụ đã thu tiền

Hủy lịch, hủy chỉ định, hoàn tiền và trả chỗ là các sự kiện có liên hệ nhưng không phải một sự kiện duy nhất.

Ví dụ giả lập: chỉ định CD-301 liên kết lịch LH-301 trong tương lai, chưa tiếp nhận, chưa thực hiện, không có kết quả; toàn bộ nguồn lực có thể giải phóng. Giá dịch vụ là 600.000 đồng. Quy ước tài trợ giả lập đã được phê duyệt cho ca kiểm thử này là bên bảo hiểm chịu 360.000 đồng và người bệnh chịu 240.000 đồng. Giả sử cả hai khoản đã được thu/ghi nhận vào sổ, chưa gửi hồ sơ quyết toán và chính sách cho phép hủy toàn bộ không mất phí.

| Bên chịu phí | Trước hủy | Điều chỉnh hợp lệ khi hủy toàn bộ | Nghĩa vụ ròng sau điều chỉnh |
|---|---:|---:|---:|
| Bên bảo hiểm giả lập | 360.000 | -360.000 | 0 |
| Người bệnh | 240.000 | -240.000 | 0 |
| Tổng | 600.000 | -600.000 | 0 |

Đây không phải tỷ lệ quyền lợi bảo hiểm thực tế. Số tiền hoàn trả hoặc bù trừ cho từng bên phải theo trạng thái thu và thỏa thuận thực tế, không trả cả 600.000 đồng cho người bệnh chỉ vì họ là người yêu cầu hủy. Sổ phải tách nghĩa vụ đã điều chỉnh, khoản tiền chờ hoàn và khoản đã hoàn xong.

Về năng lực, trả đúng một chỗ của LH-301 sau khi việc hủy lịch và giải phóng tài nguyên có hiệu lực. Khoản hoàn tiền có thể còn chờ xử lý; nếu chính sách cho phép mở lại ngay khi hủy hợp lệ, không cần chờ tiền hoàn về tài khoản. Ngược lại, một thông báo hoàn tiền không đủ để tự hủy lịch hoặc trả chỗ.

Nếu chỉ định đã bắt đầu, có chi phí không hoàn lại, đã quyết toán hoặc lịch liên quan gồm nhiều dịch vụ, không áp dụng nguyên vẹn ví dụ này. Phải đưa vào nhánh ngoại lệ theo chính sách được duyệt, không xóa khoản thu hay tự coi toàn bộ nguồn lực còn trống.

### 8.3. Điều chỉnh kết quả đã phát hành

Kết quả KQ-401 phiên bản 1 đã phát hành thuộc một chỉ định đã thực hiện. Khi có yêu cầu điều chỉnh hợp lệ, hệ thống lưu phiên bản 2, lý do, tác nhân, thời điểm và liên kết tới bản bị thay thế. Bản cũ không bị xóa âm thầm; quyền xem lịch sử và thông báo cho bên liên quan theo quy trình được cấp phép.

Việc sửa kết quả không làm dịch vụ trở thành “chưa thực hiện”, không hoàn lại chỗ đã dùng và không tự sinh khoản hoàn tiền. Nếu quy trình được duyệt yêu cầu thực hiện lại một công việc có chiếm nguồn lực, đó phải là nhu cầu riêng được tạo và phân bổ rõ ràng. Không tự đặt thêm lịch dựa vào nội dung kết quả.

## 9. Kiểm chứng bằng kịch bản giả lập

Các kịch bản dưới đây độc lập, trừ khi có ghi rõ kế thừa dữ liệu. Không cộng chỗ hoặc khoản tiền giữa các ca.

| Mã | Dữ liệu và thao tác | Kết quả mong đợi |
|---|---|---|
| CAP-01 | Dùng đúng dữ kiện ca CS-A tại 07:50. | Danh nghĩa 24, khả dụng 19, đã phát hành 16, còn đặt 4. Truy vết được từng khoảng bị chặn và từng chỗ dự phòng. |
| CAP-02 | Trong CAP-01, bỏ nguồn lực bắt buộc của B khỏi một khung chưa có lịch xác nhận. | Khung đó không nhận đặt, kể cả phòng vẫn hiển thị mở cửa. Nếu khung là dự phòng thì giảm phần dự phòng, không trừ nhầm kho công khai. |
| CAP-03 | Còn một chỗ T; hai giao dịch từ quầy và website cùng nhận chỗ. | Chỉ một giao dịch được tạm giữ/xác nhận; giao dịch còn lại nhận trạng thái không còn chỗ. Không có kho âm. |
| CAP-04 | Lượt tạm giữ ở một khung tương lai hết hạn; tác vụ hết hạn chạy hai lần. | Trả đúng một chỗ. Xác nhận tới muộn phải kiểm tra lại; không khôi phục quyền giữ cũ một cách vô điều kiện. |
| CAP-05 | Trước ca, tại 07:55, phát hành thêm một chỗ dự phòng A theo phê duyệt; các dữ kiện khác như CAP-01. | Khả dụng 19, dự phòng 2, đã phát hành 17, còn đặt 5. Có người phê duyệt, lý do và phiên bản mới. |
| CAP-06 | Một người dùng NB-101 và NB-102 đặt hai lịch trùng giờ trên hai nguồn lực khác nhau; sau xác minh tiến hành gộp hồ sơ. | Phát hiện trùng sau gộp; hai lịch vẫn chiếm hai chỗ cho tới khi xử lý. Không tự xóa lịch hoặc trả hai chỗ. |
| CAP-07 | Hủy hợp lệ LH-301/CD-301 chưa thực hiện theo ví dụ 600.000 đồng. Thông báo xử lý hủy được gửi lại. | Trả đúng một chỗ nếu còn đủ điều kiện mở lại. Điều chỉnh 360.000 cho bên bảo hiểm và 240.000 cho người bệnh, không lặp khoản điều chỉnh hay khoản hoàn. |
| CAP-08 | Điều chỉnh KQ-401 từ phiên bản 1 sang 2 theo quyền đã cấp. | Giữ lịch sử kết quả; số chỗ không đổi; không tự đổi trạng thái thực hiện hoặc sổ thu. |
| CAP-09 | Đóng nguồn lực tại một khung đã có lịch xác nhận. | Hiển thị xung đột cam kết, chặn nhận lịch mới tại phần bị ảnh hưởng; không âm thầm xóa lịch hay coi việc đóng lịch là đã thông báo cho người bệnh. |
| CAP-10 | Nhân viên đặt lịch thử tăng hạn mức hoặc đọc lịch sử kết quả ngoài phạm vi. | Từ chối theo quyền; không thay đổi kho; lưu dấu vết truy cập/thao tác theo chính sách. |

Khi kiểm chứng, nên chụp trạng thái trước/sau của lịch nguồn lực, hạn mức, lịch hẹn, lượt tạm giữ và các liên kết liên quan. Chỉ xem tổng số trên màn hình là chưa đủ để chứng minh chỗ được tạo hoặc trả đúng nguyên nhân.

## 10. Đọc báo cáo mà không đánh tráo ý nghĩa

Các chỉ số cần có mẫu số và mốc thời gian rõ ràng:

- **Tỷ lệ phát hành:** hạn mức đã phát hành / năng lực khả dụng, cùng đơn vị và phạm vi.
- **Tỷ lệ lịch xác nhận trên hạn mức đã phát hành:** chỉ tính lịch xác nhận còn hiệu lực tại mốc chốt; không gộp lượt tạm giữ vào số lịch xác nhận.
- **Tỷ lệ chiếm kho tức thời:** lịch xác nhận cộng lượt tạm giữ còn hiệu lực / hạn mức đã phát hành, khi các nhóm trạng thái đã được xác định không trùng nhau.
- **Tải thực tế:** thời gian nguồn lực thực sự bị chiếm dụng / thời gian nguồn lực khả dụng theo định nghĩa đã duyệt. Không suy ra trực tiếp từ số lịch đặt.
- **Nhu cầu chưa phục vụ:** số yêu cầu không tìm được khung phù hợp hoặc nằm chờ; cần loại trừ lượt tìm kiếm lặp theo quy tắc thống kê. Đây không phải số chỗ đang bị chiếm.

Với ảnh chụp CS-A tại 07:50:

```text
Tỷ lệ phát hành:                       16/19 ≈ 84,2%
Lịch xác nhận / hạn mức đã phát hành:   11/16 = 68,75%
Chiếm kho tức thời:                    12/16 = 75%
```

Không thể kết luận tải phục vụ thực tế là 75% vì ca chưa bắt đầu. Cũng không được dùng mẫu số 24 để đánh giá mức lấp đầy kho đã phát hành mà không ghi rõ đang so với công suất danh nghĩa.

Nếu mẫu số bằng 0, cần hiển thị không áp dụng hoặc trạng thái tương đương, không coi là 0% một cách mặc định. Khi chính sách hoặc lịch nguồn lực thay đổi, báo cáo lịch sử phải cho biết dùng phiên bản tại thời điểm chốt hay phiên bản điều chỉnh; không thay mẫu số quá khứ mà không giải thích.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
|---|---|---|
| Hiển thị còn 13 chỗ từ `24 - 11` của CS-A. | Lấy công suất lý thuyết làm kho bán, bỏ qua khoảng dừng, dự phòng và tạm giữ; có thể nhận vượt. | Đối chiếu cùng mốc: `24 - 5 - 3 - 11 - 1 = 4`; kiểm tra tiếp khung và nguồn lực trước khi nhận. |
| Mỗi kênh tự có 16 chỗ độc lập. | Nhân ba cùng một nguồn cung khi website, quầy và tổng đài cùng nhận; tổng cam kết vượt lịch nguồn lực. | Dùng một kho chung hoặc các kho con có tổng không vượt 16; mỗi giao dịch nhận/trả cập nhật nhất quán. |
| Chuyển tạm giữ sang xác nhận lại trừ thêm một chỗ. | Coi chuyển trạng thái là cam kết mới, làm báo hết chỗ giả; chạy hết hạn lặp còn có thể trả thừa. | Liên kết cùng cam kết tài nguyên, chỉ chuyển trạng thái; trả chỗ bằng sự kiện giải phóng có kiểm soát chống lặp. |
| Đủ 20 phút trống cộng dồn thì nhận lịch 20 phút. | Khoảng trống có thể rời nhau hoặc không đồng thời trên các nguồn lực; không có khoảng liên tục thực sự. | Lấy giao của các khoảng đủ nguồn lực, rồi tìm đoạn liên tục đủ thời lượng, gồm phần chuyển tiếp nếu có. |
| Gộp NB-101/NB-102 thì tự xóa một lịch và cộng một chỗ. | Gộp định danh bị nhầm với hủy cam kết; mất lịch sử và có thể trả chỗ đang dùng. | Giữ mã cũ và liên kết, chạy lại phát hiện trùng; chỉ trả đúng chỗ sau khi một lịch được hủy hợp lệ. |
| Nhận thông báo hoàn tiền thì tự mở lại chỗ hoặc trả cả tiền cho người bệnh. | Trộn sổ tài chính với trạng thái thực hiện; có thể bán lại nguồn lực chưa giải phóng và hoàn sai bên chịu phí. | Kiểm tra hủy lịch/chỉ định, nguồn lực và điều kiện mở lại riêng; điều chỉnh từng bên bảo hiểm/người bệnh và theo dõi chờ hoàn/đã hoàn. |
| Sửa KQ-401 rồi đưa dịch vụ về chưa thực hiện để tăng kho. | Xóa ý nghĩa công việc đã làm và dấu vết kết quả, tạo tồn kho giả. | Tạo phiên bản kết quả có lưu vết theo quyền; số chỗ đã dùng không đổi, nhu cầu làm lại nếu có phải được phân bổ riêng. |

## Bài thực hành

Các bài độc lập, dùng chính sách giả lập đã nêu trong từng đề. Không cộng dữ liệu giữa các bài và không suy các tỷ lệ phí thành quyền lợi bảo hiểm thực tế.

### Bài 1. Lập bảng bốn lớp năng lực

Cơ sở CS-B có một dây chuyền, ngày D ca 13:00–16:00; mỗi lịch S01 chiếm 20 phút. Lịch đã duyệt chặn 14:00–14:20 và 15:40–16:00. Các nguồn lực còn lại đủ; mọi mốc khớp lưới 20 phút. Tại 12:30 có 1 chỗ khả dụng giữ dự phòng chưa phát hành, 3 lịch xác nhận và 1 lượt giữ còn hiệu lực trong phần đã phát hành, không chồng nhau; không có khóa bán khác.

**Đầu ra:** Lập bảng phút và chỗ danh nghĩa, khả dụng, đã phát hành, còn nhận đặt; ghi một đẳng thức đối chiếu toàn bộ phần khả dụng và giải thích tại sao không lấy danh nghĩa trừ riêng lịch xác nhận.

### Bài 2. Kiểm tra tính liên tục trên nhiều nguồn lực

Dịch vụ S03 cần đồng thời một phòng, một nhân sự và một thiết bị trong 20 phút liên tục, không cần chuyển tiếp. Trong ngày D, phòng trống 09:00–10:00; nhân sự trống 09:00–09:10, 09:20–09:30 và 09:40–10:00; thiết bị trống 09:10–09:30 và 09:40–09:50. Các khoảng ngoài danh sách đều không khả dụng. Không có lịch chiếm chỗ hoặc hạn mức cản trở.

**Đầu ra:** Liệt kê các khoảng giao đủ ba nguồn lực và kết luận có nhận được S03 không. Sau đó chỉ mở rộng khoảng thiết bị 09:40–09:50 thành 09:40–10:00, giữ các điều kiện khác; xác định một khung hợp lệ và giải thích sự khác nhau giữa tổng phút trống với khung đặt được.

### Bài 3. Gộp hồ sơ rồi cạnh tranh chỗ vừa trả

Tại 09:00 ngày D, NB-301 và NB-302 được xác minh là cùng một người. LH-A dùng dây chuyền A lúc 10:00–10:20, LH-B dùng dây chuyền B cùng giờ; cả hai đã xác nhận, chiếm hết hai chỗ đã phát hành của khung. Theo chính sách giả lập, cùng người không được có hai lịch S01 trùng giờ; không có ngoại lệ. Cán bộ có quyền gộp hồ sơ, giữ NB-301 làm mã chuẩn; người có quyền sau đó phê duyệt hủy LH-B trước phục vụ. Chưa có lượt khám, chỉ định hoặc khoản thu; dây chuyền B vẫn mở. Ngay khi LH-B hủy có hiệu lực, hai yêu cầu mới G1/G2 của hai người khác nhau cùng nhận đúng chỗ B vừa trả.

**Đầu ra:** Viết chuỗi trạng thái và số chỗ còn nhận ở ba mốc: sau gộp, sau hủy LH-B, sau cạnh tranh G1/G2. Nêu các liên kết/nhật ký cần giữ và ít nhất hai tiêu chí Given–When–Then chứng minh gộp không tự trả chỗ, cạnh tranh không tạo hai lượt giữ.

### Bài 4. Nghiệm thu hủy đã thu tiền và sửa kết quả

Ca giả lập CS-C có hạn mức phát hành 4 chỗ, cả 4 đã xác nhận, không có lượt giữ và không còn dự phòng. Hiện là 09:00 ngày D. Một trong bốn lịch là LH-C lúc 11:00–11:20, liên kết CD-C chưa tiếp nhận/chưa thực hiện/chưa có kết quả; tất cả nguồn lực của lịch có thể giải phóng. Chính sách được duyệt cho phép hủy toàn bộ không mất phí và mở lại ngay sau hủy hợp lệ, không phải chờ hoàn tiền. Dịch vụ 800.000 đồng: bên bảo hiểm giả lập chịu 500.000, người bệnh chịu 300.000; cả hai khoản đã thu/ghi nhận, chưa quyết toán. Ba lịch còn lại không đổi. Thông báo hủy hợp lệ tới hai lần; khoản hoàn đang chờ xử lý.

Đồng thời, một yêu cầu độc lập sửa KQ-Z phiên bản 1 của dịch vụ đã hoàn tất ngày D-1 thành phiên bản 2 được phê duyệt, không yêu cầu công việc mới. Nhân viên đặt lịch chỉ được đặt/xem dữ liệu tối thiểu; điều phối có quyền hủy lịch; viện phí có quyền điều chỉnh khoản thu; vai trò chuyên môn có quyền sửa kết quả; không vai trò nào tự có mọi quyền của các vai trò còn lại.

**Đầu ra:** Thiết kế kết quả nghiệm thu gồm: (a) số chỗ sau hủy và sau thông báo lặp; (b) bảng điều chỉnh nghĩa vụ từng bên và trạng thái hoàn; (c) trạng thái/dấu vết KQ-Z và tác động đến kho; (d) bảng cho phép/từ chối ít nhất bốn thao tác theo các vai trò trên. Giải thích vì sao hoàn tiền đang chờ không ngăn mở lại trong đúng chính sách đề bài.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1:**

| Lớp năng lực tại 12:30 | Phút theo cấu hình S01 | Số chỗ 20 phút |
|---|---:|---:|
| Danh nghĩa | 180 | 9 |
| Khả dụng | 140 | 7 |
| Đã phát hành | 120 | 6 |
| Còn nhận đặt | 40 | 2 |

Hai khoảng chặn không chồng nhau chiếm 40 phút, còn 140 phút tức 7 chỗ khả dụng. Giữ dự phòng 1 nên phát hành 6; còn nhận `6 - 3 - 1 = 2` chỗ. Đối chiếu `7 = 1 dự phòng + 3 xác nhận + 1 tạm giữ + 2 còn nhận`. Các phút phát hành/còn nhận là quy đổi cho các chỗ S01 đồng nhất, không phải thời gian làm việc mới. Lấy `9 - 3 = 6` làm số còn đặt đã bỏ qua 2 chỗ không khả dụng, 1 dự phòng và 1 tạm giữ.

**Bài 2:** Giao ban đầu là `[09:20,09:30)` và `[09:40,09:50)`, mỗi đoạn 10 phút. Không có đoạn 20 phút liên tục nên chưa nhận được S03, dù tổng giao là 20 phút. Khi mở rộng thiết bị, giao thứ hai thành `[09:40,10:00)`; có thể nhận một lịch bắt đầu 09:40. Không được ghép hai đoạn rời thành một lần phục vụ liên tục.

**Bài 3:** Sau gộp: 2 lịch vẫn xác nhận, còn 0 chỗ; NB-302 được giữ dưới dạng định danh cũ/liên kết tới NB-301, không xóa lịch. Sau hủy hợp lệ LH-B: LH-A vẫn giữ A, B được trả một lần, còn 1 chỗ. Sau hai yêu cầu cạnh tranh: tối đa một lượt giữ hợp lệ chiếm B, còn 0 chỗ khi một yêu cầu thành công; yêu cầu kia bị từ chối nhận khung. Nhật ký cần người gộp/phê duyệt hủy, thời điểm, lý do, mã trước/sau, các lịch liên quan và mã chống lặp nhận/trả.

- Given hai lịch đang chiếm hai dây chuyền, When gộp NB-302 vào NB-301, Then vẫn hai cam kết và kho bằng 0, đồng thời có cảnh báo trùng theo định danh chuẩn.
- Given LH-B hủy có hiệu lực và B còn mở, When G1/G2 cùng nhận B, Then tổng lượt giữ thành công bằng 1 và không có lịch bị tạo vượt; gửi lại hủy không trả thêm chỗ.

**Bài 4:**

- Sau hủy có hiệu lực: 3 lịch xác nhận, 0 giữ, 1 chỗ còn nhận; `4 = 3 + 0 + 1`. Lặp thông báo hủy vẫn còn 1, vì cùng một cam kết chỉ được giải phóng một lần. Nguồn lực đã đủ điều kiện và chính sách cho mở ngay nên không cần chờ hoàn xong.
- Điều chỉnh nghĩa vụ theo bảng dưới; các khoản đã thu vẫn chờ hoàn/bù trừ theo từng bên, chưa được đánh dấu đã hoàn. Không trả 800.000 cho riêng người bệnh và không điều chỉnh lần hai khi nhận lại thông báo.
- KQ-Z v2 liên kết v1, giữ v1 cùng lý do, tác nhân, thời điểm và phê duyệt theo quy trình. Dịch vụ ngày D-1 vẫn hoàn tất; sửa kết quả không làm đổi kho 1 chỗ của ca CS-C hoặc tự sinh hoàn tiền.

| Bên chịu phí | Nghĩa vụ trước hủy | Điều chỉnh | Nghĩa vụ ròng | Tiền chờ hoàn/bù trừ | Đã hoàn |
|---|---:|---:|---:|---:|---:|
| Bên bảo hiểm giả lập | 500.000 | -500.000 | 0 | 500.000 | 0 |
| Người bệnh | 300.000 | -300.000 | 0 | 300.000 | 0 |
| Tổng | 800.000 | -800.000 | 0 | 800.000 | 0 |

| Vai trò / thao tác kiểm thử | Kết quả mong đợi và lý do |
|---|---|
| Điều phối hủy LH-C đúng điều kiện | Cho phép; ghi lịch hủy và giải phóng tài nguyên, không tự ghi khoản hoàn đã xong. |
| Viện phí điều chỉnh nghĩa vụ 500.000/300.000 | Cho phép theo quyền tài chính; không tự sửa kết quả hay trạng thái thực hiện. |
| Vai trò chuyên môn ghi KQ-Z v2 theo phê duyệt | Cho phép, có lưu vết; không trả chỗ đã dùng của D-1. |
| Nhân viên đặt lịch đọc lịch sử KQ-Z ngoài phạm vi | Từ chối; dữ liệu cần cho nhận chỗ không bao gồm toàn bộ kết quả. |
| Nhân viên đặt lịch tự tăng hạn mức 4 lên 5 | Từ chối; không có quyền hoặc nguồn phê duyệt tăng cung. |

</details>

## Câu hỏi tự kiểm tra

1. Với CS-A tại 07:50, có thể hứa nhận thêm 13 lịch vì 24 trừ 11 bằng 13 không? Nêu các phần chênh lệch.
2. Một dây chuyền có 200 phút; S01 dùng 20 phút, S02 dùng 40 phút. Phương án 7 lịch S01 và 2 lịch S02 có đáp ứng giới hạn tải không? Nếu đủ tổng phút thì đã chắc chắn xếp lịch được chưa?
3. Trong CAP-01, lượt tạm giữ duy nhất hết hạn trước ca và không có sự kiện khác. Số chỗ còn nhận đặt là bao nhiêu? Công suất danh nghĩa có đổi không?
4. Hai hồ sơ được xác minh là cùng một người và được gộp, mỗi hồ sơ có một lịch xác nhận trùng giờ. Có được tăng kho thêm một chỗ ngay sau gộp không?
5. Khi hủy dịch vụ đã thu tiền, vì sao cần kiểm tra riêng việc trả chỗ và việc hoàn tiền cho từng bên?
6. Việc sửa kết quả đã phát hành có phải bằng chứng để trả lại một chỗ S01 không?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Không. Chỉ còn 4 chỗ. Chênh lệch gồm 5 chỗ không khả dụng, 3 chỗ dự phòng chưa phát hành và 1 lượt tạm giữ còn hiệu lực.
2. Không: `7 × 20 + 2 × 40 = 220`, vượt 200 phút. Với phương án không vượt tải, vẫn cần kiểm tra khoảng liên tục và đủ nguồn lực theo thời gian.
3. Còn 5 chỗ nếu lượt giữ được giải phóng đúng một lần và khung vẫn mở nhận đặt. Công suất danh nghĩa vẫn là 24, năng lực khả dụng vẫn là 19.
4. Không. Gộp định danh không tự hủy một cam kết tài nguyên. Cần xử lý lịch trùng có lưu vết và chỉ trả chỗ sau hủy hợp lệ.
5. Vì chỗ phụ thuộc lịch nguồn lực và trạng thái thực hiện, còn hoàn tiền phụ thuộc nghĩa vụ, khoản đã thu, bên chịu phí và quyền phê duyệt. Không bên nào thay thế hoàn toàn bên kia.
6. Không. Điều chỉnh kết quả giữ lịch sử của một dịch vụ đã thực hiện; nếu có công việc mới chiếm nguồn lực, phải được tạo và phân bổ riêng theo quy trình được duyệt.

</details>

## Checklist nghiệm thu

- [ ] Báo cáo ghi đủ dịch vụ, địa điểm, ngày/ca, đơn vị, mốc chốt, múi giờ và phiên bản chính sách/lịch nguồn lực.
- [ ] Tái tính được danh nghĩa, khả dụng, đã phát hành và còn nhận từ dữ liệu nguồn; các nhóm trong phép đối chiếu không trùng nhau.
- [ ] Mỗi khung mở có đủ toàn bộ nguồn lực trong khoảng liên tục; đã xét biên thời gian, thời gian chuyển tiếp và khoảng dừng chồng lấn.
- [ ] Quỹ dự phòng tách khỏi lượt tạm giữ; mở dự phòng chỉ chuyển phân bổ sau phê duyệt và không phát hành khung đã qua.
- [ ] Giao dịch đồng thời qua các kênh không nhận cùng chỗ cuối hai lần; kho chung/kho con không nhân bản cung.
- [ ] Xác nhận từ tạm giữ không trừ thêm; hết hạn, hủy và thông báo lặp không trả thêm; xác nhận muộn được kiểm tra lại.
- [ ] Gộp hồ sơ giữ định danh cũ và liên kết; phát hiện lịch trùng nhưng không tự hủy lịch, lượt khám hoặc chỉ định.
- [ ] Hủy dịch vụ đã thu tiền kiểm tra riêng nguồn lực, trạng thái thực hiện, nghĩa vụ từng bên và trạng thái chờ hoàn/đã hoàn.
- [ ] Điều chỉnh kết quả giữ các phiên bản và dấu vết; không tự đổi dịch vụ về chưa thực hiện, tăng chỗ hoặc hoàn tiền.
- [ ] Thử cả quyền được phép và bị từ chối; màn hình còn chỗ công khai không lộ người đã đặt hay thông tin kết quả.
- [ ] Khi đóng nguồn lực đã có cam kết, xuất được danh sách xung đột theo quyền và chặn nhận mới; không âm thầm xóa lịch xác nhận.
- [ ] Chỉ số dùng mẫu số đúng và xử lý mẫu số 0; ảnh chụp trước ca không bị gọi là tải phục vụ thực tế.

## Kết luận

Công suất danh nghĩa trả lời cơ sở có thể đạt tới đâu trong những giả định lý thuyết; năng lực khả dụng trả lời hiện có đủ điều kiện vận hành bao nhiêu; hạn mức phát hành trả lời cơ sở cho phép đặt bao nhiêu; số chỗ còn nhận đặt trả lời một giao dịch mới có thể lấy gì ngay lúc này. Bốn con số phải giải thích được bằng cùng phạm vi, đơn vị, thời điểm và phiên bản chính sách.

Phân tích đúng không chỉ là tính ra một tổng số. Cần chứng minh từng lịch có đủ nguồn lực, các kênh không nhận trùng một chỗ, thay đổi hồ sơ không làm mất cam kết, hủy dịch vụ không làm lẫn sổ tiền với kho chỗ, và điều chỉnh kết quả không xóa dấu vết của công việc đã thực hiện.

## Tài liệu tham khảo

Các nguồn HL7 dưới đây dùng để đối chiếu khái niệm và mô hình dữ liệu trao đổi, không quy định công suất, thời lượng phục vụ, tỷ lệ bảo hiểm, mức dự phòng hay quyền phê duyệt của một cơ sở. Các giá trị và chính sách trong bài vẫn là giả lập; một ánh xạ FHIR thực tế cần được đặc tả riêng, không mặc định một chỗ bằng một Slot hoặc một lượt giữ bằng một trạng thái FHIR cụ thể.

1. [HL7 FHIR R5 — Schedule, Scope and Usage](https://hl7.org/fhir/R5/schedule.html): Tra cứu lịch khả dụng của nguồn lực, kiểm tra nhiều lịch liên quan và việc tách thông tin lịch nguồn lực khỏi chi tiết lịch hẹn để hỗ trợ quyền riêng tư.
2. [HL7 FHIR R5 — Slot, Scope and Usage và Resource Content](https://hl7.org/fhir/R5/slot.html): Tra cứu khoảng thời gian, các trạng thái bận/trống, phần dành cho mục đích riêng và trường hợp một khoảng có nhiều chỗ; không suy quy tắc nhận vượt từ việc tồn tại trường `overbooked`.
3. [HL7 FHIR R5 — Appointment, Basic Workflow](https://hl7.org/fhir/R5/appointment.html): Tra cứu lịch hẹn khác lượt khám và bước kiểm tra khả dụng; khung được báo trống không bảo đảm yêu cầu đặt sẽ được chấp nhận vì còn các điều kiện nghiệp vụ khác.
