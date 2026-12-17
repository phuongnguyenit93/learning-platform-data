# Mô phỏng kịch bản về khối lượng, nguồn lực và thời gian xử lý

Một quy trình đang chờ lâu có thể được đề nghị thêm người hoặc tự động hóa một bước. Nhưng thêm người ở đâu, khối lượng tăng bao nhiêu thì tắc nghẽn và việc rút ngắn một task có cải thiện toàn trình không? Business Analyst (BA) có thể dùng mô phỏng kịch bản để kiểm tra những câu hỏi đó trước khi đề xuất thay đổi.

Mô phỏng là một mô hình thử nghiệm dựa trên dữ liệu, quy tắc và giả định đã nêu. Kết quả giúp so sánh phương án trong phạm vi mô hình, không tự chứng minh hiệu quả thực tế. Bài học sử dụng duyệt phiếu đề nghị chi để thực hành mô phỏng theo sự kiện và phân tích ảnh hưởng của khối lượng, nguồn lực, thời gian xử lý.

## 1. Kết quả cần đạt

Sau bài học, người học có thể:

- Phân biệt ước lượng công suất trung bình với mô phỏng hàng đợi theo thời điểm.
- Xác định đầu vào, nguồn lực, quy tắc xếp hàng và ranh giới đo.
- Lần theo thời điểm sẵn sàng, bắt đầu, hoàn tất và chờ của một phiếu.
- Mô hình hóa việc trả bổ sung mà không chọn cấp duyệt quá sớm.
- So sánh các kịch bản trên cùng bộ phiếu và định nghĩa chỉ số.
- Giải thích vì sao thêm người ở một bước có thể chỉ chuyển thời gian chờ sang bước khác.
- Nêu giới hạn của mô hình trước khi chuyển kết quả thành đề xuất thực tế.

## 2. Mô phỏng cần trả lời một câu hỏi cụ thể

Một câu hỏi tốt có thay đổi và kết quả cần quan sát:

| Câu hỏi | Thay đổi được thử | Kết quả quan sát |
|---|---|---|
| Khối lượng tăng có làm vượt năng lực duyệt không? | Số phiếu đủ điều kiện đến mỗi giờ | Tải theo từng cấp và tồn đọng |
| Thêm người tiếp nhận có giảm thời gian toàn trình không? | Số nguồn lực kiểm tra đầu vào | Thời gian trước duyệt, hàng đợi và thời điểm hoàn tất |
| Thêm người đủ thẩm quyền ở cấp giám đốc có hiệu quả không? | Nguồn lực của đúng nhóm duyệt | Chờ tại nhóm đó, lead time và số hoàn tất |
| Chuẩn bị hồ sơ tốt hơn có giúp xét duyệt nhanh hơn không? | Thời gian thực hiện công đoạn, nếu có căn cứ | Kết quả thời lượng và điều kiện chất lượng |

Không bắt đầu bằng “mô phỏng toàn bộ doanh nghiệp”. Chọn phạm vi đủ để kiểm tra quyết định đang cân nhắc, rồi ghi những yếu tố chưa được mô hình hóa.

Một mô hình đơn giản nhưng rõ giả định có thể hữu ích hơn mô hình nhiều biến nhưng không biết tham số lấy từ đâu.

## 3. Phân biệt ba lớp thông tin

| Lớp | Ví dụ trong bài | Cách sử dụng |
|---|---|---|
| Quy tắc nghiệp vụ phải giữ | Thiếu chứng từ phải bổ sung trước khi chọn cấp | Không thay đổi chỉ để mô hình chạy nhanh |
| Dữ liệu đo hoặc dữ liệu thực hành | Thời điểm phiếu đến, số tiền, tình trạng chứng từ | Là đầu vào cho phép mô phỏng |
| Giả định thử nghiệm | Một người tiếp nhận, xử lý hợp lệ mất 2 phút | Phải ghi rõ và kiểm tra độ nhạy |

Thời gian giả định không trở thành SLA. Số người trong mô hình không tự tạo thẩm quyền cho người thật. Kết quả “nhanh hơn” không cho phép bỏ kiểm tra hoặc đổi cấp duyệt.

Trong bài, các thời lượng và nguồn lực đều là giả định học tập. Không có dữ liệu xác nhận rằng một doanh nghiệp thực tế xử lý đúng các thời lượng này.

## 4. Ước lượng công suất trước khi dựng hàng đợi

### 4.1. Công suất lý thuyết của một nhóm nguồn lực

