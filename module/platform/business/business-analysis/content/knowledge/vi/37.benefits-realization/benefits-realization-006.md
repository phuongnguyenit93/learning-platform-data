# Đánh giá mức đạt lợi ích theo phân khúc và giai đoạn

## 1. Mục tiêu của bài học

Sau khi một thay đổi được đưa vào sử dụng, số liệu toàn hệ thống có thể trông tốt hơn trong khi nhóm xử lý khó nhất vẫn chậm hơn trước. BA cần trả lời ba câu hỏi riêng:

- Lợi ích nào đã xuất hiện, cho nhóm đối tượng nào?
- Mức cải thiện có đúng tiến độ đã cam kết cho giai đoạn hiện tại không?
- Kết quả có đủ bằng chứng để duy trì, mở rộng hoặc điều chỉnh thay đổi không?

Bài này thuộc chủ đề **Quản lý lợi ích** trong BUSINESS_ANALYSIS. Trọng tâm là nối yêu cầu nghiệp vụ, quy tắc quyết định và dữ liệu vận hành với đánh giá giá trị sau thay đổi. Mô hình BPMN có thể cho biết thời gian nằm chờ ở đâu; bảng quyết định DMN xác định cấp duyệt đúng; dữ liệu đối soát giúp BA kiểm tra phép đo. Việc đã triển khai quy trình hay đã nghiệm thu chức năng chưa tự chứng minh lợi ích đã đạt.

Kết thúc bài học, người học có thể:

1. Lập ma trận lợi ích theo phân khúc và giai đoạn.
2. Tính mức đạt mục tiêu cho chỉ số cần giảm.
3. Phát hiện kết luận sai do thay đổi cơ cấu khối lượng.
4. Phân biệt kết quả quan sát được với tác động có thể quy cho thay đổi.
5. Đề xuất hành động, người chịu trách nhiệm và điều kiện đánh giá lại.

## 2. Vì sao cần tách phân khúc và giai đoạn?

### 2.1. Phân khúc là nhóm có ý nghĩa đối với quyết định

Một phân khúc hữu ích có cơ chế xử lý, mức độ tiếp nhận thay đổi hoặc rủi ro khác nhau. Ví dụ:

| Cách phân khúc | Điều có thể bị che khuất trong số bình quân | Quyết định có thể thay đổi |
|---|---|---|
| Cấp duyệt theo giá trị phiếu | Hàng chờ giám đốc chưa giảm dù nhóm trưởng bộ phận xử lý nhanh | Bổ sung năng lực xử lý đúng cấp |
| Đơn vị triển khai | Một đơn vị chưa dùng đúng quy trình mới | Đào tạo hoặc sửa cách triển khai tại đơn vị đó |
| Nhóm người dùng mới và đã thành thạo | Thời gian học làm giảm kết quả ban đầu | Kéo dài hỗ trợ chuyển đổi |
| Kênh tiếp nhận | Kênh thủ công thiếu dữ liệu hơn kênh điện tử | Bổ sung kiểm tra đầu vào tại kênh có vấn đề |

Không chia nhóm chỉ để tạo nhiều biểu đồ. Mỗi nhóm nên gắn với một giả thuyết hoặc một quyết định. Cần thống nhất cách phân nhóm trước khi xem kết quả, giữ được mã nhóm qua các giai đoạn và không tự loại nhóm có kết quả xấu.

Trong bài thực hành, phân khúc chính là **cấp duyệt đúng theo quy tắc**, suy ra từ số tiền hợp lệ của phiếu. Không phân nhóm theo cấp mà hệ thống đã chuyển đến, vì chính việc chuyển sai cấp là lỗi cần đo.

### 2.2. Giai đoạn là một mốc có kỳ vọng riêng

Kết quả trong tuần đầu chạy thử không nhất thiết phải bằng kết quả vận hành ổn định. Tuy vậy, “đang làm quen” phải có thời hạn và tiêu chí kiểm chứng, không phải lý do để kéo dài tình trạng chưa đạt.

Một kế hoạch có thể có:

- **P0, trước thay đổi:** chốt đường cơ sở.
- **P1, thí điểm:** kiểm tra lợi ích bước đầu và các điều kiện bảo vệ.
- **P2, vận hành ổn định:** đánh giá mục tiêu lợi ích cuối kỳ.
- **P3, duy trì:** kiểm tra lợi ích có tiếp tục sau khi giảm hỗ trợ hay không.

Mỗi giai đoạn cần có cửa sổ đo, điều kiện đủ dữ liệu, mục tiêu và người quyết định. Không gộp P1 với P2 thành một kỳ “sau triển khai” nếu mức hỗ trợ, phạm vi hoặc kỳ vọng của hai kỳ khác nhau.

## 3. Tình huống xuyên suốt: cải tiến luồng duyệt phiếu

