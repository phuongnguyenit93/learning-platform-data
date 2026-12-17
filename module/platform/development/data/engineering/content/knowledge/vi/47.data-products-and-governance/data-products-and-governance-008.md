# Đo giá trị bằng mức sử dụng, độ tin cậy và kết quả nghiệp vụ

## 1. Giá trị của sản phẩm dữ liệu cần được chứng minh bằng chuỗi bằng chứng

Một bảng được làm mới mỗi giờ, một dashboard có nhiều lượt xem hoặc một pipeline luôn báo thành công đều chưa đủ để kết luận rằng sản phẩm dữ liệu tạo ra giá trị. Trong chương **Sản phẩm và quản trị**, đo lường cần trả lời ba câu hỏi nối tiếp:

1. **Có được sử dụng đúng việc không?** Người hoặc hệ thống đích có đưa dữ liệu vào quy trình ra quyết định hay vận hành không?
2. **Có đủ tin cậy cho việc đó không?** Dữ liệu có đến đúng hạn, đủ phạm vi và đúng quy tắc nghiệp vụ để sử dụng không?
3. **Có thay đổi kết quả không?** Quyết định có tốt hơn, công việc có nhanh hơn hoặc chi phí có giảm so với một phương án đối chứng hợp lý không?

Với phạm vi DATA_ENGINEERING, đối tượng đo không chỉ là giao diện báo cáo. Nó có thể là bảng tổng hợp trong kho dữ liệu, tập dữ liệu trên lakehouse, luồng sự kiện thời gian thực, mô hình dbt hoặc đầu ra Spark được nhiều đội sử dụng. Việc điều phối tác vụ, kiểm tra chất lượng và theo dõi nguồn gốc dữ liệu cung cấp bằng chứng vận hành cho sản phẩm đó.

Một chuỗi giá trị có thể được mô tả như sau:

```mermaid
flowchart LR
    A[Thu thập và biến đổi] --> B[Dữ liệu đủ tin cậy]
    B --> C[Được dùng trong quy trình đích]
    C --> D[Quyết định hoặc hành động thay đổi]
    D --> E[Kết quả nghiệp vụ cải thiện]
    F[Chi phí và rủi ro] --> G[Đánh giá giá trị ròng]
    E --> G
```

Mỗi mũi tên là một giả thuyết cần kiểm chứng. Dữ liệu tin cậy chưa chắc được dùng; được dùng chưa chắc thay đổi hành động; hành động thay đổi chưa chắc là nguyên nhân của kết quả tốt hơn.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Chọn chỉ số sử dụng phù hợp với nhóm người tiêu thụ và tần suất nghiệp vụ.
- Định nghĩa chỉ số độ tin cậy từ góc nhìn đầu ra có thể sử dụng.
- Liên kết chỉ số sản phẩm với kết quả nghiệp vụ mà không nhầm tương quan với tác động.
- Thiết kế dữ liệu đo lường có mẫu số, nguồn và chủ sở hữu rõ ràng.
- Đọc bảng chỉ số để quyết định cải thiện, mở rộng hoặc ngừng một sản phẩm dữ liệu.

## 2. Bắt đầu từ quyết định cần hỗ trợ

Trước khi chọn chỉ số, hãy viết một mô tả ngắn:

> Sản phẩm cung cấp dữ liệu gì, cho ai, để thực hiện hành động nào, vào thời điểm nào và với giới hạn rủi ro nào?

Ví dụ xuyên suốt bài là sản phẩm **Gợi ý bổ sung tồn kho hằng ngày** của một chuỗi bán lẻ giả định:

| Thành phần | Định nghĩa trong ví dụ |
|---|---|
| Người tiêu thụ | Nhân viên bổ sung hàng tại các cửa hàng đủ điều kiện |
| Đầu ra | Danh sách mặt hàng cần bổ sung, lượng đề xuất và lý do |
| Nguồn | Bán hàng, tồn kho, hàng đang vận chuyển và danh mục mặt hàng |
| Xử lý | Thu thập theo lô, Spark chuẩn hóa dữ liệu, dbt xây dựng bảng phục vụ |
| Cửa sổ phục vụ | Có bản dữ liệu đạt chuẩn trước 07:00 theo múi giờ nghiệp vụ |
| Hành động đích | Nhân viên xem và xử lý đề xuất trước khi gửi đơn bổ sung |
| Kết quả mong muốn | Giảm thiếu hàng, không làm tăng tồn kho vượt ngưỡng |
| Chủ sở hữu | Một người chịu trách nhiệm sản phẩm; đội dữ liệu chịu trách nhiệm vận hành |

Trong ví dụ này, “xử lý đề xuất” có thể là chấp nhận, điều chỉnh hoặc từ chối có lý do. Không nên chỉ đếm thao tác chấp nhận: một đề xuất không phù hợp bị từ chối đúng cũng là sử dụng có ý nghĩa. Ngược lại, mở trang rồi đóng ngay chưa chứng minh dữ liệu đã hỗ trợ công việc.

Các con số và ngưỡng trong bài là giả định học tập, không phải chuẩn mặc định cho mọi doanh nghiệp.

## 3. Ba lớp chỉ số và các rào chắn

### 3.1. Lớp sử dụng: ai sử dụng và sử dụng để làm gì?

Chỉ số sử dụng đo khả năng sản phẩm đi vào quy trình đích:

- Số cửa hàng hoặc đội sử dụng có ý nghĩa trong kỳ.
- Tỷ lệ đơn vị đủ điều kiện đã thực hiện hành động đích.
- Tỷ lệ tiếp tục sử dụng của cùng một nhóm sau các kỳ.
- Thời gian từ khi được cấp quyền đến lần đầu hoàn tất công việc.
- Số quy trình tự động thực sự phụ thuộc vào đầu ra.

