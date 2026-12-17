# Chuyển mục tiêu thực tế thành đầu vào, đầu ra và quyết định cần hỗ trợ

Một dự án học máy hiếm khi bắt đầu bằng câu hỏi “nên dùng mô hình nào?”. Người đặt bài toán thường nói: “giảm số học viên ngừng học”, “xử lý yêu cầu hỗ trợ nhanh hơn”, hoặc “đặt hàng vừa đủ để tránh tồn kho”. Những phát biểu này mô tả **kết quả mong muốn trong thực tế**, nhưng chưa cho biết mô hình sẽ nhận dữ liệu gì, dự đoán điều gì và ai sử dụng dự đoán để hành động.

Trong quy trình **AI_MACHINE_LEARNING**, kỹ năng mô hình hóa bài toán là bước nối mục tiêu thực tế với công việc chuẩn bị dữ liệu, xây dựng đặc trưng, huấn luyện và so sánh mô hình học máy cổ điển. Mô hình có thể đạt điểm số rất cao trên tập kiểm tra nhưng vẫn vô ích nếu nó dự đoán sai đối tượng, dùng dữ liệu chưa có tại thời điểm ra quyết định hoặc không dẫn tới hành động khả thi.

Sau bài học, bạn có thể:

- Phân biệt **mục tiêu thực tế**, **bài toán dự đoán** và **quyết định cần hỗ trợ**.
- Xác định đối tượng dự đoán, thời điểm ra quyết định, đầu vào, đầu ra, nhãn và nguồn dữ liệu.
- Chọn cách phát biểu bài toán phù hợp: phân loại, hồi quy, xếp hạng hoặc một giải pháp không cần học máy.
- Gắn chất lượng dự đoán với chi phí sai sót, nguồn lực vận hành và chỉ số kết quả thực tế.
- Phát hiện các lỗi đặt bài toán phổ biến trước khi thu thập dữ liệu và huấn luyện.

## 1. Đi từ mục tiêu thực tế tới hành động có thể thay đổi

Xét tình huống giả định: một nền tảng học trực tuyến muốn **giảm tỷ lệ học viên ngừng học**. Câu này mới thể hiện mong muốn của tổ chức. Để có bài toán khả thi, cần xác định ai có quyền can thiệp, can thiệp bằng cách nào và tại thời điểm nào.

| Tầng câu hỏi | Câu hỏi cần trả lời | Ví dụ ở nền tảng học |
| --- | --- | --- |
| Mục tiêu thực tế | Tổ chức muốn kết quả nào thay đổi? | Giảm tỷ lệ học viên không học trong 30 ngày tiếp theo. |
| Quyết định vận hành | Người phụ trách có thể làm gì? | Chọn học viên để gửi nhắc học hoặc mời cố vấn hỗ trợ. |
| Thời điểm quyết định | Khi nào phải quyết định? | Đầu mỗi tuần, trước khi gửi thông báo. |
| Thông tin sẵn có | Lúc đó đã quan sát được gì? | Lịch sử học tập, mức độ hoàn thành, số ngày từ lần học gần nhất. |
| Đầu ra cần thiết | Hệ thống cần cung cấp thông tin nào? | Xác suất học viên không học trong 30 ngày tới. |
| Cách sử dụng đầu ra | Dự đoán biến thành hành động ra sao? | Chọn nhóm đủ điều kiện, có nguy cơ cao và phù hợp với khả năng hỗ trợ. |
| Kết quả phải đo | Làm sao biết giải pháp có ích? | Tỷ lệ tiếp tục học, chi phí hỗ trợ và mức cải thiện so với nhóm đối chứng. |

Ba khái niệm cần tách bạch:

1. **Mục tiêu thực tế (business objective)** là thay đổi cần đạt, chẳng hạn tăng tỷ lệ tiếp tục học. Đây không phải tên của một thuật toán.
2. **Bài toán dự đoán (prediction task)** xác định một đại lượng cần ước lượng từ dữ liệu hiện có, chẳng hạn xác suất ngừng học trong 30 ngày. Đây là thứ có thể huấn luyện và đánh giá bằng dữ liệu lịch sử.
3. **Quyết định (decision/action)** là việc thực sự được thực hiện dựa trên kết quả dự đoán, chẳng hạn liên hệ một học viên. Quyết định còn chịu tác động của ngân sách, quy định và nguồn lực.