### 3.1. Quy tắc nghiệp vụ phải được giữ nguyên

Doanh nghiệp cải tiến luồng tiếp nhận và chuyển duyệt phiếu đề nghị chi. Quy tắc áp dụng theo thứ tự sau:

1. **Kiểm tra số tiền là số nguyên dương.** Giá trị không hợp lệ được yêu cầu sửa; chưa xét chứng từ hay chọn cấp duyệt.
2. Nếu số tiền hợp lệ nhưng **thiếu chứng từ**, trả phiếu để bổ sung **trước khi chọn cấp duyệt**.
3. Chỉ với phiếu có số tiền hợp lệ và đủ chứng từ:
   - Dưới **20.000.000 đồng**: trưởng bộ phận duyệt.
   - Từ **20.000.000 đồng** trở lên: giám đốc duyệt.

Các trường hợp tự kiểm tra quy tắc:

| Số tiền | Chứng từ | Kết quả đúng |
|---:|---|---|
| 0 đồng | Đủ | Yêu cầu sửa số tiền; chưa chọn cấp duyệt |
| -500.000 đồng | Đủ | Yêu cầu sửa số tiền; chưa chọn cấp duyệt |
| 1.000,5 đồng | Đủ | Yêu cầu sửa số tiền vì không phải số nguyên |
| 18.000.000 đồng | Thiếu | Trả bổ sung chứng từ; chưa chọn cấp duyệt |
| 19.999.999 đồng | Đủ | Trưởng bộ phận |
| 20.000.000 đồng | Đủ | Giám đốc |

Đánh giá lợi ích không được đổi quy tắc này để làm số liệu đẹp hơn. Ví dụ, chuyển phiếu thiếu chứng từ cho trưởng bộ phận rồi tính là “đã chuyển đúng cấp” vừa vi phạm thứ tự kiểm soát vừa làm sai mẫu đo.

### 3.2. Lợi ích mong đợi

Thay đổi được kỳ vọng:

- Giảm thời gian phiếu nằm chờ quyết định đúng thẩm quyền.
- Giảm tỷ lệ phiếu đã từng bị chuyển sai cấp.
- Không đánh đổi tốc độ lấy việc bỏ qua kiểm tra đầu vào.

Trong ví dụ này, thời gian chờ và tỷ lệ sai cấp là **hai lợi ích cần đánh giá riêng**. Không lấy việc giảm thời gian chờ để bù cho sai cấp bằng một điểm tổng hợp tự đặt.

Việc hệ thống tự chọn cấp thành công, số người dùng đã được đào tạo và tỷ lệ dùng giao diện mới là chỉ số triển khai hoặc tiếp nhận. Chúng giúp giải thích kết quả, nhưng không thay thế hai chỉ số lợi ích trên.

## 4. Chốt “hợp đồng đo lường” trước khi so sánh

Một bảng kết quả chỉ đáng tin khi người đọc biết số liệu được tạo ra như thế nào. BA và chủ sở hữu lợi ích cần thống nhất tối thiểu các nội dung sau.

### 4.1. Đơn vị quan sát và quy tắc đếm

- Đơn vị quan sát là **một phiếu nghiệp vụ có mã duy nhất**.
- Bản ghi kỹ thuật gửi lặp không tạo thêm phiếu trong mẫu đo.
- Phiếu chuyển lại nhiều lần vẫn chỉ góp một lần vào mẫu số và tối đa một lần vào số phiếu sai cấp.
- Số tiền dùng phân khúc được chốt khi phiếu lần đầu đủ điều kiện chuyển duyệt. Nếu số tiền thay đổi sau đó, phải có quy tắc quản lý phiên bản và tái xác định cấp duyệt; dữ liệu thực hành không có trường hợp này.
- Phiếu không hợp lệ hoặc thiếu chứng từ chưa thuộc mẫu đánh giá cấp duyệt. Chúng phải xuất hiện ở báo cáo chất lượng đầu vào riêng, không bị xóa khỏi dữ liệu tiếp nhận.

Không sử dụng số dòng nhật ký làm mẫu số nếu một phiếu có thể sinh nhiều dòng.

### 4.2. Thời gian chờ

Trong bài này, thống nhất:

> Thời gian chờ của một phiếu là số giờ làm việc tích lũy từ lúc phiếu có số tiền hợp lệ, đủ chứng từ và vào hàng chờ duyệt, đến lúc có quyết định của đúng cấp có thẩm quyền.

Thống nhất thêm:

- Dùng cùng một lịch giờ làm việc cho mọi kỳ.
- Nếu chuyển sai cấp rồi chuyển lại, đồng hồ **không đặt lại về 0**.
- Không kết thúc phép đo tại quyết định của người không đúng thẩm quyền.
- Thời gian bổ sung chứng từ trước khi đủ điều kiện không nằm trong chỉ số này.
- Chỉ số này không phải thời gian từ lần gửi đầu tiên đến lúc hoàn tất toàn bộ thanh toán.