Lượt truy vấn, số byte đọc và lượt xem vẫn hữu ích để hiểu tải hệ thống hoặc chi phí. Tuy nhiên, chúng có thể tăng vì truy vấn lặp, lỗi retry, kiểm thử hoặc dashboard tự refresh. Không nên mặc định coi chúng là mức tăng giá trị.

### 3.2. Lớp độ tin cậy: người tiêu thụ có dùng được đầu ra không?

Độ tin cậy bao gồm:

- Đến đúng hạn so với thời điểm nghiệp vụ cần dữ liệu.
- Đủ bản ghi hoặc phân vùng bắt buộc.
- Đạt quy tắc chất lượng quan trọng.
- Có thể truy cập bằng quyền hợp lệ.
- Có định nghĩa và nguồn gốc đủ rõ để diễn giải đúng.

Một lịch chạy thành công nhưng thiếu dữ liệu một vùng vẫn có thể là một lần giao thất bại. Ngược lại, một tác vụ nội bộ retry rồi phục hồi trước hạn không nhất thiết làm hỏng lần giao cho người tiêu thụ.

### 3.3. Lớp kết quả nghiệp vụ: điều gì thay đổi?

Chỉ số kết quả phải gắn với vấn đề cụ thể:

- Tỷ lệ thiếu hàng.
- Thời gian hoàn tất đối soát.
- Thời gian xử lý một hồ sơ.
- Tỷ lệ giao đúng cam kết.
- Giá trị tổn thất tránh được hoặc biên lợi nhuận tăng thêm.

Kết quả thường đến chậm hơn chỉ số sử dụng và có nhiều yếu tố tác động. Vì vậy, cần ghi rõ bằng chứng hiện tại mới ở mức giả thuyết, quan sát hay ước lượng tác động.

### 3.4. Rào chắn: kết quả tốt ở một phía có gây hại ở phía khác?

Rào chắn là các chỉ số không được xấu đi quá mức khi tối ưu mục tiêu chính.

Ví dụ, giảm thiếu hàng nhưng tăng mạnh hàng hủy vì hết hạn không phải kết quả tốt. Những rào chắn có thể gồm:

- Số ngày tồn kho, tỷ lệ hàng hủy và lượng vốn bị giữ trong tồn kho.
- Tỷ lệ đề xuất cần sửa thủ công.
- Sự cố quyền truy cập và dữ liệu nhạy cảm.
- Chi phí xử lý trên một đơn vị công việc có ý nghĩa.
- Thời gian nhân viên phải dành để kiểm tra lại dữ liệu.

Một chỉ số chính giúp tập trung, nhưng luôn cần chỉ số chẩn đoán và rào chắn để tránh tối ưu sai mục tiêu.

## 4. Định nghĩa mức sử dụng sao cho không đánh lừa

### 4.1. Đơn vị đo phải khớp với đơn vị tạo giá trị

Có thể đếm người dùng, tài khoản dịch vụ, đội, cửa hàng, quy trình hoặc sản phẩm hạ nguồn. Mỗi lựa chọn trả lời một câu hỏi khác nhau.

| Sản phẩm dữ liệu | Đơn vị nên cân nhắc | Sự kiện sử dụng có ý nghĩa |
|---|---|---|
| Bảng phục vụ bổ sung hàng | Cửa hàng trong một ngày nghiệp vụ | Hoàn tất xem xét và gửi quyết định bổ sung |
| API kiểm tra gian lận | Giao dịch đủ điều kiện | Quy trình quyết định nhận và dùng kết quả hợp lệ |
| Tập dữ liệu nghiên cứu | Nhóm phân tích hoặc dự án | Dùng dữ liệu trong phân tích có đầu ra được nghiệm thu |
| Bảng đóng sổ tháng | Đơn vị kế toán trong kỳ | Hoàn tất đối soát dựa trên phiên bản đã chứng nhận |

Một sản phẩm phục vụ đóng sổ hằng tháng không cần người dùng hoạt động hằng ngày. Hãy đo theo nhịp công việc, không áp dụng máy móc DAU hay WAU.

Với sản phẩm máy dùng, tách tài khoản dịch vụ khỏi người dùng. Mười nghìn lệnh gọi của cùng một tác vụ retry không có nghĩa là mười nghìn người tiêu thụ mới.

### 4.2. Mẫu số cần là tập đủ điều kiện

Định nghĩa:

```text
Tỷ lệ sử dụng có ý nghĩa
= Số đơn vị đủ điều kiện có hành động đích hợp lệ trong kỳ
  / Tổng số đơn vị đủ điều kiện trong cùng kỳ
```

Ví dụ, 120 cửa hàng được triển khai nhưng chỉ 100 cửa hàng có quy trình bổ sung hàng phù hợp trong kỳ. Nếu 72 trong số 100 cửa hàng hoàn tất hành động đích ít nhất một lần, tỷ lệ sử dụng là:

```text
72 / 100 = 72%
```

Không dùng 120 làm mẫu số nếu 20 cửa hàng ngoài phạm vi nghiệp vụ đã được xác định trước kỳ đo. Cũng không được loại cửa hàng đang gặp lỗi truy cập khỏi mẫu số sau khi thấy số liệu thấp: đó là vấn đề cần được đo, không phải lý do làm biến mất người chưa sử dụng.

Lưu danh sách đủ điều kiện theo thời gian để có thể tính lại kết quả lịch sử. Đừng dùng danh sách cửa hàng hiện tại để diễn giải một kỳ đã qua.

### 4.3. Phân biệt tiếp cận, kích hoạt, sử dụng và duy trì

Một phễu đo có thể gồm:

1. Đủ điều kiện.
2. Đã được cấp quyền.
3. Đã thấy đầu ra hợp lệ đầu tiên.
4. Đã hoàn tất hành động đích đầu tiên.
5. Tiếp tục hoàn tất hành động ở các kỳ tiếp theo.

Nếu số cửa hàng được cấp quyền cao nhưng số hoàn tất hành động thấp, nguyên nhân có thể là khó sử dụng, sai thời điểm, chưa đào tạo hoặc dữ liệu không phù hợp. Không thể kết luận ngay là pipeline cần chạy nhanh hơn.

**Duy trì sử dụng** cần theo dõi một cohort cố định, tức nhóm bắt đầu sử dụng trong cùng một giai đoạn. Ví dụ, trong 50 cửa hàng kích hoạt ở tuần 1, có 40 cửa hàng vẫn đủ điều kiện ở tuần 4 và 30 trong số đó tiếp tục dùng. Tỷ lệ duy trì trên nhóm còn đủ điều kiện là 30/40 = 75%. Phải báo kèm 10 cửa hàng rời tập đủ điều kiện và lý do; nếu chỉ báo 75%, người đọc sẽ không thấy thay đổi của nhóm gốc.

## 5. Định nghĩa độ tin cậy từ đầu ra đến tay người dùng

### 5.1. SLI và SLO

- **SLI**, chỉ số mức dịch vụ, là đại lượng thực tế được đo.
- **SLO**, mục tiêu mức dịch vụ, là mức mong muốn của SLI trong một cửa sổ xác định.
- **SLA**, nếu có, là cam kết thỏa thuận với bên sử dụng; không phải mọi SLO nội bộ đều là SLA.

Ví dụ SLO: “Trong một tháng nghiệp vụ, ít nhất 99% lần giao theo cửa hàng có đầu ra đạt chuẩn trước 07:00.”

SLO này cần kèm định nghĩa “đạt chuẩn”:

- Đã có dữ liệu bán hàng và tồn kho cho phạm vi bắt buộc.
- Khóa nghiệp vụ không trùng.
- Các kiểm tra nghiêm trọng đều đạt.
- Bản dữ liệu đã được công bố và có thể truy cập.
- Dấu thời gian dữ liệu nguồn đáp ứng giới hạn cho phép.

### 5.2. Độ mới không đồng nghĩa với thời điểm tác vụ hoàn tất

Phân biệt:

| Đại lượng | Câu hỏi |
|---|---|
| Thời điểm hoàn tất xử lý | Pipeline xong lúc nào? |
| Dấu mốc dữ liệu nguồn đã bao phủ | Dữ liệu mới nhất được xác nhận đầy đủ đến thời điểm nào? |
| Độ trễ đầu cuối | Sự kiện phát sinh bao lâu thì có đầu ra dùng được? |
| Độ trễ xuất bản | Sau khi xử lý xong, bao lâu người tiêu thụ mới thấy bản mới? |

Một bảng được ghi lại lúc 06:30 nhưng chỉ chứa giao dịch đến hôm kia vẫn có thể quá cũ. Dấu thời gian lớn nhất của một bản ghi cũng chưa chứng minh mọi bản ghi trước đó đã được thu thập. Với luồng thời gian thực, cần quy định cách xử lý sự kiện đến muộn và dấu mốc đầy đủ; với xử lý theo lô, cần biết phân vùng và kỳ nguồn nào đã chốt.

### 5.3. Lần giao hợp lệ quan trọng hơn số job thành công

Đơn vị SLI trong ví dụ là **cửa hàng-ngày**, không phải một job Spark hoặc một lần chạy dbt.

```text
SLI giao đạt chuẩn đúng hạn
= Số lần giao đến hạn có bản đạt chuẩn trước hạn
  / Tổng số lần giao được kỳ vọng đến hạn trong kỳ
```

Tạo trước lịch các lần giao kỳ vọng. Nếu một pipeline không chạy nên không tạo bản ghi kết quả, lần giao đó vẫn phải nằm trong mẫu số. Chỉ tính trên các lần chạy đã xuất hiện sẽ bỏ sót chính những thất bại nặng nhất.

Ví dụ có 100 cửa hàng và 20 ngày phục vụ:

- Có 2.000 lần giao kỳ vọng.
- 1.970 lần đạt chuẩn đúng hạn.
- 20 lần đến muộn.
- 10 lần đúng giờ nhưng không đạt kiểm tra chất lượng.

Khi các nhóm lỗi không trùng nhau:

```text
SLI = 1.970 / 2.000 = 98,5%
Số lần giao lỗi = 30
```

Nếu một lần giao vừa muộn vừa sai chất lượng, chỉ tính một lần lỗi cho SLI tổng hợp. Các nhãn lỗi chẩn đoán vẫn có thể đồng thời được gắn để phục vụ điều tra.

### 5.4. Ngân sách lỗi là tín hiệu ưu tiên

Với SLO 99% và 2.000 lần giao, ngân sách lỗi là:

```text
(1 - 0,99) × 2.000 = 20 lần giao lỗi
```

Thực tế có 30 lần lỗi, tức đã tiêu thụ 150% ngân sách lỗi và vượt 10 lần. Đội sản phẩm nên xem lại ưu tiên phát hành, sửa nguyên nhân lặp lại hoặc giảm phạm vi cam kết.

Không lấy 99% trừ 98,5% rồi gọi đó là số phút gián đoạn. Đây là SLO theo lần giao, không phải SLO theo thời gian. Hai cách đo có mẫu số khác nhau.

Không tự loại các khoảng bảo trì hoặc lỗi nguồn ra khỏi mẫu số. Nếu có ngoại lệ, phải được định nghĩa và chấp thuận trước, lưu dấu thay đổi và báo rõ phạm vi người dùng bị ảnh hưởng.

### 5.5. Tổng thể xanh có thể che khuất nhóm đang hỏng