Một điểm quan trọng: **dự báo chính xác ai có nguy cơ ngừng học không tự động chứng minh việc gửi thông báo sẽ khiến họ tiếp tục học**. Dự đoán rủi ro và đo lường hiệu quả can thiệp là hai câu hỏi khác nhau. Khi quyết định có thể thay đổi kết quả, cần đánh giá tác động thực tế bằng thí nghiệm hoặc một thiết kế nhân quả phù hợp.

## 2. Công thức mô tả một bài toán đủ rõ để triển khai

Có thể sử dụng mẫu phát biểu sau:

> Với **[đối tượng đủ điều kiện]**, tại **[thời điểm phải quyết định]**, sử dụng **[dữ liệu đã có trước thời điểm đó]** để ước lượng **[đầu ra và khoảng thời gian áp dụng]**, nhằm hỗ trợ **[hành động cụ thể]** trong **[giới hạn nguồn lực, chính sách]**, và đánh giá thành công bằng **[chỉ số kỹ thuật và chỉ số thực tế]**.

Áp dụng cho ví dụ:

> Vào 00:00 thứ Hai hằng tuần, với mỗi học viên có ít nhất một hoạt động học trong 30 ngày trước đó và đủ điều kiện nhận hỗ trợ, dùng dữ liệu đã ghi nhận trong 60 ngày trước thời điểm này để ước lượng xác suất **không có hoạt động học nào trong 30 ngày tiếp theo**. Bộ phận chăm sóc sử dụng kết quả để chọn tối đa 1.000 học viên mỗi tuần để tiếp cận; hiệu quả được xem xét bằng chất lượng dự báo, chi phí và sự thay đổi tỷ lệ tiếp tục học trong thử nghiệm đối chứng.

Phát biểu này ràng buộc được **ai, khi nào, dự đoán gì, dùng gì và làm gì**. Các con số 30 ngày, 60 ngày và 1.000 suất/tuần chỉ là giả định minh họa; dự án thật phải xác nhận chúng với người sở hữu quy trình.

### Sáu thành phần không được bỏ sót

| Thành phần | Định nghĩa | Cần kiểm tra |
| --- | --- | --- |
| **Đơn vị dự đoán** | Một hàng dữ liệu tương ứng với ai hoặc việc gì? | Một học viên tại một mốc thứ Hai; cùng học viên có thể có nhiều mốc khác nhau. |
| **Thời điểm chốt dữ liệu** | Mốc mà hệ thống phải đưa ra dự đoán, thường ký hiệu là `t0`. | Tất cả đặc trưng phải tồn tại và có thể truy cập trước `t0`. |
| **Đầu vào `X`** | Tập đặc trưng mô tả đơn vị tại `t0`. | Định nghĩa, kiểu dữ liệu, tính sẵn có và dữ liệu thiếu. |
| **Đầu ra/nhãn `Y`** | Đại lượng cần dự đoán; nhãn lịch sử dùng để huấn luyện. | Công thức tạo nhãn, thời gian quan sát và trường hợp không xác định. |
| **Quyết định `A`** | Hành động của con người hoặc hệ thống nhờ dự đoán. | Có thật sự hành động được không? Ai chịu trách nhiệm? |
| **Giới hạn và thước đo** | Chi phí, công suất, độ trễ, quyền riêng tư, tiêu chí đánh giá. | Dự đoán tốt hơn có tạo ra kết quả vận hành tốt hơn không? |

Một mô hình phân loại nhị phân có thể trả về điểm `p = P(Y = 1 | X)`. Điểm `p` là thông tin dự đoán; **không phải quyết định**. Cùng một dự đoán `p = 0,70`, tổ chức có thể chọn liên hệ ngay, chờ đến lượt, hoặc không liên hệ nếu học viên từ chối nhận thông báo. Do đó cần định nghĩa quy tắc quyết định riêng.