Vì thời gian bổ sung chứng từ bị tách ra, cần theo dõi thêm thời gian đầu-cuối và tỷ lệ trả bổ sung khi đánh giá toàn bộ quy trình. Nếu chưa có hai chỉ số bổ sung này, chỉ kết luận về khâu chờ duyệt, không kết luận “toàn bộ quy trình đã nhanh hơn”.

Với một nhóm phiếu đã đủ dữ liệu:

~~~text
Thời gian chờ trung bình
= Tổng thời gian chờ của các phiếu trong nhóm / Số phiếu trong nhóm
~~~

Trung bình phù hợp với bảng thực hành vì đã có tổng giờ chờ. Trong vận hành, nên xem thêm trung vị, P90 và tuổi của phiếu đang chờ. Không thể suy ra các chỉ số đó chỉ từ tổng giờ và số phiếu.

### 4.3. Tỷ lệ sai cấp

Trong bài này, một phiếu được tính là sai cấp nếu đã có ít nhất một lần chuyển đến cấp không phù hợp với quy tắc số tiền, dù sau đó được sửa trước khi kết thúc.

~~~text
Tỷ lệ sai cấp (%)
= Số phiếu đủ điều kiện có ít nhất một lần chuyển sai cấp
  / Tổng số phiếu đủ điều kiện đã được chuyển duyệt
  × 100
~~~

Ví dụ: một phiếu 20.000.000 đồng bị chuyển cho trưởng bộ phận rồi chuyển lại giám đốc vẫn là **một phiếu sai cấp**, không phải không có lỗi và cũng không phải hai lỗi.

Việc chuyển duyệt trước khi số tiền hợp lệ hoặc trước khi đủ chứng từ là **vi phạm cổng kiểm soát đầu vào**. Cần ghi nhận riêng thay vì coi đó là phiếu hợp lệ trong mẫu số sai cấp.

### 4.4. Cửa sổ đo và phiếu chưa kết thúc

Các kỳ nên có độ dài, cách chọn phiếu và thời gian chờ hoàn thiện dữ liệu tương đương. Chọn kỳ theo lúc phiếu đủ điều kiện vào hàng chờ giúp giữ cùng một đoàn hệ, tức cùng tập phiếu được theo dõi đến kết quả.

Nếu đến ngày chốt còn phiếu chưa có quyết định:

- Không tự gán thời gian chờ bằng 0.
- Không âm thầm bỏ chúng rồi công bố kết quả như toàn bộ tập phiếu.
- Báo số phiếu còn chờ, tuổi chờ và phạm vi của kết quả tạm tính.
- Có thể chờ đủ thời gian quan sát hoặc dùng phương pháp xử lý dữ liệu chưa kết thúc đã được thống nhất.

Trong bộ dữ liệu giả lập dưới đây, **mọi phiếu thuộc mẫu đã kết thúc**. Do đó không có vấn đề phiếu còn chờ bị loại khỏi phép tính. Đây là điều kiện của bài tập, không phải giả định mặc định cho báo cáo thật.

## 5. Biểu diễn mức đạt lợi ích

### 5.1. Bốn giá trị cần đặt cạnh nhau

Với mỗi chỉ số, phân khúc và giai đoạn, ghi:

| Giá trị | Ý nghĩa |
|---|---|
| Đường cơ sở B | Mức trước thay đổi, theo định nghĩa đo đã chốt |
| Mục tiêu T | Mức muốn đạt tại mốc đánh giá |
| Quan sát A | Mức đo được ở mốc đó |
| Khoảng cách còn lại | Độ lệch giữa A và T, theo đúng chiều tốt lên |

Với chỉ số **càng thấp càng tốt** như thời gian chờ và tỷ lệ sai cấp:

~~~text
Cải thiện thực tế = B - A
Cải thiện cam kết = B - T

Mức đạt lợi ích (%) = (B - A) / (B - T) × 100
~~~

Công thức áp dụng khi mục tiêu thực sự thấp hơn đường cơ sở. Nếu B bằng T, không có mức cải thiện cam kết để làm mẫu số; hãy đánh giá giữ ngưỡng thay vì áp công thức này.

Cách đọc:

- 0%: chưa cải thiện so với đường cơ sở.
- Từ 0% đến dưới 100%: có cải thiện nhưng chưa đạt mức cam kết.
- 100%: đạt đúng mục tiêu.
- Trên 100%: vượt mức cải thiện cam kết.
- Âm: kết quả xấu hơn đường cơ sở.

Không ép số âm thành 0 hay ép số trên 100% thành 100% trong bảng phân tích. Nếu giao diện cần giới hạn thanh tiến độ, vẫn phải hiển thị giá trị thật bên cạnh.

### 5.2. Ba câu hỏi không được trộn lẫn