Ngoài SLI tổng hợp, nên phân tách theo:

- Khu vực và nhóm cửa hàng.
- Mức độ quan trọng của mặt hàng.
- Phiên bản sản phẩm.
- Nguồn dữ liệu và kiểu xử lý.
- Khung thời gian phục vụ.

Một nhóm chỉ chiếm 2% lần giao có thể liên tục nhận dữ liệu trễ nhưng ít làm thay đổi chỉ số toàn hệ thống. Với nhóm rủi ro cao, có thể cần mục tiêu riêng hoặc báo cáo trường hợp xấu nhất.

## 6. Từ kết quả quan sát đến ước lượng tác động

### 6.1. Viết giả thuyết trước khi xem kết quả

Ví dụ:

> Nếu cửa hàng nhận được gợi ý bổ sung hàng đủ tin cậy trước giờ lập đơn và dùng gợi ý trong quy trình, tỷ lệ thiếu hàng sẽ giảm mà số ngày tồn kho không tăng quá ngưỡng đã thống nhất.

Cần xác định trước:

- Chỉ số chính và công thức.
- Đơn vị phân tích, chẳng hạn cửa hàng-tuần.
- Thời gian đo cơ sở và thời gian đánh giá.
- Độ trễ dự kiến từ hành động đến kết quả.
- Nhóm so sánh hoặc thiết kế thử nghiệm.
- Các rào chắn và điều kiện dừng.
- Ngưỡng tác động đủ lớn để có ý nghĩa kinh doanh.

Tỷ lệ thiếu hàng cần mẫu số rõ ràng. Trong bài, giả sử nó được tính bằng số quan sát mặt hàng-cửa hàng-ngày thuộc danh mục cần bán nhưng hết hàng, chia tổng số quan sát đủ điều kiện. Không đổi sang tỷ lệ doanh thu bị mất giữa kỳ mà vẫn dùng cùng tên chỉ số.

### 6.2. Vì sao so sánh trước và sau chưa đủ?

Sau triển khai, tỷ lệ thiếu hàng giảm có thể còn do:

- Mùa bán hàng đã qua đỉnh.
- Nhà cung cấp cải thiện giao hàng.
- Công ty tăng tồn kho an toàn.
- Danh mục bán hoặc cách đo thay đổi.
- Nhóm cửa hàng tham gia vốn đã vận hành tốt hơn.

Vì vậy, “sau triển khai giảm 2 điểm phần trăm” là một quan sát, chưa tự động là tác động do sản phẩm tạo ra.

### 6.3. Ưu tiên thiết kế có đối chứng phù hợp

Nếu khả thi, phân bổ ngẫu nhiên ở cấp cửa hàng hoặc cụm cửa hàng để giảm nhiễm chéo. Phân tích theo nhóm được phân bổ ban đầu giúp hạn chế thiên lệch do chỉ chọn người chịu sử dụng. Cần chú ý nhân viên, hàng hóa hoặc quyết định được chia sẻ giữa các nhóm có thể làm ảnh hưởng lan sang nhóm đối chứng.

Nếu không thể thử nghiệm ngẫu nhiên, có thể dùng nhóm so sánh phù hợp và phân tích thay đổi chênh lệch. Đây vẫn là phương pháp phụ thuộc giả định, không phải cách tự động loại bỏ mọi thiên lệch.

Ví dụ học tập:

| Nhóm | Trước triển khai | Sau triển khai | Thay đổi |
|---|---:|---:|---:|
| Nhận sản phẩm | 8,0% | 6,0% | -2,0 điểm phần trăm |
| So sánh | 7,5% | 7,0% | -0,5 điểm phần trăm |

Ước lượng thay đổi chênh lệch:

```text
(6,0% - 8,0%) - (7,0% - 7,5%)
= -2,0 điểm phần trăm - (-0,5 điểm phần trăm)
= -1,5 điểm phần trăm
```

Kết luận phù hợp: nhóm nhận sản phẩm cải thiện nhiều hơn nhóm so sánh 1,5 điểm phần trăm trong kỳ quan sát.

Muốn diễn giải đây là tác động, cần xem xét xu hướng trước triển khai có tương đồng không, có can thiệp khác chỉ xảy ra ở một nhóm không và thành phần nhóm có ổn định không. Bảng tỷ lệ tổng hợp này cũng chưa đủ để tính khoảng tin cậy. Cần dữ liệu về số quan sát, độ biến thiên và phụ thuộc trong cùng cửa hàng hoặc cụm.

Không nhầm giảm 1,5 điểm phần trăm với giảm 1,5%. Nếu lấy tỷ lệ cơ sở 8% làm mốc, 1,5/8 tương ứng 18,75% tương đối, nhưng cách diễn đạt này phải nói rõ mẫu so sánh và phương pháp ước lượng.

### 6.4. Vai trò của bằng chứng định tính

Phỏng vấn và quan sát công việc giúp giải thích cơ chế:

- Dữ liệu có đến trước thời điểm quyết định không?
- Người dùng đã thay đổi hành động nào?
- Khi không dùng, họ dùng nguồn thay thế nào?
- Có công việc kiểm tra lại hoặc nhập lại phát sinh không?

Bằng chứng định tính giúp hiểu nguyên nhân và thiết kế cải tiến. Nó không thay thế cho phép tính tác động định lượng, nhưng có thể chỉ ra vì sao chỉ số sử dụng tăng mà kết quả chưa đổi.

## 7. Đo chi phí và giá trị ròng mà không cộng trùng

### 7.1. Chi phí cần gắn với phạm vi sản phẩm

Chi phí phục vụ sản phẩm có thể gồm:

- Thu thập, lưu trữ, tính toán và truyền dữ liệu.
- Điều phối, kiểm tra chất lượng, catalog và quan sát hệ thống.
- Công sức phát triển, trực vận hành và xử lý sự cố.
- Công sức người tiêu thụ phải bỏ ra để hiểu và sửa dữ liệu.
- Phần chi phí nền tảng dùng chung được phân bổ theo quy tắc công khai.

Tách chi phí xây dựng một lần khỏi chi phí vận hành lặp lại. Khi so sánh theo tháng hoặc năm, dùng cùng khoảng thời gian và tránh vừa tính toàn bộ đầu tư ban đầu vừa tính phần phân bổ của chính khoản đó.

### 7.2. Đơn vị chi phí phải phản ánh công việc

```text
Chi phí trên một lần giao đạt chuẩn
= Chi phí vận hành được phân bổ trong kỳ
  / Số lần giao đạt chuẩn trong kỳ
```

Có thể đo thêm chi phí trên một cửa hàng sử dụng có ý nghĩa hoặc trên một quyết định được hỗ trợ. Nếu tổng chi phí giảm vì ít cửa hàng dùng sản phẩm hơn, chưa chắc hiệu quả đã tăng.

Không phân bổ toàn bộ chi phí nền tảng cho nhiều sản phẩm rồi cộng các số đã phân bổ như những khoản độc lập. Tổng phần phân bổ phải được đối soát với tổng chi phí nguồn.

### 7.3. Phân biệt tiết kiệm thời gian và tiết kiệm tiền

Giả sử 80 người tiết kiệm 30 phút mỗi tuần:

```text
80 × 0,5 giờ = 40 giờ công mỗi tuần
```

Đây là năng lực được giải phóng, không mặc định là tiền mặt tiết kiệm. Chỉ gọi là tiết kiệm chi phí thực tế khi có bằng chứng như giảm làm thêm giờ, giảm hợp đồng ngoài hoặc tránh một khoản tuyển dụng đã được xác nhận.

Nếu cùng một cải tiến vừa tiết kiệm thời gian đối soát vừa làm tăng số hồ sơ xử lý, cần tránh định giá hai lần cùng một lợi ích. Nêu rõ phần nào là thời gian, phần nào là kết quả bổ sung và phần nào chưa quy đổi ra tiền.

### 7.4. Ví dụ giá trị tài chính có điều kiện

Giả sử một thử nghiệm đã đủ bằng chứng để ước lượng 120 triệu đồng **biên lợi nhuận tăng thêm** trong tháng. Chi phí sản phẩm tương ứng là 45 triệu đồng và chưa có khoản chi phí liên quan nào khác chưa tính:

```text
Lợi ích ròng = 120 - 45 = 75 triệu đồng
ROI kỳ đo = (120 - 45) / 45 ≈ 166,7%
```

Phải ghi rằng 120 triệu là biên lợi nhuận tăng thêm, không phải doanh thu. Nếu mới đo được doanh thu tăng, cần trừ giá vốn và chi phí phát sinh phù hợp trước khi so sánh với chi phí sản phẩm.

Kết quả một tháng không tự chứng minh hiệu quả dài hạn. Báo riêng giả định, mức độ chắc chắn và khoản lợi ích chưa được xác nhận; không đưa chúng vào tổng “đã thực hiện”.

## 8. Thiết kế dữ liệu đo lường trong kiến trúc dữ liệu

### 8.1. Các nhóm dữ liệu tối thiểu

| Nhóm | Ví dụ trường | Mục đích |
|---|---|---|
| Danh sách đủ điều kiện | product_id, business_date, consumer_unit_id, eligibility_reason | Xác định mẫu số đúng theo kỳ |
| Lần giao kỳ vọng | delivery_id, deadline_at, source_cutoff_required | Không bỏ sót lần giao không chạy |
| Kết quả giao | delivery_id, published_at, critical_checks_pass, source_coverage_pass | Xác định đầu ra dùng được |
| Sự kiện sử dụng | event_id, consumer_unit_id, event_type, occurred_at, delivery_id | Gắn hành động với phiên bản dữ liệu |
| Kết quả và chi phí | period, unit_id, outcome_numerator, outcome_denominator, allocated_cost | Đo nghiệp vụ và hiệu quả kinh tế |

Trong thiết kế thực tế, nên tách kết quả nghiệp vụ và chi phí thành hai bảng riêng vì chúng thường có grain khác nhau và cần được đối soát độc lập.

**Grain** là ý nghĩa của một dòng. Ví dụ, bảng lần giao có một dòng cho mỗi sản phẩm-cửa hàng-ngày; bảng sự kiện có một dòng cho mỗi sự kiện. Không join trực tiếp nhiều sự kiện với nhiều bản ghi kiểm tra rồi cộng số lượng: phép nối có thể nhân bản dòng và làm phồng chỉ số. Hãy tổng hợp về cùng grain trước.

### 8.2. Các nguyên tắc thiết kế sự kiện

Một sự kiện sử dụng nên có:

- Mã sự kiện ổn định để khử trùng.
- Thời điểm hành động và thời điểm hệ thống tiếp nhận.
- Sản phẩm, phiên bản và lần giao liên quan.
- Đơn vị tiêu thụ; loại tác nhân là người, máy hay kiểm thử.
- Tên hành động có định nghĩa nghiệp vụ.
- Kết quả thành công, thất bại hoặc hủy bỏ.

Nếu sự kiện được gửi lại do retry, không tạo thêm lần sử dụng. Nếu người dùng xem dữ liệu hôm trước, cần biết họ đã dùng phiên bản nào thay vì gán mặc định bản mới nhất.

Phân biệt thời gian sự kiện và thời gian tiếp nhận để xử lý dữ liệu đến muộn. Công bố thời điểm chốt số liệu và chính sách tính lại; không âm thầm sửa số của báo cáo đã công bố mà không có dấu phiên bản.