Nếu có c người đủ khả năng thực hiện cùng một loại công việc và thời gian thực hiện trung bình là s phút/phiếu:

```text
Công suất lý thuyết mỗi giờ = c × 60 / s

Tải tương đối
  = Tốc độ phiếu đến mỗi giờ
    / Công suất lý thuyết mỗi giờ
```

Công thức là bước sàng lọc. Nó chưa mô tả đến dồn, nghỉ, thời gian chuyển việc, biến động xử lý hoặc việc một người phải làm nhiều loại công việc.

Ví dụ, một người mất 15 phút/phiếu có công suất lý thuyết 4 phiếu/giờ khi toàn bộ giờ đó khả dụng cho công việc. Không lấy thời gian lịch của cả ngày làm thời gian khả dụng nếu người đó chỉ dành một phần thời gian để duyệt.

### 4.2. Phải tính theo nhánh và thẩm quyền

Ví dụ công suất sau là **một bài ước lượng độc lập ở mức trung bình**, không phải cách diễn giải tám phiếu đến dồn ở phần thực hành.

Giả định có một trưởng bộ phận mất 10 phút/phiếu và một giám đốc mất 15 phút/phiếu. Trong luồng phiếu đã đủ điều kiện đến hàng đợi duyệt, 60% thuộc trưởng bộ phận, 40% thuộc giám đốc.

| Phiếu đủ điều kiện đến mỗi giờ | Tải đến trưởng bộ phận | Tải đến giám đốc | Mức tải trưởng bộ phận, công suất 6/giờ | Mức tải giám đốc, công suất 4/giờ |
|---:|---:|---:|---:|---:|
| 8 | 4,8/giờ | 3,2/giờ | 80% | 80% |
| 10 | 6/giờ | 4/giờ | 100% | 100% |
| 12 | 7,2/giờ | 4,8/giờ | 120% | 120% |

Các giá trị 4,8 hoặc 3,2 là tốc độ trung bình, không phải một phần phiếu được xử lý riêng.

Nếu tải trung bình vượt công suất duy trì, tồn đọng có xu hướng tăng khi dòng đến tiếp tục. Mức 100% không có dư địa cho biến động, gián đoạn hoặc công việc phát sinh. Dù một lịch đến đều hoàn toàn có thể tạo ra kết quả khác, không nên coi 100% là bằng chứng quy trình có thể hấp thụ đến dồn.

Mức dưới 100% cũng chưa bảo đảm chờ ngắn. Hai nhóm có cùng tải trung bình nhưng một nhóm nhận phiếu dồn trong vài phút có thể có hàng đợi khác hẳn.

Nếu tăng lên hai người đủ thẩm quyền giám đốc ở dòng 12 phiếu/giờ, nhóm đó có công suất 8/giờ, tải 60%. Trưởng bộ phận vẫn ở 120%. Tăng nguồn lực một nhánh chưa giải quyết nhánh còn lại.

## 5. Dữ liệu cần cho mô phỏng theo thời điểm

| Thành phần | Nội dung cần xác định |
|---|---|
| Đơn vị | Một phiếu, có mã giữ nguyên khi bổ sung |
| Dòng đến | Thời điểm từng phiếu đến hoặc phân bố thời gian giữa các phiếu |
| Kiểm tra và định tuyến | Điều kiện hợp lệ, chứng từ, ngưỡng cấp duyệt |
| Nguồn lực | Số người, vai trò, thời gian khả dụng, công việc được phép thực hiện |
| Thời gian xử lý | Mỗi lần phục vụ mất bao lâu; có thay đổi theo loại phiếu không |
| Xếp hàng | FIFO hay ưu tiên theo một quy tắc đã xác nhận |
| Vòng quay lại | Khi nào phiếu bổ sung quay lại, cần kiểm tra lại gì |
| Thời điểm chốt | Khi nào đếm hoàn tất, đang chờ và đang xử lý |
| Chỉ số | Lead time, chờ theo hàng đợi, số hoàn tất, sai cấp, dữ liệu thiếu |

FIFO trong bài nghĩa là phục vụ theo thời điểm vào hàng đợi của nhóm tương ứng. Nếu hai phiếu cùng sẵn sàng, dùng thứ tự mã để phân định trong mô hình. Quy tắc này là giả định thực hành, không phải chính sách ưu tiên đã có.

Nếu một người hỗ trợ hai nhóm, phải mô hình hóa lịch dùng chung. Không tính cùng một người như hai nguồn lực độc lập cùng lúc.