Giả sử đường cơ sở thời gian chờ là 4 giờ, mục tiêu cuối kỳ là 2 giờ và quan sát là 3 giờ:

- **Giảm so với cơ sở:** (4 - 3) / 4 = 25%.
- **Đạt phần lợi ích cam kết:** (4 - 3) / (4 - 2) = 50%.
- **Đạt mốc thí điểm chưa:** có, nếu mốc thí điểm được chốt ở mức không quá 3 giờ.

Ba kết quả đều có thể đúng. Nhãn cột “đạt 50%” mà không ghi rõ so với mốc nào sẽ gây hiểu nhầm.

Với tỷ lệ sai cấp, cần phân biệt phần trăm và điểm phần trăm. Giảm từ 10% xuống 2% là giảm **8 điểm phần trăm**, tương đương giảm tương đối 80%. Hai cách diễn đạt này không thay thế nhau.

### 5.3. Không lấy trung bình các phần trăm đạt một cách tùy tiện

Một phân khúc đạt 110% về thời gian chờ không có nghĩa được bù cho phân khúc khác có kết quả âm. Tương tự, không lấy trung bình 110% về thời gian chờ với 88,9% về sai cấp để tuyên bố “đạt gần 100%”.

Nếu tổ chức cần điểm tổng hợp, phải chốt trước trọng số, điều kiện loại trừ và các ngưỡng không được phép bù trừ. Bảng theo từng chỉ số vẫn cần được giữ để phục vụ quyết định.

## 6. Bài thực hành: báo cáo tốt lên có phản ánh đúng lợi ích?

### 6.1. Đề bài và dữ kiện

Doanh nghiệp muốn đánh giá thay đổi luồng duyệt phiếu. Chỉ dùng tình huống duyệt phiếu trong bài này; các tình huống hoàn tiền, CRM, nhà cung cấp và giao hàng không thuộc bộ dữ liệu đang phân tích.

Tất cả số liệu dưới đây là **giả lập phục vụ học tập**, không phải kết quả của một doanh nghiệp thật.

Quy ước:

- P0 là 10 ngày làm việc trước thay đổi.
- P1 là 10 ngày làm việc thí điểm.
- P2 là 10 ngày làm việc sau thời gian làm quen, được chọn làm kỳ đánh giá vận hành ổn định.
- Các kỳ không chồng lấn, dùng cùng lịch giờ làm việc và cùng định nghĩa chỉ số.
- Mỗi kỳ theo dõi các phiếu lần đầu đủ điều kiện vào hàng chờ trong kỳ đó đến khi kết thúc.
- Tất cả các phiếu trong bảng đã được chuyển duyệt và đã có quyết định đúng thẩm quyền; mọi lần chuyển sai trước đó vẫn được ghi nhận.
- Mỗi kỳ có 500 phiếu đủ điều kiện. Không có thay đổi số tiền sau khi phân khúc, bản ghi trùng hoặc dữ liệu thiếu trong bảng.
- Chưa có dữ liệu về toàn bộ phiếu tiếp nhận, thời gian bổ sung chứng từ, chi phí hoặc nhóm đối chứng. Không suy diễn các kết quả đó từ bảng.

**Kế hoạch mục tiêu đã được chốt trước khi đo:**

| Phân khúc theo cấp duyệt đúng | Cơ sở P0: giờ chờ | Mốc P1: giờ chờ tối đa | Mục tiêu P2: giờ chờ tối đa | Cơ sở P0: sai cấp | Mốc P1: sai cấp tối đa | Mục tiêu P2: sai cấp tối đa |
|---|---:|---:|---:|---:|---:|---:|
| Trưởng bộ phận, dưới 20 triệu đồng | 4 | 3 | 2 | 10% | 6% | 1% |
| Giám đốc, từ 20 triệu đồng | 8 | 6,5 | 5 | 20% | 11% | 2% |

Mốc P1 là cam kết riêng của giai đoạn thí điểm, không giả định mọi chỉ số đều cải thiện tuyến tính một nửa. Mục tiêu P2 là mức dùng để tính phần lợi ích cuối kỳ đã đạt.

**Dữ liệu vận hành:**

| Kỳ | Phân khúc đúng | Số phiếu | Tổng giờ chờ | Số phiếu từng chuyển sai cấp |
|---|---|---:|---:|---:|
| P0 | Trưởng bộ phận | 100 | 400 | 10 |
| P0 | Giám đốc | 400 | 3.200 | 80 |
| P1 | Trưởng bộ phận | 250 | 750 | 15 |
| P1 | Giám đốc | 250 | 2.250 | 45 |
| P2 | Trưởng bộ phận | 400 | 720 | 8 |
| P2 | Giám đốc | 100 | 900 | 16 |