### 8.3. Bảo vệ dữ liệu đo lường

Log truy cập và hành vi có thể chứa thông tin nhạy cảm. Chỉ thu thập trường cần cho mục đích đo, giới hạn thời gian lưu và quyền xem dữ liệu chi tiết. Dùng mã định danh thay thế khi không cần tên thật; dữ liệu được gán mã vẫn có thể là dữ liệu cá nhân nếu có khả năng liên kết trở lại.

Ở dashboard chung, ưu tiên tổng hợp theo đơn vị nghiệp vụ và tránh hiển thị nhóm quá nhỏ. Không đưa nội dung truy vấn hoặc bản ghi nhạy cảm vào telemetry chỉ vì chúng thuận tiện cho việc điều tra.

Mục tiêu là đo sức khỏe và giá trị sản phẩm, không mặc định biến bảng đo thành bảng xếp hạng hiệu suất cá nhân.

## 9. Ví dụ SQL: tách mẫu số khỏi dữ liệu phát sinh

Các truy vấn dưới đây minh họa cách tính trên bảng đã được chuẩn hóa. Không thực thi lệnh trên dịch vụ thật. Cú pháp ngày có thể cần điều chỉnh theo hệ quản trị cơ sở dữ liệu đang học.

### 9.1. Tỷ lệ cửa hàng sử dụng có ý nghĩa trong một tháng

Giả định:

- `eligible_consumer_day` có một dòng duy nhất cho mỗi product_id, business_date, consumer_unit_id đủ điều kiện.
- `product_usage_event` đã khử trùng theo event_id.
- `business_date` đã được chuyển về ngày nghiệp vụ đúng múi giờ.
- Sự kiện `replenishment_review_completed` chỉ được ghi sau khi hoàn tất quy trình với một phiên bản dữ liệu hợp lệ.
- Chỉ tính hành động xảy ra vào ngày cửa hàng đủ điều kiện.

```sql
WITH eligible_days AS (
    SELECT product_id, business_date, consumer_unit_id
    FROM eligible_consumer_day
    WHERE product_id = 'inventory_replenishment'
      AND business_date >= DATE '2026-01-01'
      AND business_date <  DATE '2026-02-01'
),
eligible_units AS (
    SELECT DISTINCT product_id, consumer_unit_id
    FROM eligible_days
),
used_units AS (
    SELECT DISTINCT d.product_id, d.consumer_unit_id
    FROM eligible_days d
    JOIN product_usage_event e
      ON e.product_id = d.product_id
     AND e.consumer_unit_id = d.consumer_unit_id
     AND e.business_date = d.business_date
    WHERE e.event_type = 'replenishment_review_completed'
      AND e.event_success = TRUE
      AND e.actor_type = 'human'
      AND e.is_test = FALSE
)
SELECT
    COUNT(*) AS eligible_units,
    COUNT(u.consumer_unit_id) AS meaningfully_active_units,
    1.0 * COUNT(u.consumer_unit_id)
        / NULLIF(COUNT(*), 0) AS meaningful_adoption_rate
FROM eligible_units d
LEFT JOIN used_units u
  ON u.product_id = d.product_id
 AND u.consumer_unit_id = d.consumer_unit_id;
```

Truy vấn bắt đầu từ danh sách đủ điều kiện, nên cửa hàng không phát sinh sự kiện vẫn được tính vào mẫu số. Nếu không có đơn vị đủ điều kiện, tỷ lệ là NULL, nghĩa là không có mẫu số để kết luận; không nên hiển thị thành 0% hoặc 100%.

Chỉ số này đo “đã dùng ít nhất một lần trong tháng”. Nó không đo việc sử dụng đều đặn hằng ngày. Muốn đo mức độ bao phủ quy trình mỗi ngày, dùng grain cửa hàng-ngày và giữ rõ hai tên chỉ số khác nhau.

### 9.2. Tỷ lệ giao đạt chuẩn đúng hạn

Giả định `delivery_expectation` có một dòng cho mỗi lần giao kỳ vọng. Bảng `delivery_assessment` có tối đa một dòng cho mỗi delivery_id sau khi đã tổng hợp các lần thử và kết quả kiểm tra. Trường `first_usable_at` là thời điểm đầu tiên một phiên bản đạt mọi điều kiện và được công bố thành công.

```sql
SELECT
    COUNT(*) AS expected_deliveries,
    SUM(
        CASE
            WHEN a.first_usable_at <= d.deadline_at THEN 1
            ELSE 0
        END
    ) AS good_deliveries,
    1.0 * SUM(
        CASE
            WHEN a.first_usable_at <= d.deadline_at THEN 1
            ELSE 0
        END
    ) / NULLIF(COUNT(*), 0) AS on_time_usable_delivery_rate
FROM delivery_expectation d
LEFT JOIN delivery_assessment a
  ON a.delivery_id = d.delivery_id
WHERE d.product_id = 'inventory_replenishment'
  AND d.business_date >= DATE '2026-01-01'
  AND d.business_date <  DATE '2026-02-01'
  AND d.deadline_at <= :evaluation_cutoff;
```

Tham số `:evaluation_cutoff` là thời điểm chốt đánh giá. Chỉ tính lần giao đã đến hạn để tránh coi những lần chưa tới hạn là thất bại. Không có assessment hoặc first_usable_at là NULL đều không đạt.

Nếu dữ liệu đã được công bố nhưng sau đó phát hiện sai nghiêm trọng, phải có chính sách đánh giá lại lần giao và ghi lịch sử điều chỉnh. Chỉ dựa vào một dấu thời gian thành công mà không có quy trình chứng nhận và thu hồi sẽ làm SLI đẹp hơn trải nghiệm thật.