## 3. Thiết kế đầu vào: đúng đối tượng, đúng thời điểm

Đầu vào của mô hình không phải “mọi trường dữ liệu có trong hệ thống”. Mỗi đặc trưng phải có ý nghĩa đối với bài toán và phải dùng được tại thời điểm suy luận thực tế.

### 3.1. Dựng dòng thời gian trước khi chọn đặc trưng

Ví dụ chọn `t0 = 00:00` thứ Hai:

```text
  Lịch sử quan sát 60 ngày          Ngày chốt           Quan sát kết quả 30 ngày
  [ t0 - 60 ngày, t0 )                 t0               [ t0, t0 + 30 ngày )
  |------------------------------------|----------------------------------|
        Chỉ tạo đặc trưng ở đây          ↑          Chỉ tạo nhãn để huấn luyện
                                        Ra dự đoán
                                        và chọn hành động
```

Theo quy ước khoảng **đầu đóng, cuối mở** (`[a, b)`), sự kiện xảy ra đúng `t0` không nằm trong lịch sử đặc trưng và nằm trong thời gian theo dõi nhãn. Quy ước này giúp tránh đếm trùng và khiến truy vấn huấn luyện, suy luận nhất quán. Trong hệ thống thực, cần xác định múi giờ, thời gian sự kiện so với thời gian dữ liệu được ghi nhận, và xử lý những sự kiện đến muộn.

Các đặc trưng có thể thử:

| Đặc trưng | Cách tính trước `t0` | Lý do xem xét |
| --- | --- | --- |
| `sessions_7d` | Số phiên học trong 7 ngày gần nhất | Mức độ tham gia gần đây |
| `sessions_30d` | Số phiên học trong 30 ngày gần nhất | Nhịp độ học tập trung hạn |
| `days_since_last_session` | Số ngày từ phiên học cuối trước `t0` | Độ gián đoạn học tập |
| `completed_lessons_60d` | Số bài hoàn thành trong 60 ngày | Tiến độ gần đây |
| `account_age_days` | Số ngày kể từ khi đăng ký đến `t0` | Giai đoạn vòng đời học viên |
| `active_course_count` | Số khóa đang tham gia tại `t0` | Ngữ cảnh học tập |

Mỗi đặc trưng cần được kiểm tra tính sẵn có trong hệ thống chạy thật. Ví dụ, trường `completed_lessons_60d` không hợp lệ nếu nó được tạo từ một báo cáo tổng kết chỉ có vào cuối tháng mà hệ thống không thể truy xuất khi gửi dự đoán hằng tuần.

Mã định danh học viên có thể dùng để nối bảng và tránh trùng, nhưng không mặc nhiên phải đưa vào mô hình như đặc trưng. Chỉ thu thập thông tin cá nhân cần thiết, giới hạn quyền truy cập và tôn trọng lựa chọn nhận thông báo.

### 3.2. Không để tương lai lọt vào đầu vào

**Rò rỉ dữ liệu (data leakage)** xảy ra khi huấn luyện sử dụng thông tin không thực sự có tại thời điểm ra dự đoán. Ví dụ sai:

- Dùng tổng số bài học hoàn thành trong **30 ngày tiếp theo** làm đặc trưng dự đoán việc ngừng học trong chính 30 ngày đó.
- Dùng trạng thái “đã hủy gói” được cập nhật sau `t0` để dự đoán việc rời nền tảng tại `t0`.
- Chuẩn hóa hoặc chọn đặc trưng trên toàn bộ dữ liệu, kể cả tập kiểm tra, trước khi chia tập huấn luyện và kiểm tra.
- Trộn các bản ghi cùng học viên ở nhiều thời điểm mà không xem xét mục tiêu khái quát hóa và sự chồng lấp của các khoảng nhãn.

Khi nghi ngờ, hãy hỏi: **“Ngay tại `t0`, hệ thống đang chạy thật có biết giá trị này không?”** Nếu câu trả lời là không, đặc trưng đó không được dùng cho lần dự đoán này.

## 4. Thiết kế đầu ra: dự đoán điều gì và đo nhãn ra sao?