Để kiểm tra ảnh hưởng của thay đổi cơ cấu, dùng cơ cấu P0 làm cơ cấu tham chiếu cố định: **20% trưởng bộ phận, 80% giám đốc**. Đây là lựa chọn phân tích đã thống nhất cho bài tập, không phải cơ cấu bắt buộc cho mọi doanh nghiệp.

### 6.2. Yêu cầu thực hành

1. Tính thời gian chờ trung bình và tỷ lệ sai cấp cho từng dòng.
2. Đánh giá từng phân khúc ở P1 so với mốc thí điểm.
3. Tính mức đạt lợi ích cuối kỳ cho từng phân khúc tại P2, theo từng chỉ số.
4. Tính số toàn hệ thống thực tế của P0, P1 và P2. Cơ cấu phiếu đã thay đổi thế nào?
5. Tính lại hai chỉ số theo cơ cấu tham chiếu P0. Kết luận về thời gian chờ có thay đổi không?
6. Viết một kết luận ngắn cho chủ sở hữu lợi ích, nêu phần đã đạt, phần chưa đạt và giới hạn bằng chứng.
7. Đề xuất hành động tiếp theo mà không tự thay đổi cấp duyệt hay hạ mục tiêu.

Hãy tự làm các phép tính trước khi xem phần đối chiếu.

## 7. Tự đối chiếu kết quả

### 7.1. Kết quả từng phân khúc và giai đoạn

| Kỳ | Phân khúc | Giờ chờ trung bình | Tỷ lệ sai cấp |
|---|---|---:|---:|
| P0 | Trưởng bộ phận | 400 / 100 = 4 | 10 / 100 = 10% |
| P0 | Giám đốc | 3.200 / 400 = 8 | 80 / 400 = 20% |
| P1 | Trưởng bộ phận | 750 / 250 = 3 | 15 / 250 = 6% |
| P1 | Giám đốc | 2.250 / 250 = 9 | 45 / 250 = 18% |
| P2 | Trưởng bộ phận | 720 / 400 = 1,8 | 8 / 400 = 2% |
| P2 | Giám đốc | 900 / 100 = 9 | 16 / 100 = 16% |

**Đánh giá P1:**

- Nhóm trưởng bộ phận đạt cả hai mốc thí điểm: 3 giờ và 6%.
- Nhóm giám đốc không đạt cả hai mốc: 9 giờ lớn hơn 6,5 giờ; 18% lớn hơn 11%.
- Thời gian chờ nhóm giám đốc còn xấu hơn cơ sở 8 giờ. Không nên đợi đến P2 mới ghi nhận tín hiệu này.

**Đánh giá P2 theo lợi ích cuối kỳ:**

| Phân khúc | Chỉ số | Phép tính mức đạt lợi ích | Kết quả | Đạt mục tiêu P2? |
|---|---|---|---:|---|
| Trưởng bộ phận | Giờ chờ | (4 - 1,8) / (4 - 2) | 110% | Có |
| Trưởng bộ phận | Sai cấp | (10% - 2%) / (10% - 1%) | 88,9% | Chưa |
| Giám đốc | Giờ chờ | (8 - 9) / (8 - 5) | -33,3% | Chưa, còn xấu hơn cơ sở |
| Giám đốc | Sai cấp | (20% - 16%) / (20% - 2%) | 22,2% | Chưa |

Phép tính sai cấp sử dụng cùng đơn vị ở tử và mẫu. Với nhóm trưởng bộ phận, giảm được 8 điểm phần trăm trên cam kết giảm 9 điểm phần trăm, nên mức đạt là khoảng 88,9%.

Nhóm giám đốc có giảm sai cấp 4 điểm phần trăm nhưng vẫn ở mức 16%, xa mục tiêu 2%. Chỉ ghi “đã cải thiện” là thiếu thông tin để ra quyết định.

### 7.2. Số gộp theo khối lượng thực tế

Không lấy trung bình không trọng số của hai nhóm. Cộng tổng giờ và tổng số phiếu trước khi chia:

| Kỳ | Tổng phiếu | Tổng giờ chờ | Giờ chờ trung bình thực tế | Phiếu sai cấp | Tỷ lệ sai cấp thực tế |
|---|---:|---:|---:|---:|---:|
| P0 | 500 | 3.600 | 7,2 | 90 | 18% |
| P1 | 500 | 3.000 | 6 | 60 | 12% |
| P2 | 500 | 1.620 | 3,24 | 24 | 4,8% |

Từ P0 đến P2:

- Thời gian chờ trung bình thực tế giảm từ 7,2 xuống 3,24 giờ, tức giảm 55%.
- Tỷ lệ sai cấp thực tế giảm từ 18% xuống 4,8%, tức giảm 13,2 điểm phần trăm.
- Tỷ trọng nhóm trưởng bộ phận tăng từ 20% lên 80%; tỷ trọng nhóm giám đốc giảm từ 80% xuống 20%.