## 6. Quy tắc duyệt chi bắt buộc

Mọi kịch bản trong bài phải giữ:

1. Kiểm tra số tiền trước: phải là số nguyên dương. Số 0, số âm hoặc có phần thập phân không hợp lệ; không làm tròn để vượt kiểm tra.
2. Nếu số tiền hợp lệ nhưng thiếu chứng từ, trả bổ sung trước khi chọn cấp duyệt.
3. Khi số tiền hợp lệ và chứng từ đủ:
   - Dưới 20.000.000 đồng: trưởng bộ phận duyệt.
   - Từ 20.000.000 đồng: giám đốc duyệt, gồm đúng ngưỡng.
4. Đo thời gian chờ và tỷ lệ sai cấp.

Chọn cấp là định tuyến đến nơi có trách nhiệm xem xét; không phải tự động đồng ý khoản chi. Mô hình kết thúc ở quyết định của cấp phù hợp, chưa mô tả thanh toán.

Danh mục chứng từ không được cung cấp. Dữ liệu đủ/thiếu trong bài là kết quả đã cho, không cần tự tạo thêm danh mục bắt buộc.

## 7. Thiết lập mô hình cơ sở

### 7.1. Nguồn lực và thời lượng giả định

Đặt thời điểm đầu là t = 0 phút. Không có lịch nghỉ, gián đoạn hoặc công việc ngoài mô hình.

| Nguồn lực/hoạt động | Số nguồn lực cơ sở | Thời lượng giả định |
|---|---:|---|
| Tiếp nhận và kiểm tra đầu vào | 1 | Kiểm tra số tiền 1 phút; nếu hợp lệ, kiểm tra chứng từ thêm 1 phút |
| Trưởng bộ phận | 1 | Xem xét và quyết định 10 phút/phiếu |
| Giám đốc | 1 | Xem xét và quyết định 15 phút/phiếu |
| Bổ sung ngoài hàng đợi duyệt | Không chiếm người duyệt | Riêng phiếu thiếu chứng từ của đề: quay lại sau 20 phút kể từ lúc trả |

Một người tiếp nhận làm liên tục hai bước kiểm tra của một phiếu hợp lệ về số tiền, nên lần kiểm tra đó chiếm 2 phút. Phiếu sai số tiền chỉ chiếm 1 phút rồi được trả; không kiểm tra chứng từ tiếp.

Bản bổ sung quay lại hàng đợi kiểm tra và được kiểm tra lại từ số tiền, mất 2 phút nếu hợp lệ và đủ chứng từ. Giả định này giữ đúng thứ tự trước khi chọn cấp.

Khoảng 20 phút đáp ứng bổ sung là thời gian bên ngoài công đoạn duyệt, có thể gồm chuẩn bị và chờ. Không coi đó là 20 phút lao động liên tục hoặc thời gian chờ người duyệt.

### 7.2. Dữ liệu tám phiếu đến dồn

| Mã | Đến tại t, phút | Số tiền, đồng | Chứng từ lần đầu |
|---|---:|---:|---|
| P01 | 0 | 10.000.000 | Đủ |
| P02 | 1 | 20.000.000 | Đủ |
| P03 | 2 | 15.000.000 | Đủ |
| P04 | 3 | 25.000.000 | Đủ |
| P05 | 4 | 20.000.000 | Thiếu |
| P06 | 5 | 0 | Chưa kiểm tra |
| P07 | 6 | 19.999.999 | Đủ |
| P08 | 7 | 20.000.000 | Đủ |

P05 bổ sung đủ chứng từ sau thời gian đã giả định và giữ nguyên số tiền. P06 chưa có bản sửa hợp lệ quay lại trong phạm vi mô hình. P06 không được đưa vào hàng đợi duyệt.

Đây là một đợt đến dồn trong 8 phút, không phải dòng đều 8 phiếu/giờ. Không lấy trung bình theo một giờ rồi thay thế lịch đến cụ thể này.

### 7.3. Quy tắc xử lý sự kiện

- Nguồn lực rảnh nhận phiếu đầu hàng đợi phù hợp.
- Không ngắt một phiếu đang xử lý để nhận phiếu khác.
- Khi cùng thời điểm có hoàn tất và phiếu đến, cập nhật hoàn tất để giải phóng nguồn lực rồi xét hàng đợi.
- Nếu có nhiều nguồn lực rảnh trong cùng nhóm, dùng thứ tự mã nguồn lực làm quy ước phân công.
- Chỉ tạo phân công cấp duyệt sau lần kiểm tra cho kết quả đủ điều kiện.