Một nhãn tốt phải có định nghĩa vận hành đủ rõ để hai người tạo nhãn độc lập cho ra kết quả giống nhau.

Trong ví dụ:

- Đối tượng được đưa vào bài toán: học viên có ít nhất một phiên học trong 30 ngày trước `t0`.
- `Y = 1` nếu học viên **không phát sinh phiên học hợp lệ nào** trong `[t0, t0 + 30 ngày)`.
- `Y = 0` nếu học viên phát sinh **ít nhất một phiên học hợp lệ** trong khoảng đó.
- “Phiên học hợp lệ” phải được đặc tả trước, ví dụ sự kiện mở bài học có thời lượng thực tế từ 1 phút và đã loại sự kiện bot/trùng.

Ví dụ về ba bản ghi **minh họa giả lập**:

| Học viên | Mốc `t0` | Phiên học 30 ngày trước | Số ngày từ lần học cuối | Có phiên học trong 30 ngày sau? | Nhãn `Y` |
| --- | --- | ---: | ---: | --- | ---: |
| H01 | 2026-01-05 00:00 | 12 | 2 | Có | 0 |
| H02 | 2026-01-05 00:00 | 2 | 20 | Không | 1 |
| H03 | 2026-01-05 00:00 | 5 | 8 | Có | 0 |

Đây là dữ liệu giả định phục vụ giải thích, không phải kết quả nghiên cứu hay tập dữ liệu thật.

**Chưa đủ 30 ngày quan sát không đồng nghĩa với nhãn 0.** Nếu dữ liệu mới dừng ở `t0 + 10 ngày`, kết quả 30 ngày chưa được xác định; cần chờ đủ cửa sổ nhãn hoặc dùng một thiết kế có xử lý kiểm duyệt thời gian. Cũng cần phân biệt học viên không học vì mất kết nối đo lường với học viên thực sự ngừng học.

### Đầu ra khác nhau dẫn đến bài toán khác nhau

| Mong muốn sử dụng | Phát biểu đầu ra | Bài toán thường gặp |
| --- | --- | --- |
| Xác định khả năng xảy ra một sự kiện | Xác suất trễ hạn / ngừng học | Phân loại nhị phân, ưu tiên dự báo xác suất có hiệu chỉnh |
| Dự báo một giá trị số | Số đơn hàng trong 7 ngày tới | Hồi quy |
| Chọn các mục tốt nhất trong nhiều ứng viên | Điểm phù hợp của từng khóa học đối với người học | Chấm điểm, xếp hạng |
| Tìm những trường hợp khác thường khi ít nhãn | Điểm bất thường của giao dịch | Phát hiện bất thường |
| Chọn hành động có tác động tốt nhất | Lợi ích tăng thêm dự kiến của từng cách hỗ trợ | Ước lượng tác động can thiệp / uplift, cần dữ liệu và giả định nhân quả |

Một bài toán thực tế đôi khi cần nhiều bước. Chẳng hạn, hệ thống gợi ý khóa học có thể trước tiên **tìm kiếm** ứng viên phù hợp điều kiện tiên quyết, sau đó dùng mô hình để **xếp hạng**; không cần biến toàn bộ quy trình thành một mô hình học máy duy nhất.

## 5. Biến dự đoán thành quyết định có ích

Giả sử mô hình dự đoán `p = 0,65` cho học viên H02. Con số này chỉ nói rằng theo mô hình và dữ liệu học được, H02 có nguy cơ không học trong 30 ngày tới tương đối cao. Nó **không** nói rằng liên hệ H02 chắc chắn có ích.

Trước khi xây dựng quy tắc liên hệ, xác định:

1. **Tập hành động:** không liên hệ, gửi nhắc nhẹ, hoặc chuyển tới cố vấn.
2. **Điều kiện hợp lệ:** chỉ liên hệ người cho phép nhận thông báo, không vượt tần suất cho phép.
3. **Nguồn lực:** số tin nhắn, số suất cố vấn, thời gian xử lý mỗi tuần.
4. **Giá trị và chi phí:** giá trị của một ca tránh ngừng học, chi phí tiếp cận và chi phí gây phiền hà.
5. **Sai sót chấp nhận được:** bỏ sót người thực sự cần hỗ trợ hay liên hệ người vốn vẫn sẽ học, tình huống nào đắt hơn?