Số thực tế này phản ánh trải nghiệm trung bình của tập phiếu từng kỳ. Nó vẫn hữu ích cho vận hành. Tuy nhiên, mức giảm 55% không thể được hiểu toàn bộ là cải thiện hiệu năng xử lý khi cơ cấu phiếu đã đổi mạnh.

Đặc biệt, không lấy 3,24 giờ của cơ cấu P2 để so với một mục tiêu gộp được xây từ cơ cấu P0. Với cơ cấu P2, mục tiêu gộp tương ứng là:

~~~text
Giờ chờ mục tiêu theo cơ cấu P2 = 80% × 2 + 20% × 5 = 2,6 giờ
Sai cấp mục tiêu theo cơ cấu P2 = 80% × 1% + 20% × 2% = 1,2%
~~~

Vì vậy ngay cả số gộp thực tế P2 cũng chưa đạt mục tiêu phù hợp với cơ cấu của chính kỳ đó: 3,24 giờ lớn hơn 2,6 giờ và 4,8% lớn hơn 1,2%.

### 7.3. Chuẩn hóa về cùng cơ cấu để nhìn rõ hơn

Để tách bớt ảnh hưởng của việc thay đổi tỷ trọng hai nhóm, giữ trọng số tham chiếu ở mức 20% và 80% cho mọi kỳ:

~~~text
Giờ chờ chuẩn hóa
= 20% × Giờ chờ nhóm trưởng bộ phận
  + 80% × Giờ chờ nhóm giám đốc

Tỷ lệ sai cấp chuẩn hóa
= 20% × Tỷ lệ sai cấp nhóm trưởng bộ phận
  + 80% × Tỷ lệ sai cấp nhóm giám đốc
~~~

| Kỳ | Giờ chờ chuẩn hóa theo cơ cấu P0 | Sai cấp chuẩn hóa theo cơ cấu P0 |
|---|---:|---:|
| P0 | 0,2 × 4 + 0,8 × 8 = 7,2 | 0,2 × 10% + 0,8 × 20% = 18% |
| P1 | 0,2 × 3 + 0,8 × 9 = 7,8 | 0,2 × 6% + 0,8 × 18% = 15,6% |
| P2 | 0,2 × 1,8 + 0,8 × 9 = 7,56 | 0,2 × 2% + 0,8 × 16% = 13,2% |
| Mục tiêu P2 | 0,2 × 2 + 0,8 × 5 = 4,4 | 0,2 × 1% + 0,8 × 2% = 1,8% |

Theo cơ cấu tham chiếu cố định:

- Thời gian chờ P2 là 7,56 giờ, cao hơn cơ sở 7,2 giờ **5%**.
- Sai cấp P2 là 13,2%, vẫn cải thiện so với 18%, nhưng thấp hơn nhiều so với mức cải thiện mà số gộp thực tế gợi ra.
- Mức đạt lợi ích thời gian chờ là (7,2 - 7,56) / (7,2 - 4,4), xấp xỉ **-12,9%**.
- Mức đạt lợi ích sai cấp là (18% - 13,2%) / (18% - 1,8%), xấp xỉ **29,6%**.

Chuẩn hóa không thay thế số thực tế và không tạo ra một kết quả vận hành đã xảy ra. Nó trả lời câu hỏi giả định: **nếu cơ cấu hai nhóm giữ như P0, các mức xử lý quan sát được sẽ tạo ra bình quân nào?**

Cách chuẩn hóa này mới kiểm soát một yếu tố là tỷ trọng hai cấp duyệt. Khác biệt về độ phức tạp bên trong từng nhóm, nhân sự, mùa vụ hoặc hỗ trợ vận hành vẫn có thể ảnh hưởng kết quả.

## 8. Từ kết quả đo đến quyết định quản lý lợi ích

### 8.1. Đọc ma trận thay vì chỉ đọc một màu trạng thái

Bản ghi lợi ích nên có một dòng cho mỗi cặp phân khúc và chỉ số:

| Phân khúc/chỉ số tại P2 | Kết luận | Hành động phù hợp | Vai trò chịu trách nhiệm đề xuất |
|---|---|---|---|
| Trưởng bộ phận, thời gian chờ | Vượt mục tiêu trong kỳ | Duy trì cách làm, theo dõi khả năng giữ kết quả | Chủ quy trình duyệt phiếu |
| Trưởng bộ phận, sai cấp | Có cải thiện, chưa đạt | Phân tích 8 phiếu sai để tìm lỗi quy tắc, dữ liệu hay thao tác | Chủ quy trình phối hợp nhóm hệ thống |
| Giám đốc, thời gian chờ | Xấu hơn cơ sở, chưa đạt | Kiểm tra hàng chờ, năng lực xử lý và các lần chuyển lại | Chủ quy trình cùng bộ phận phê duyệt |
| Giám đốc, sai cấp | Cải thiện ít so với cam kết | Kiểm tra các ca từ 20 triệu đồng, điểm biên và cách hệ thống chuyển cấp | Chủ sở hữu quy tắc nghiệp vụ |