## 10. Quản trị định nghĩa chỉ số như quản trị dữ liệu sản phẩm

Mỗi chỉ số quan trọng cần một hợp đồng định nghĩa:

| Thuộc tính | Ví dụ |
|---|---|
| Tên | Tỷ lệ lần giao đạt chuẩn trước hạn |
| Mục đích | Quyết định ưu tiên độ tin cậy |
| Tử số | Lần giao có first_usable_at không muộn hơn deadline_at |
| Mẫu số | Tất cả lần giao kỳ vọng đã đến hạn trong kỳ |
| Grain | Sản phẩm-cửa hàng-ngày |
| Cửa sổ, múi giờ | Tháng nghiệp vụ, múi giờ đã thống nhất |
| Ngoại lệ | Chỉ các trường hợp được phê duyệt trước kỳ |
| Nguồn | Lịch kỳ vọng và bảng đánh giá đầu ra |
| Chủ sở hữu | Người xác nhận định nghĩa và người vận hành phép tính |
| Chính sách sửa số | Chốt sơ bộ, chốt cuối, lý do và phiên bản tính lại |
| Hành động | Khi vượt ngân sách lỗi, rà soát ưu tiên và nguyên nhân |

Với dbt, có thể quản lý mô hình chỉ số và kiểm tra khóa, tính đầy đủ, quan hệ giữa các bảng. Với Spark, cần bảo đảm phép tổng hợp và khử trùng không thay đổi grain ngoài ý muốn. Bộ điều phối cần ghi trạng thái các bước và nguồn gốc cần nối được từ báo cáo chỉ số về dữ liệu gốc.

Dù dùng công cụ nào, kiểm tra kỹ thuật nên bao gồm:

- Không có hai lần giao kỳ vọng cùng khóa nghiệp vụ.
- Mọi hành động được tính đều có đơn vị đủ điều kiện.
- Số thành công không lớn hơn số kỳ vọng.
- Tỷ lệ nằm trong khoảng từ 0 đến 1 khi mẫu số dương.
- Dữ liệu đo lường không bị thiếu do chính pipeline telemetry gặp lỗi.
- Chi phí phân bổ đối soát được với nguồn chi phí.
- Đổi định nghĩa hoặc phiên bản được lưu dấu và không làm đứt so sánh lịch sử mà không giải thích.

## 11. Bảng điều hành cần dẫn tới hành động

Một bảng điểm sản phẩm nên ngắn, nhưng mỗi chỉ số phải có mốc so sánh và chủ thể hành động.

| Nhóm | Chỉ số | Thực tế giả định | Mục tiêu hoặc mốc | Diễn giải |
|---|---|---:|---:|---|
| Sử dụng | Cửa hàng hoạt động có ý nghĩa trong tháng | 72/100 = 72% | 80% | Cần tìm điểm rơi trong phễu |
| Tin cậy | Lần giao đạt chuẩn đúng hạn | 1.970/2.000 = 98,5% | 99% | Vượt ngân sách lỗi 10 lần |
| Kết quả | Thay đổi chênh lệch tỷ lệ thiếu hàng | -1,5 điểm phần trăm | Mục tiêu đã xác định trước | Chưa đủ dữ liệu để báo độ bất định |
| Rào chắn | Số ngày tồn kho | Theo dõi cùng kỳ | Không vượt ngưỡng được duyệt | Chưa kết luận nếu thiếu số liệu |
| Hiệu quả | Chi phí trên lần giao đạt chuẩn | Tính từ chi phí cùng kỳ | So sánh kỳ trước cùng phạm vi | Cần tách tác động quy mô |

Không gộp tùy tiện ba lớp thành một “điểm giá trị” duy nhất. Điểm tổng hợp có thể tăng nhờ lượt truy cập trong khi độ tin cậy giảm; trọng số và đánh đổi cũng khó giải thích. Nếu cần điểm tổng hợp để sàng lọc danh mục, vẫn giữ nguyên các thành phần, rào chắn và bằng chứng tác động để người quyết định xem lại.

### Những mẫu hình thường gặp

| Mẫu hình | Giả thuyết cần kiểm tra | Hành động hợp lý |
|---|---|---|
| Sử dụng thấp, tin cậy cao | Sai nhu cầu, khó tiếp cận hoặc không khớp quy trình | Quan sát công việc và phễu kích hoạt |
| Sử dụng cao, tin cậy thấp | Người dùng bị phụ thuộc nhưng phải làm lại | Sửa lỗi ảnh hưởng lớn, bổ sung đường dự phòng |
| Sử dụng và tin cậy cao, kết quả chưa đổi | Dữ liệu không thay đổi quyết định hoặc chưa đủ thời gian | Kiểm tra cơ chế, đối chứng và độ trễ kết quả |
| Kết quả tốt, chi phí tăng mạnh | Quy mô hoặc thiết kế phục vụ chưa hiệu quả | Xem đơn vị chi phí và chi phí biên |
| Sử dụng thấp nhưng phục vụ nghĩa vụ quan trọng | Tần suất thấp là đúng với công việc | Đo theo kỳ nghĩa vụ, không ngừng chỉ vì ít truy cập |

Mỗi quyết định cải tiến nên ghi giả thuyết, chủ sở hữu, mốc đánh giá và tiêu chí thành công. Ví dụ: “Ưu tiên sửa độ trễ nguồn của khu vực B trước khi mở rộng thêm cửa hàng; đánh giá lại SLI và tỷ lệ hoàn tất quy trình sau hai chu kỳ phục vụ phù hợp.”

## 12. Những sai lầm cần tránh