### Ví dụ tính ngưỡng quyết định

Giả sử tổ chức đang **thử nghiệm** quy tắc gửi thông báo, với các tham số minh họa:

- Mỗi thông báo và quá trình xử lý tốn `20.000 VND`.
- Tránh được một trường hợp ngừng học mang lại giá trị `250.000 VND`.
- Trong số người sẽ ngừng học nếu không can thiệp, thông báo giúp ngăn điều đó với xác suất giả định `40%`.
- Tạm giả sử hiệu quả can thiệp và chi phí như nhau cho mọi học viên, không có tác dụng phụ nào khác.

Với xác suất ngừng học nếu không can thiệp là `p`, lợi ích ròng kỳ vọng theo các giả định này:

```text
Lợi ích ròng kỳ vọng = p × 0,40 × 250.000 - 20.000   (VND)

Liên hệ có lợi theo mô hình giả định khi:
p × 0,40 × 250.000 > 20.000
=> p > 0,20
```

Nếu chỉ đủ khả năng gửi 1.000 thông báo, có thể ưu tiên các học viên đủ điều kiện với lợi ích kỳ vọng dương cao nhất cho đến khi hết suất. **Ngưỡng 0,20 ở đây không phải ngưỡng mặc định cho mọi mô hình.** Nó phụ thuộc hoàn toàn vào những giả định về chi phí, giá trị và hiệu quả can thiệp.

Đặc biệt, giả định `40%` là **tác động của can thiệp**, không thể suy ra chỉ từ điểm dự báo nguy cơ. Cần đo bằng thử nghiệm ngẫu nhiên, hoặc phương pháp nhân quả thích hợp nếu không thể ngẫu nhiên. Nếu tác động khác nhau giữa các học viên, xếp hạng theo nguy cơ `p` có thể khác với xếp hạng theo **lợi ích tăng thêm**. Trong giai đoạn chưa có bằng chứng về tác động, hãy coi điểm dự báo là tín hiệu để thiết kế thử nghiệm, chưa phải bằng chứng đạt mục tiêu kinh doanh.

## 6. Chọn thước đo trước khi chọn thuật toán

Đặt bài toán đúng đòi hỏi đo được cả **chất lượng dự đoán** lẫn **giá trị của quyết định**.

### 6.1. Thước đo mô hình

Với dự báo ngừng học nhị phân:

- **Precision:** trong số người được dự báo có nguy cơ, bao nhiêu người thực sự ngừng học? Giúp nhận diện chi phí liên hệ sai đối tượng.
- **Recall:** trong số người thực sự ngừng học, mô hình phát hiện được bao nhiêu? Giúp nhận diện trường hợp bị bỏ sót.
- **Precision@K / Recall@K:** đánh giá nhóm K người được ưu tiên khi nguồn lực can thiệp có hạn, ví dụ K = 1.000/tuần.
- **PR-AUC:** hữu ích khi tỷ lệ ngừng học thấp và lớp dương hiếm; cần so với tỷ lệ lớp dương và baseline.
- **Calibration / Brier score:** đánh giá xác suất dự đoán có tương xứng tần suất xảy ra thực tế không. Đặc biệt cần thiết nếu dùng xác suất để tính lợi ích kỳ vọng.

Accuracy đơn lẻ có thể gây hiểu nhầm. Ví dụ nếu chỉ 5% học viên ngừng học, mô hình luôn dự đoán “không ngừng học” vẫn đạt accuracy 95% nhưng không nhận diện được ai để hỗ trợ.

### 6.2. Thước đo vận hành và mục tiêu thực tế