Không có người xem xét nào kiêm làm người tiếp nhận trong mô hình. Không có lỗi định tuyến ngẫu nhiên được thêm vào.

## 8. Cách mô phỏng bằng bảng sự kiện

Với một hàng đợi một người, phục vụ FIFO:

```text
Bắt đầu phiếu i
  = max(Thời điểm phiếu i sẵn sàng, Thời điểm người xử lý rảnh)

Hoàn tất phiếu i
  = Bắt đầu phiếu i + Thời gian xử lý

Chờ phiếu i
  = Bắt đầu phiếu i − Thời điểm phiếu i sẵn sàng
```

Đối với nhiều người cùng nhóm, chọn người có thời điểm khả dụng sớm nhất theo quy tắc đã định, rồi dùng cùng cách tính. Phiếu quay lại phải được đưa vào lịch sự kiện theo thời điểm quay lại; không tùy ý xếp nó ngay sau bản đầu.

### 8.1. Ví dụ đầu hàng đợi tiếp nhận

P01 đến t = 0, người tiếp nhận rảnh, nên kiểm tra 0–2. P02 đến t = 1 nhưng phải chờ đến 2, kiểm tra 2–4. P03 đến t = 2 và đứng sau P02 theo FIFO, nên kiểm tra 4–6.

Không lấy thời điểm P03 đến là lúc P03 đã sẵn sàng cho người duyệt. Phiếu chỉ sẵn sàng cho duyệt sau kiểm tra đủ điều kiện.

### 8.2. Hai phạm vi báo cáo

Bài dùng hai phạm vi khác nhau, được giữ riêng:

1. **Chốt tại t = 40 phút:** đếm bao nhiêu trong tám phiếu đã có quyết định, đang chờ hoặc đang xử lý.
2. **Chạy mô hình tiếp đến khi bảy phiếu có thể hoàn thành đã kết thúc:** so sánh thời lượng trên cùng bảy phiếu P01, P02, P03, P04, P05, P07, P08.

P06 vẫn ở trạng thái chờ sửa. Không giả định nó tự trở thành hợp lệ.

Số trung bình của cả bảy phiếu ở phạm vi thứ hai là kết quả chạy tiếp của mô hình, không phải số đã quan sát đầy đủ tại phút 40.

## 9. Thiết kế các kịch bản thay đổi

Mọi kịch bản dùng cùng tám phiếu, lịch đến và quy tắc đầu vào.

| Kịch bản | Tiếp nhận | Trưởng bộ phận | Giám đốc | Thời gian duyệt giám đốc |
|---|---:|---:|---:|---:|
| S0 — Cơ sở | 1 | 1 | 1 | 15 phút |
| S1 — Thêm nguồn lực giám đốc | 1 | 1 | 2 | 15 phút/người |
| S2 — Thêm người tiếp nhận | 2 | 1 | 1 | 15 phút |
| S3 — Rút ngắn công đoạn giám đốc | 1 | 1 | 1 | 10 phút |

S1 giả định có hai người độc lập đều đủ thẩm quyền thực hiện vai trò giám đốc trong phạm vi cần xét. Nếu thực tế chỉ có một người có thẩm quyền, tính khả thi chưa được xác nhận. Không biến một người thành hai nguồn lực hoặc tự trao thẩm quyền cho người khác.

S3 là giả thuyết giảm thời gian nhờ cách chuẩn bị hoặc hỗ trợ xử lý, vẫn giữ đủ kiểm tra và quyết định. Cần dữ liệu thực tế chứng minh có thể đạt 10 phút mà không làm giảm chất lượng. Mô hình không chứng minh giả thuyết đó đúng.

S2 giả định hai người tiếp nhận dùng một hàng đợi chung, cùng khả năng làm việc. Không tăng nguồn lực duyệt.

Thay từng yếu tố giúp đọc tác động. Nếu cùng lúc đổi số người, thời gian, lịch đến và quy tắc xếp hàng, cần một thiết kế so sánh rõ hơn để biết yếu tố nào tạo khác biệt.

## 10. Chỉ số dùng để so sánh