Đây là đề xuất vai trò để thống nhất trách nhiệm, không phải bằng chứng đã xác định được nguyên nhân. BA hỗ trợ phân tích và quản lý bằng chứng; người sở hữu lợi ích chịu trách nhiệm về kết quả và lựa chọn can thiệp.

### 8.2. Một kết luận mẫu cho người quyết định

> Tại P2, thời gian chờ nhóm trưởng bộ phận đạt 1,8 giờ, vượt mục tiêu 2 giờ; sai cấp của nhóm này còn 2%, chưa đạt mục tiêu 1%. Nhóm giám đốc chưa đạt cả hai chỉ số, với thời gian chờ 9 giờ và sai cấp 16%. Bình quân thực tế toàn hệ thống giảm mạnh nhưng chịu ảnh hưởng lớn của việc tỷ trọng phiếu trưởng bộ phận tăng từ 20% lên 80%. Khi giữ cơ cấu P0, thời gian chờ tăng từ 7,2 lên 7,56 giờ. Chưa đủ cơ sở tuyên bố lợi ích đã đạt trên toàn quy trình hoặc quy toàn bộ thay đổi số liệu cho giải pháp mới. Đề nghị ưu tiên phân tích nhóm giám đốc và các phiếu sai cấp trước khi quyết định mở rộng dựa trên kết quả hiện tại.

Một báo cáo tốt cho biết điều gì đã đạt mà không làm mất phần chưa đạt. Tránh kết luận chung như “dự án thành công 90%” nếu không có quy tắc tổng hợp đã được phê duyệt.

### 8.3. Hành động cần có điều kiện đóng

Ví dụ kế hoạch theo dõi sau đánh giá:

1. **Kiểm tra tính đúng của dữ liệu:** đối chiếu mã phiếu, thời điểm đủ điều kiện, cấp thực tế, cấp đúng và thời điểm quyết định; xác nhận các ca biên 20 triệu đồng.
2. **Phân tích nguyên nhân nhóm giám đốc:** dùng nhật ký quy trình để tách chờ trước chuyển cấp, chờ tại cấp đúng và thời gian mất do chuyển lại. Không tự khẳng định thiếu nhân sự khi chưa có bằng chứng.
3. **Can thiệp có kiểm soát:** sửa lỗi chuyển cấp nếu được xác nhận; thống nhất cách xử lý hàng chờ với người có thẩm quyền; giữ nguyên quy tắc phân cấp.
4. **Đo lại:** sau can thiệp, dùng cửa sổ 10 ngày làm việc tương đương, cùng định nghĩa và báo cáo cả phiếu còn chờ.
5. **Điều kiện xem xét mở rộng:** mọi nhóm đạt mốc của giai đoạn mở rộng, không có vi phạm cổng đầu vào chưa xử lý, và chất lượng dữ liệu đủ để so sánh. Nếu muốn chấp nhận ngoại lệ, người có thẩm quyền phải quyết định rõ phạm vi, rủi ro và thời hạn.

Ngưỡng đánh giá của giai đoạn tương lai cần được chốt trước khi xem dữ liệu kỳ đó. Không hạ mục tiêu sau khi thấy kết quả rồi trình bày như đã đạt cam kết ban đầu.

## 9. Kiểm tra độ tin cậy trước khi công nhận lợi ích

### 9.1. Kiểm tra số liệu và khả năng so sánh

BA cần xác nhận:

- Đường cơ sở và kỳ sau dùng cùng đơn vị, lịch giờ và quy tắc đếm.
- Mẫu số không đổi từ “tất cả phiếu đủ điều kiện” sang “chỉ phiếu xử lý thành công”.
- Phân khúc dựa trên cấp đúng, không dựa trên cấp chuyển thực tế.
- Phiếu bị trả bổ sung và số tiền không hợp lệ không bị tính như phiếu đã duyệt nhanh.
- Các lần chuyển lại không làm mất thời gian chờ hoặc xóa lịch sử sai cấp.
- Số gộp có thể truy ngược về từng nhóm; tổng giờ, số phiếu và số phiếu lỗi đối soát được.
- Nếu thiếu một nhóm ở một kỳ, ghi là thiếu dữ liệu; không tự coi nhóm đó có tỷ lệ lỗi bằng 0.
- Có ghi nhận quy mô mẫu và số phiếu còn chờ, không chỉ phần trăm.

Với mẫu nhỏ, một vài phiếu có thể làm tỷ lệ dao động mạnh. Bài tập chỉ đánh giá số liệu quan sát theo các ngưỡng đã cho, chưa kiểm định độ chắc chắn thống kê hay khả năng giữ kết quả ở những kỳ khác.