| Cấp đánh giá | Ví dụ chỉ số | Câu hỏi |
| --- | --- | --- |
| Dự đoán ngoại tuyến | PR-AUC, Precision@1.000, Brier score | Có chọn và ước lượng rủi ro đúng không? |
| Vận hành | Thời gian tạo danh sách, số học viên tiếp cận hợp lệ, chi phí trên mỗi ca | Quy trình có chạy được không? |
| Tác động thực tế | Mức tăng tỷ lệ tiếp tục học so với nhóm đối chứng, giá trị tăng thêm ròng | Hành động có thực sự cải thiện mục tiêu không? |
| An toàn và trải nghiệm | Tỷ lệ từ chối nhận thông báo, khiếu nại, chênh lệch hiệu quả giữa nhóm người học | Cái giá phụ và phân bổ lợi ích có chấp nhận được không? |

**Chỉ số thành công phải có mốc so sánh và khoảng thời gian đo.** Nên bắt đầu bằng baseline đơn giản: liên hệ ngẫu nhiên trong nhóm đủ điều kiện, hoặc ưu tiên người có số ngày không học gần đây cao nhất. Một mô hình phức tạp chỉ đáng triển khai nếu tạo thêm giá trị so với quy tắc hiện hành.

## 7. Từ phát biểu bài toán tới tập dữ liệu huấn luyện và đánh giá

Một tập dữ liệu chỉ có ý nghĩa khi từng hàng tuân theo cùng một định nghĩa.

**Bước 1 — Chọn đơn vị và tập đủ điều kiện.** Ví dụ, mỗi hàng là cặp `(learner_id, t0)` của học viên có ít nhất một phiên học trong 30 ngày trước `t0`. Nếu học viên đã rời hệ thống từ lâu hoặc không được phép liên hệ, phải xác định rõ liệu có loại khỏi tập dự đoán hay chỉ loại khỏi danh sách hành động.

**Bước 2 — Tạo ảnh chụp đặc trưng tại `t0`.** Tính các biến từ lịch sử có sẵn trước mốc. Quy định rõ cách xử lý phiên học trùng lặp, dữ liệu thiếu và sự kiện ghi nhận muộn. Dùng cùng logic tính đặc trưng trong huấn luyện và khi vận hành.

**Bước 3 — Tạo nhãn từ tương lai.** Chỉ tạo nhãn khi đã có đủ thời gian theo dõi 30 ngày. Lưu quy tắc tạo nhãn để tái lập; kiểm tra những trường hợp chưa có đủ quan sát.

**Bước 4 — Chia dữ liệu phù hợp cách triển khai.** Vì mô hình sẽ dự đoán các tuần tương lai, nên đánh giá trên những mốc `t0` **sau** giai đoạn huấn luyện. Khi các cửa sổ nhãn giữa hai tập chồng lấp, cần bố trí khoảng cách thời gian hoặc thiết kế chia tập phù hợp để tránh rò rỉ. Kiểm tra thêm sự lặp học viên giữa các mốc, đặc biệt nếu mục tiêu là dự báo cho học viên mới chưa từng thấy.

**Bước 5 — Huấn luyện baseline và mô hình.** Có thể thử hồi quy logistic trước vì dễ giải thích, rồi so sánh với cây quyết định, random forest hoặc gradient boosting. Mọi bước điền giá trị thiếu, chuẩn hóa, mã hóa và chọn đặc trưng phải được **fit trên tập huấn luyện** rồi áp dụng nhất quán cho tập đánh giá.

**Bước 6 — Phân tích sai số và điều kiện sử dụng.** Xem xét false positive, false negative, chất lượng xác suất theo từng khoảng, nhóm học viên và theo thời gian. Kiểm tra xem mô hình dựa vào tín hiệu bền vững hay những đặc trưng chỉ vô tình tương quan trong dữ liệu cũ.

**Bước 7 — Kiểm nghiệm quyết định và theo dõi sau triển khai.** Thử nghiệm can thiệp có nhóm đối chứng khi thích hợp; theo dõi tỷ lệ ngừng học, chi phí, sai lệch phân phối dữ liệu, độ trễ dự đoán và chất lượng nhãn. Đặt tiêu chí điều chỉnh hoặc tạm ngưng quy trình nếu hiệu quả suy giảm.