| Chỉ số | Định nghĩa trong bài |
|---|---|
| Chờ hàng đợi duyệt | Bắt đầu xem xét thực tế − thời điểm phân công sau kiểm tra đủ điều kiện |
| Lead time | Hoàn tất quyết định − thời điểm phiếu đến lần đầu |
| Tỷ lệ hoàn thành tại phút 40 | Số mã phiếu trong đợt đã có quyết định tại hoặc trước phút 40 / 8 |
| Thời điểm quyết định cuối của nhóm có thể hoàn thành | Mốc cuối trong bảy phiếu hợp lệ sau bổ sung nếu cần |
| Tỷ lệ sai cấp | Phiếu đủ điều kiện sai ở lần phân công đầu / phiếu đủ điều kiện đã có lần phân công đầu |
| Tồn đọng theo trạng thái | Đang chờ duyệt, đang xem xét, đang chờ sửa đầu vào |

Với tỷ lệ sai cấp, sửa sau đó không xóa lỗi lần đầu. Phiếu chưa đủ điều kiện mà đã phân công là lỗi đầu vào riêng, không đưa vào mẫu số này. Mẫu số 0 thì chưa xác định.

Mô hình hiện định tuyến đúng theo quy tắc nên cho kết quả sai cấp 0 trên 7 phiếu đủ điều kiện đã phân công. Đây là hệ quả của cách dựng mô hình, không phải bằng chứng tỷ lệ sai cấp vận hành thực tế bằng 0%. Muốn nghiên cứu lỗi thao tác phải có dữ liệu và cơ chế lỗi được nêu riêng.

Nếu phiếu chưa bắt đầu tại mốc chốt, báo tuổi hàng đợi, không dùng 0 làm chờ kết thúc. Nếu đã bắt đầu nhưng thiếu mốc, báo thiếu dữ liệu. Mốc quyết định không thay cho mốc bắt đầu xem xét.

## 11. Thực hành

Phần này chỉ chứa đề bài. Hãy dựng bảng trước khi đọc phần tự đối chiếu.

### Bài 1. Mô phỏng cơ sở S0

Yêu cầu:

1. Lập thời điểm bắt đầu và kết thúc kiểm tra cho từng phiếu, gồm lần quay lại P05.
2. Xác định thời điểm P05 được trả, quay lại và đủ điều kiện phân công.
3. Nêu vì sao P06 không có cấp duyệt.
4. Lập lịch duyệt theo từng nhóm, tính chờ hàng đợi và lead time.
5. Tại phút 40, đếm hoàn tất và phân loại các phiếu còn mở.
6. Tính trung bình chờ và lead time khi chạy hết bảy phiếu có thể hoàn thành.

### Bài 2. So sánh nguồn lực và thời gian

Yêu cầu:

1. Mô phỏng S1 bằng hai người giám đốc dùng chung FIFO.
2. Mô phỏng S2 bằng hai người tiếp nhận, giữ một người mỗi cấp duyệt.
3. Mô phỏng S3 bằng thời gian giám đốc 10 phút.
4. So sánh số hoàn tất tại phút 40, mốc hoàn tất cuối, chờ trung bình và lead time trung bình trên cùng bảy phiếu.
5. Giải thích vì sao S2 có thể làm thời gian chờ tại hàng đợi duyệt tăng mà lead time giảm nhẹ.

### Bài 3. Khối lượng và giới hạn kết luận

Dùng ví dụ công suất trung bình ở mục 4, không trộn với lịch đến dồn của tám phiếu.

Yêu cầu:

1. Với 12 phiếu đủ điều kiện/giờ, tính tải nếu chỉ thêm một người giám đốc.
2. Nêu nhóm nào vẫn vượt công suất lý thuyết.
3. Giải thích vì sao tải 80% chưa xác định được một thời gian chờ cụ thể.
4. Nêu dữ liệu cần có để thay thời lượng cố định bằng thời lượng biến động.
5. Chỉ ra điều cần xác nhận trước khi đề xuất S1 hoặc S3 thành phương án thực tế.

## 12. Tự đối chiếu

### Đối chiếu Bài 1: lịch kiểm tra S0

| Phiếu/lần | Đến hàng đợi kiểm tra | Bắt đầu | Kết thúc | Kết quả |
|---|---:|---:|---:|---|
| P01 | 0 | 0 | 2 | Đủ điều kiện, trưởng bộ phận |
| P02 | 1 | 2 | 4 | Đủ điều kiện, giám đốc |
| P03 | 2 | 4 | 6 | Đủ điều kiện, trưởng bộ phận |
| P04 | 3 | 6 | 8 | Đủ điều kiện, giám đốc |
| P05 lần đầu | 4 | 8 | 10 | Thiếu chứng từ, trả bổ sung |
| P06 | 5 | 10 | 11 | Số tiền 0 không hợp lệ, trả sửa |
| P07 | 6 | 11 | 13 | Đủ điều kiện, trưởng bộ phận |
| P08 | 7 | 13 | 15 | Đủ điều kiện, giám đốc |
| P05 gửi lại | 30 | 30 | 32 | Đủ điều kiện, giám đốc |