### 9.2. Cải thiện quan sát được chưa tự chứng minh quan hệ nhân quả

So sánh trước-sau cho thấy kết quả thay đổi, nhưng chưa đủ để biết toàn bộ thay đổi đến từ giải pháp. Những yếu tố cần kiểm tra có thể gồm:

- Cơ cấu giá trị và độ khó của phiếu.
- Số người duyệt có mặt và lượng hỗ trợ trong kỳ.
- Cao điểm công việc, ngày nghỉ và thay đổi chính sách liên quan.
- Mức độ sử dụng thật của quy trình mới.
- Thay đổi cách ghi nhận dữ liệu.

Nếu có nhóm đối chứng phù hợp hoặc triển khai theo từng đợt, BA có thể thiết kế so sánh tốt hơn. Nhóm đối chứng phải có cơ sở so sánh, không chọn tùy tiện một nhóm vốn có đặc điểm khác hẳn.

Trong bài thực hành, không có nhóm đối chứng và chỉ chuẩn hóa được cơ cấu hai cấp. Vì vậy dùng cách diễn đạt “kết quả quan sát trong kỳ” hoặc “lợi ích ghi nhận theo phép đo”, không khẳng định “giải pháp gây ra toàn bộ mức giảm”.

### 9.3. Không tự quy đổi mọi giờ chờ thành tiền tiết kiệm

Giờ chờ của phiếu là thời gian trôi qua trong quy trình, không mặc nhiên là giờ lao động được giải phóng. Giảm 1.000 giờ chờ cộng dồn không đồng nghĩa giảm 1.000 giờ công.

Muốn công nhận lợi ích tài chính, cần thêm bằng chứng về cơ chế chuyển đổi, chẳng hạn giảm công thao tác thực tế, giảm chi phí phát sinh hoặc khả năng dùng năng lực được giải phóng. Không cộng cùng một lợi ích dưới hai tên khác nhau.

Bộ dữ liệu này chưa có chi phí và thời gian thao tác, nên không tính ROI hay tiền tiết kiệm.

## 10. Mẫu hồ sơ đánh giá có thể dùng lại

Với mỗi lợi ích, BA có thể dùng cấu trúc sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mã lợi ích và chủ sở hữu | Ai chịu trách nhiệm công nhận, duy trì kết quả |
| Yêu cầu/quy tắc liên quan | Thay đổi nào được kỳ vọng tạo lợi ích; các ràng buộc không được vi phạm |
| Phân khúc | Quy tắc phân nhóm và cách xử lý thay đổi nhóm |
| Giai đoạn, cửa sổ đo | Thời điểm bắt đầu/kết thúc, đoàn hệ phiếu, ngày chốt dữ liệu |
| Chỉ số và chiều tốt lên | Tên, đơn vị, điểm bắt đầu/kết thúc, tử số và mẫu số |
| B, T, A | Đường cơ sở, mục tiêu mốc hiện tại, mục tiêu cuối kỳ và quan sát |
| Quy mô và chất lượng mẫu | Số phiếu, số còn chờ, dữ liệu thiếu, phạm vi được loại có lý do |
| Mức đạt | Đạt ngưỡng mốc hiện tại hay chưa; phần lợi ích cuối kỳ đã đạt |
| Ảnh hưởng cơ cấu | Trọng số thực tế, cơ cấu tham chiếu và kết quả chuẩn hóa nếu có |
| Giới hạn bằng chứng | Yếu tố gây nhiễu và phần chưa thể kết luận |
| Quyết định và hành động | Duy trì, điều chỉnh, mở rộng hoặc tạm dừng; người phụ trách |
| Lần đánh giá tiếp theo | Điều kiện đo lại, ngưỡng đóng và ngày xem xét |

Không cần đưa tất cả trường lên một trang trình bày. Tuy nhiên, hồ sơ chi tiết phải đủ để người khác tái tạo phép tính và hiểu giới hạn của kết luận.

## 11. Tóm tắt

- Đánh giá lợi ích cần tách theo nhóm có ý nghĩa và theo giai đoạn có cam kết rõ ràng.
- Giữ nguyên quy tắc đầu vào: số tiền nguyên dương trước, chứng từ sau, rồi mới chọn cấp duyệt.
- Đo thời gian chờ và sai cấp bằng mẫu số, mốc thời gian và cách đếm nhất quán.
- Phân biệt giảm so với cơ sở, đạt mốc giai đoạn và đạt phần lợi ích cuối kỳ.
- Báo cả kết quả từng nhóm lẫn số gộp; dùng cơ cấu cố định khi cần kiểm tra ảnh hưởng thay đổi khối lượng.
- Một kết luận hữu ích chỉ ra phần đã đạt, phần chưa đạt, giới hạn bằng chứng và hành động có người chịu trách nhiệm.