Không phải bài toán nào cũng cần học máy: nếu chỉ cần tìm học viên chưa học trong 14 ngày để gửi nhắc theo một quy tắc đã được thống nhất, truy vấn dữ liệu và điều kiện `days_since_last_session >= 14` có thể đủ. Dùng học máy khi cần dự đoán một biến chưa biết, có dữ liệu phù hợp và kỳ vọng lợi ích tăng thêm so với quy tắc đơn giản.

## 8. Các lỗi mô hình hóa thường gặp

| Cách đặt bài toán có vấn đề | Vì sao thất bại | Cách chỉnh |
| --- | --- | --- |
| “Ứng dụng AI để tăng doanh thu.” | Không có đơn vị, đầu ra hoặc hành động rõ ràng. | Xác định một quyết định cụ thể, ví dụ chọn sản phẩm để gợi ý cho từng phiên truy cập. |
| “Dự đoán học viên sẽ rời đi” nhưng không định nghĩa “rời đi”. | Không thể tạo nhãn nhất quán. | Nêu rõ sự kiện, ngưỡng và cửa sổ theo dõi. |
| Dùng dữ liệu phát sinh sau thời điểm quyết định. | Đánh giá ngoại tuyến lạc quan giả tạo. | Chốt `t0`, xây dựng đặc trưng bằng dữ liệu tồn tại trước mốc. |
| Tối ưu accuracy trong khi chỉ có 1.000 suất hỗ trợ. | Thước đo không phản ánh khả năng hành động. | Theo dõi Precision@1.000, calibration và giá trị kỳ vọng. |
| Coi học viên nguy cơ cao là người chắc chắn hưởng lợi từ can thiệp. | Nhầm dự báo rủi ro với tác động nhân quả. | Đo hiệu quả can thiệp bằng nhóm đối chứng; cân nhắc uplift khi có dữ liệu phù hợp. |
| Chỉ đặt mục tiêu mô hình “chính xác 90%”. | Không rõ baseline, ngưỡng và chi phí lỗi. | Xác lập baseline, thước đo phù hợp và điều kiện chấp nhận của người dùng. |
| Huấn luyện trên dữ liệu đã đủ tương lai nhưng dự đoán cho tuần chưa khép cửa sổ nhãn. | Đầu vào và nhãn không nhất quán theo thời gian. | Phân biệt rõ lúc dự đoán với lúc nhãn được xác nhận. |
| Không xác định quyền truy cập, giới hạn tiếp cận hoặc trách nhiệm giải trình. | Quyết định có thể không được phép hoặc thiếu an toàn. | Xây quy tắc đủ điều kiện, kiểm soát quyền riêng tư và cơ chế rà soát. |

## 9. Mẫu đặc tả bài toán dùng trong dự án

Trước khi viết pipeline huấn luyện, nhóm dự án nên thống nhất một bản đặc tả ngắn:

```text
Tên bài toán:
Mục tiêu thực tế và chỉ số kinh doanh:
Người sử dụng dự đoán / người ra quyết định:
Hành động có thể thực hiện và giới hạn nguồn lực:
Đơn vị dự đoán / tiêu chí đủ điều kiện:
Thời điểm dự đoán t0 / tần suất suy luận:
Dữ liệu được phép dùng trước t0 / nguồn và độ trễ:
Đầu ra cần dự đoán (kiểu, ý nghĩa, đơn vị):
Định nghĩa nhãn / cửa sổ quan sát / trường hợp chưa xác định:
Baseline không dùng ML:
Chi phí sai sót / cách chọn ngưỡng hoặc xếp hạng:
Metric dự đoán / metric vận hành / metric tác động thực tế:
Cách chia tập theo thời gian và phòng tránh leakage:
Ràng buộc quyền riêng tư, tính công bằng, giám sát và rollback:
Giả định còn thiếu / cách kiểm chứng:
```

Một đặc tả chưa sẵn sàng khi người khác không thể dựa vào đó để tạo **cùng một tập hàng dữ liệu, cùng một cột nhãn và cùng một danh sách hành động**. Nếu thiếu định nghĩa then chốt, ưu tiên làm rõ với người hiểu nghiệp vụ trước khi chọn mô hình.

## 10. Bài tập tự thực hành