P05 được trả tại phút 10, quay lại phút 30 vì thời gian đáp ứng giả định là 20 phút. Chỉ sau kiểm tra lại hoàn tất phút 32 mới chọn và phân công giám đốc. Không chọn cấp ở phút 10.

P06 dùng 1 phút kiểm tra số tiền và dừng. Không kiểm tra chứng từ, không tạo cấp, không làm tròn hay thay giá trị 0.

### Đối chiếu Bài 1: lịch duyệt S0

| Phiếu | Cấp | Vào hàng đợi duyệt | Bắt đầu | Hoàn tất | Chờ | Lead time |
|---|---|---:|---:|---:|---:|---:|
| P01 | Trưởng bộ phận | 2 | 2 | 12 | 0 | 12 |
| P02 | Giám đốc | 4 | 4 | 19 | 0 | 18 |
| P03 | Trưởng bộ phận | 6 | 12 | 22 | 6 | 20 |
| P04 | Giám đốc | 8 | 19 | 34 | 11 | 31 |
| P05 | Giám đốc | 32 | 49 | 64 | 17 | 60 |
| P07 | Trưởng bộ phận | 13 | 22 | 32 | 9 | 26 |
| P08 | Giám đốc | 15 | 34 | 49 | 19 | 42 |

Đơn vị trong bảng là phút. P08 đến hàng đợi giám đốc trước P05 nên được phục vụ trước. Không xếp P05 lên trước chỉ vì mã nhỏ hơn; mã chỉ phân định khi thời điểm vào hàng đợi bằng nhau.

Tổng chờ là **62 phút**, trung bình **62/7 ≈ 8,86 phút**. Tổng lead time là **209 phút**, trung bình **209/7 ≈ 29,86 phút**. Hai số này dùng toàn bộ bảy phiếu sau khi mô hình chạy tiếp đến phút 64.

Tại phút 40:

- Hoàn tất: P01, P02, P03, P04, P07, tổng 5.
- P08 đang xem xét, đã bắt đầu phút 34; không phải đang chờ bắt đầu.
- P05 đang chờ duyệt từ phút 32, tuổi hàng đợi là 8 phút tại mốc chốt.
- P06 đang chờ sửa số tiền, không nằm trong hàng đợi duyệt.

Tỷ lệ hoàn thành đợt tại phút 40 là **5/8 = 62,5%**. Không đổi mẫu số thành 7 chỉ vì P06 chưa hợp lệ khi chỉ số được định nghĩa trên toàn bộ đợt gửi.

Lead time trung bình của riêng năm phiếu đã xong tại phút 40 là **107/5 = 21,4 phút**. Nó khác 29,86 phút của cả bảy phiếu được chạy tiếp. Không dùng số thấp hơn của nhóm đã xong để khẳng định các phiếu còn mở cũng nhanh như vậy.

### Đối chiếu Bài 2: S1 thêm nguồn lực giám đốc

Lịch tiếp nhận và nhóm trưởng bộ phận không đổi. Hai người giám đốc có lịch:

| Phiếu | Vào hàng đợi | Bắt đầu | Hoàn tất | Chờ |
|---|---:|---:|---:|---:|
| P02 | 4 | 4 | 19 | 0 |
| P04 | 8 | 8 | 23 | 0 |
| P08 | 15 | 19 | 34 | 4 |
| P05 | 32 | 32 | 47 | 0 |

P02 dùng người thứ nhất; P04 dùng người thứ hai; P08 chờ người thứ nhất rảnh tại 19. P05 đến 32 khi một nguồn lực đã rảnh nên bắt đầu ngay.

Tổng chờ cả hai nhóm là **19 phút**, trung bình **19/7 ≈ 2,71 phút**. Tổng lead time là **166 phút**, trung bình **23,71 phút**. Quyết định cuối tại phút 47. Tại phút 40 có sáu phiếu đã hoàn tất, tỷ lệ **75%**; P05 đang xem xét, P06 chờ sửa.

### Đối chiếu Bài 2: S2 thêm người tiếp nhận

Lịch kiểm tra với hai người:

| Phiếu/lần | Bắt đầu | Kết thúc |
|---|---:|---:|
| P01 | 0 | 2 |
| P02 | 1 | 3 |
| P03 | 2 | 4 |
| P04 | 3 | 5 |
| P05 lần đầu | 4 | 6 |
| P06 | 5 | 6 |
| P07 | 6 | 8 |
| P08 | 7 | 9 |
| P05 gửi lại | 26 | 28 |

P05 được trả sớm hơn tại phút 6 nên quay lại tại 26, đủ điều kiện tại 28. Lịch duyệt:

| Phiếu | Vào hàng đợi | Bắt đầu | Hoàn tất | Chờ | Lead time |
|---|---:|---:|---:|---:|---:|
| P01 | 2 | 2 | 12 | 0 | 12 |
| P02 | 3 | 3 | 18 | 0 | 17 |
| P03 | 4 | 12 | 22 | 8 | 20 |
| P04 | 5 | 18 | 33 | 13 | 30 |
| P05 | 28 | 48 | 63 | 20 | 59 |
| P07 | 8 | 22 | 32 | 14 | 26 |
| P08 | 9 | 33 | 48 | 24 | 41 |

Tổng chờ là **79 phút**, trung bình **11,29 phút**. Tổng lead time là **205 phút**, trung bình **29,29 phút**. Quyết định cuối tại 63; có năm phiếu hoàn tất tại 40, tỷ lệ 62,5%.

Các phiếu sẵn sàng cho duyệt sớm hơn, nhưng nguồn lực duyệt chưa tăng. Một phần thời gian được chuyển từ phía trước sang hàng đợi duyệt. Vì mốc vào hàng đợi sớm hơn, số đo chờ có thể tăng dù lead time giảm nhẹ.

Không kết luận S2 làm toàn trình xấu hơn chỉ từ thời gian chờ duyệt. Cũng không kết luận thêm người tiếp nhận tạo cải thiện lớn: trong mô hình này, lead time và mốc cuối chỉ giảm ít.

### Đối chiếu Bài 2: S3 giảm thời gian giám đốc

Lịch tiếp nhận và trưởng bộ phận như S0. Giám đốc xử lý:

| Phiếu | Vào hàng đợi | Bắt đầu | Hoàn tất | Chờ |
|---|---:|---:|---:|---:|
| P02 | 4 | 4 | 14 | 0 |
| P04 | 8 | 14 | 24 | 6 |
| P08 | 15 | 24 | 34 | 9 |
| P05 | 32 | 34 | 44 | 2 |

Tổng chờ cả nhóm là **32 phút**, trung bình **4,57 phút**. Tổng lead time là **159 phút**, trung bình **22,71 phút**. Quyết định cuối tại 44; sáu phiếu hoàn tất tại 40, tỷ lệ 75%.

S3 có lead time trung bình thấp hơn S1 trong dữ liệu này nhưng chờ trung bình cao hơn S1. S3 rút ngắn chính thời gian phục vụ; S1 chủ yếu giảm chờ bằng thêm nguồn lực. Chọn phương án cần xem khả năng đạt thời gian giả định, thẩm quyền, chất lượng và nguồn lực thực tế.

### Bảng so sánh kết quả

Hai cột trung bình dùng cùng bảy phiếu sau khi chạy mô hình đến khi nhóm đó kết thúc.

| Kịch bản | Hoàn tất tại t = 40 trên 8 phiếu | Chờ duyệt trung bình | Lead time trung bình | Quyết định cuối của 7 phiếu |
|---|---:|---:|---:|---:|
| S0 | 5/8 = 62,5% | 8,86 phút | 29,86 phút | 64 |
| S1 | 6/8 = 75% | 2,71 phút | 23,71 phút | 47 |
| S2 | 5/8 = 62,5% | 11,29 phút | 29,29 phút | 63 |
| S3 | 6/8 = 75% | 4,57 phút | 22,71 phút | 44 |

Trong S0, tổng thời gian nguồn lực thực hiện kiểm tra là 17 phút, gồm cả lần kiểm tra lại P05. Trưởng bộ phận có 30 phút phục vụ; giám đốc có 60 phút. Những con số này giúp lý giải nơi có nhiều khối lượng công việc trong đợt, nhưng vẫn cần lịch đến và hàng đợi để tính kết quả thời gian.

### Đối chiếu Bài 3

Ở mức 12 phiếu đủ điều kiện/giờ với tỷ lệ 60%/40%:

- Trưởng bộ phận nhận 7,2/giờ, công suất 6/giờ: tải 120%.
- Hai người giám đốc nhận tổng 4,8/giờ, công suất tổng 8/giờ: tải 60%.

Trưởng bộ phận vẫn vượt công suất lý thuyết. Không chuyển phiếu thuộc trưởng bộ phận sang một người khác chỉ để cân tải nếu thẩm quyền chưa cho phép.

Tải 80% không xác định chờ cụ thể vì chưa có lịch đến, biến động thời gian, số lần quay lại và lịch khả dụng. Muốn mô phỏng thời lượng biến động, cần dữ liệu theo loại phiếu, phân bố hoặc các giá trị quan sát, ngoại lệ và cách lấy mẫu có căn cứ.

Trước S1, xác nhận thực sự có hai người độc lập đủ thẩm quyền và khả dụng. Trước S3, xác nhận khả năng giảm thời gian mà không bỏ kiểm soát hoặc làm tăng sai sót. Cả hai cần được đánh giá thêm khi khối lượng và cơ cấu thay đổi.

## 13. Mở rộng mô hình khi có dữ liệu thực tế

### 13.1. Thử độ nhạy

Có thể thay từng biến trong một phạm vi có căn cứ:

- Tổng số phiếu và mức đến dồn.
- Tỷ lệ phiếu thuộc từng cấp.
- Tỷ lệ thiếu chứng từ và số lần quay lại.
- Thời gian đáp ứng bổ sung.
- Thời gian phục vụ theo loại phiếu.
- Lịch khả dụng và công việc dùng chung nguồn lực.

Một phương án chỉ tốt ở đúng một bộ tham số có thể không phù hợp khi vận hành thay đổi. Nên ghi điều kiện mà kết quả thay đổi đáng kể, không chỉ chọn một con số trung bình thuận lợi.

Nếu dùng thời gian ngẫu nhiên, cần chọn mô hình dữ liệu phù hợp, ghi cách lấy mẫu và chạy nhiều lần độc lập để quan sát biến thiên. Không tự giả định một phân bố rồi coi kết quả nhiều chữ số thập phân là chính xác. Giữ tham số và thông tin tái hiện lần chạy khi công cụ hỗ trợ.

### 13.2. Kiểm tra mô hình cơ sở trước khi dùng dự báo

Mô hình cơ sở cần phản ánh được lịch và hành vi thực tế trong phạm vi đủ dùng: người làm việc, luồng quay lại, công suất và trạng thái tồn đọng. Đối chiếu với dữ liệu quan sát để biết chênh lệch nằm ở đâu.

Nếu mô hình bỏ lịch nghỉ, lỗi đầu vào hoặc thời gian chuyển việc đang có thật, kết quả có thể lạc quan. Nếu đã tính một khoảng trong thời gian phục vụ, không cộng lại như một khoảng chờ riêng.

Đừng biến khả năng mô phỏng thành khẳng định nhân quả. Mô hình cho biết kết quả khi các giả định đúng; thử nghiệm vận hành có theo dõi mới cung cấp bằng chứng về thay đổi thực tế.

## 14. Trình bày đề xuất cho bên ra quyết định

Một hồ sơ kịch bản nên nêu:

- Câu hỏi và phạm vi cần quyết định.
- Nguồn dữ liệu, quy tắc giữ nguyên và giả định chưa xác nhận.
- Mô hình cơ sở và các thay đổi theo từng kịch bản.
- Kết quả theo cùng chỉ số, cùng tập phiếu và mốc chốt.
- Khả năng thực hiện về nguồn lực và thẩm quyền.
- Dữ liệu chất lượng, sai cấp và tồn đọng cần theo dõi khi thử nghiệm.
- Giới hạn khiến kết quả chưa thể áp dụng trực tiếp.

Từ bộ thực hành, có thể ưu tiên khảo sát nhóm duyệt và khả năng rút ngắn công đoạn của nhóm đó hơn là chỉ tăng người tiếp nhận. Đây là hướng kiểm chứng từ mô hình, chưa phải quyết định bổ sung nhân sự hoặc thay đổi chính sách.

Khi thử thay đổi, đo lại thời gian chờ, lead time, tỷ lệ hoàn thành và sai cấp với cùng định nghĩa. Kết quả cải thiện phải đi cùng việc giữ đúng kiểm tra số tiền, bổ sung chứng từ trước chọn cấp và quyết định bởi vai trò phù hợp.