1. **Đếm lượt truy vấn thay cho quyết định.** Tách tải kỹ thuật, khám phá và sử dụng đã xác nhận.
2. **Chỉ đo trên các lần chạy có log.** Tạo mẫu số từ lịch kỳ vọng độc lập với việc job có chạy hay không.
3. **Lấy trạng thái pipeline thay độ tin cậy đầu ra.** Kết hợp thời hạn, chất lượng, phạm vi và khả năng truy cập.
4. **Đổi mẫu số sau khi thấy kết quả.** Lưu định nghĩa và tập đủ điều kiện theo thời gian.
5. **Báo số tổng mà bỏ qua nhóm bị ảnh hưởng.** Phân tích phân khúc và mức độ quan trọng.
6. **Coi trước-sau là quan hệ nhân quả.** Nêu yếu tố gây nhiễu, thiết kế đối chứng và giới hạn.
7. **Cộng doanh thu với giờ công rồi gọi là lợi nhuận.** Tách loại lợi ích và tránh cộng trùng.
8. **Coi mọi sản phẩm ít dùng là không có giá trị.** Xem tần suất nghiệp vụ, rủi ro và nghĩa vụ phục vụ.
9. **Thưởng chỉ theo một chỉ số.** Kèm rào chắn để giảm động cơ tạo lượt dùng giả hoặc hạ chuẩn chất lượng.
10. **Không đo chất lượng của chính phép đo.** Theo dõi mất sự kiện, trễ telemetry, thay đổi định nghĩa và lịch sử sửa số.

## 13. Bài tập tự thực hành

### Đề bài

Một sản phẩm dữ liệu phục vụ lập kế hoạch giao hàng có các dữ kiện độc lập sau:

- 60 đội được cấp quyền; 50 đội có nghiệp vụ phù hợp và đủ điều kiện trong tháng.
- 35 trong số 50 đội hoàn tất ít nhất một quy trình lập kế hoạch bằng dữ liệu hợp lệ.
- Có 1.000 lần giao dữ liệu kỳ vọng đã đến hạn.
- 960 lần đạt chuẩn đúng hạn.
- 25 lần muộn nhưng đạt chất lượng; 15 lần đúng hạn nhưng sai quy tắc nghiêm trọng. Hai nhóm lỗi không giao nhau.
- SLO giao đạt chuẩn đúng hạn là 98%.
- Thời gian lập kế hoạch trung bình của nhóm triển khai giảm từ 100 xuống 80 phút; nhóm so sánh giảm từ 95 xuống 85 phút.
- Ước lượng năng lực được giải phóng là 30 giờ công mỗi tuần, nhưng chưa có bằng chứng giảm khoản chi trả thực tế.
- Chưa có dữ liệu về độ biến thiên thời gian lập kế hoạch.

Hãy:

1. Tính tỷ lệ sử dụng có ý nghĩa.
2. Tính SLI, ngân sách lỗi và mức tiêu thụ ngân sách.
3. Tính thay đổi chênh lệch thời gian lập kế hoạch.
4. Viết một kết luận không vượt quá bằng chứng.
5. Nêu hai rào chắn và một việc cần làm trước khi mở rộng.

### Tự đối chiếu

1. Tỷ lệ sử dụng là 35/50 = **70%**. Số đội được cấp quyền là một bước trong phễu, không phải mẫu số phù hợp của chỉ số này.
2. SLI là 960/1.000 = **96%**. Ngân sách lỗi là 2% × 1.000 = **20 lần**. Có 40 lần lỗi, tiêu thụ **200%** ngân sách và vượt **20 lần**.
3. Thay đổi chênh lệch là (80 - 100) - (85 - 95) = **-10 phút**. Nhóm triển khai cải thiện nhiều hơn nhóm so sánh 10 phút.
4. Kết luận phù hợp: “70% đội đủ điều kiện đã sử dụng có ý nghĩa. Độ tin cậy chưa đạt SLO. Thời gian lập kế hoạch cải thiện nhiều hơn nhóm so sánh 10 phút trong kỳ quan sát, nhưng chưa đủ dữ liệu để đánh giá độ bất định hoặc khẳng định toàn bộ thay đổi do sản phẩm. 30 giờ công mỗi tuần là năng lực được giải phóng, chưa phải tiết kiệm tiền mặt.”
5. Rào chắn có thể là tỷ lệ giao hàng đúng hẹn và số lần kế hoạch phải sửa thủ công. Trước khi mở rộng, cần xử lý nguyên nhân giao dữ liệu không đạt và kiểm tra thiết kế so sánh, xu hướng nền cùng dữ liệu ở cấp đội.

## 14. Checklist áp dụng cho một sản phẩm dữ liệu

- [ ] Có mô tả người tiêu thụ, hành động đích và thời điểm cần dữ liệu.
- [ ] Có danh sách đủ điều kiện được lưu theo thời gian.
- [ ] Phân biệt lượt truy cập với sử dụng có ý nghĩa.
- [ ] Định nghĩa SLI từ đầu ra dùng được, có lịch giao kỳ vọng.
- [ ] SLO có cửa sổ, mẫu số, ngoại lệ và chủ sở hữu rõ ràng.
- [ ] Chỉ số kết quả có cơ sở so sánh và giới hạn suy luận.
- [ ] Có rào chắn về chi phí, rủi ro và tác dụng phụ.
- [ ] Chi phí và lợi ích cùng phạm vi, cùng kỳ, không cộng trùng.
- [ ] Dữ liệu đo lường có kiểm tra chất lượng, quyền truy cập và chính sách lưu giữ.
- [ ] Bảng điểm dẫn tới một quyết định cụ thể và thời điểm đánh giá lại.

Đo giá trị tốt không dừng ở một dashboard đẹp. Nó tạo ra chuỗi bằng chứng có thể truy lại: sản phẩm được ai sử dụng, có đáng tin đúng lúc hay không, hành động nào đã thay đổi, kết quả nào được quan sát và phần nào còn cần kiểm chứng.