**Tình huống:** Một đội hỗ trợ muốn giảm số yêu cầu bị xử lý trễ hạn. Mỗi yêu cầu có thời điểm được tạo, loại vấn đề, nội dung mô tả, kênh tiếp nhận và mức cam kết xử lý (SLA). Đội chỉ có thể ưu tiên thủ công 50 yêu cầu mỗi giờ.

**Yêu cầu:** Hãy viết 5–8 câu để chỉ ra:

1. Đơn vị dự đoán và thời điểm đưa ra quyết định.
2. Ít nhất ba đặc trưng hợp lệ tại thời điểm đó.
3. Một nhãn nhị phân đủ chính xác để tạo từ dữ liệu lịch sử.
4. Đầu ra mô hình và cách biến đầu ra thành danh sách 50 yêu cầu ưu tiên.
5. Một lỗi rò rỉ dữ liệu cần tránh, một baseline và một chỉ số kết quả thực tế.

<details>
<summary>Gợi ý tự đối chiếu</summary>

Một phương án hợp lệ là: mỗi hàng tương ứng một yêu cầu vừa được tiếp nhận tại thời điểm `t0`. Đầu vào gồm loại vấn đề, kênh tiếp nhận, nội dung mô tả, SLA được cam kết và các thuộc tính đã biết ngay khi tạo yêu cầu. Đặt `Y = 1` nếu thời gian hoàn tất thực tế vượt hạn SLA được xác định tại `t0`; `Y = 0` nếu hoàn tất đúng hạn. Không gán nhãn cho yêu cầu chưa kết thúc khi chưa thể xác định trễ hạn theo cách đo đã thống nhất. Mô hình trả về xác suất trễ SLA; đội ưu tiên tối đa 50 yêu cầu hợp lệ có rủi ro cao nhất mỗi giờ, có thể kết hợp mức thiệt hại hoặc độ khẩn cấp nếu các yếu tố đó được định nghĩa rõ. Không dùng thời gian hoàn tất hay ghi chú của nhân viên sau khi xử lý làm đặc trưng tại `t0`. Baseline có thể là ưu tiên các yêu cầu có SLA ngắn nhất. Ngoài Precision@50 và calibration, cần đo tỷ lệ trễ hạn và chi phí xử lý thực tế so với quy trình cũ.

Lưu ý: nếu quyết định chỉ được thực hiện theo giờ sau khi yêu cầu đã được tiếp nhận, phải định nghĩa lại `t0` là **thời điểm xếp hàng mỗi giờ** và chỉ dùng trạng thái đã biết khi đó; không thể đồng thời giữ `t0` là lúc tạo yêu cầu mà sử dụng cập nhật sau lúc tạo.

</details>

## 11. Tự kiểm tra trước khi bắt đầu huấn luyện

- [ ] Mục tiêu thực tế có chỉ số, mốc so sánh và người chịu trách nhiệm.
- [ ] Có hành động khả thi sử dụng trực tiếp kết quả dự đoán.
- [ ] Đơn vị dự đoán, thời điểm `t0`, tập đủ điều kiện được định nghĩa rõ.
- [ ] Đầu vào chỉ sử dụng dữ liệu có thể truy cập tại `t0`.
- [ ] Nhãn có quy tắc xác định, thời hạn quan sát và xử lý trường hợp chưa đủ dữ liệu.
- [ ] Đã chọn baseline, metric dự đoán và cách kiểm tra tác động thực tế.
- [ ] Đã xem xét chi phí sai sót, nguồn lực, quyền riêng tư và nguy cơ rò rỉ dữ liệu.
- [ ] Có thiết kế kiểm tra trên dữ liệu tương lai và kế hoạch theo dõi sau triển khai.

Khi hoàn thành các mục này, bài toán thực tế đã được chuyển thành một hợp đồng đủ cụ thể giữa người phụ trách nghiệp vụ, người làm dữ liệu và người vận hành. Lúc đó việc xây dựng đặc trưng, so sánh mô hình học máy cổ điển và phân tích khả năng khái quát hóa mới có tiêu chuẩn rõ ràng để đánh giá.
