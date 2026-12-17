# Dùng trung bình khi phân phối lệch hoặc có nhóm khác biệt

> **Chương:** Sai lầm thường gặp  
> **Dịch vụ:** DATA_ANALYTICS — chuyển câu hỏi kinh doanh thành kế hoạch phân tích dữ liệu. Dùng Python hoặc R để khám phá dữ liệu, kiểm định giả thuyết, phân tích thử nghiệm, phân khúc và dự báo, từ đó đưa ra khuyến nghị có căn cứ.

## 1. Vì sao một con số trung bình có thể dẫn đến kết luận sai?

Một báo cáo vận hành cho biết thời gian xử lý ticket trung bình là 4 giờ. Con số này có thể hữu ích, nhưng nó không cho biết phần lớn ticket mất bao lâu, có một số ticket rất lâu hay các nhóm ticket có đặc điểm khác nhau.

Tương tự, tỷ lệ chuyển đổi chung có thể tăng dù tỷ lệ chuyển đổi giảm ở từng kênh; doanh thu trung bình mỗi booking có thể tăng chỉ vì tỷ trọng booking dài ngày tăng; thời gian thuê trung bình có thể bị kéo lên bởi một số giao dịch rất dài.

Sai lầm thường gặp là nhìn một số trung bình như thể nó mô tả mọi quan sát hoặc mọi nhóm. Thực tế, số trung bình phụ thuộc vào:

- **Hình dạng phân phối:** đối xứng, lệch phải, lệch trái, nhiều đỉnh hay có đuôi dài.
- **Giá trị cực đoan:** một số ít quan sát rất lớn hoặc rất nhỏ.
- **Cơ cấu nhóm:** tỷ trọng khách mới/cũ, khu vực, kênh, loại tài sản hoặc thời kỳ.
- **Trọng số:** mỗi nhóm có số quan sát khác nhau.
- **Grain và denominator:** đang tính trung bình trên booking, khách hàng, ngày hay đối tác?
- **Mục tiêu kinh doanh:** cần mô tả người điển hình, tổng nguồn lực hay xác suất vượt ngưỡng?

Một phép tính có thể hoàn toàn đúng về số học nhưng vẫn trả lời sai câu hỏi. Bài học này giúp chọn thống kê tóm tắt phù hợp, đọc phân phối và tách ảnh hưởng của cơ cấu nhóm trước khi đưa ra khuyến nghị.

## 2. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao mean nhạy với phân phối lệch và outlier.
2. Phân biệt mean, median, mode, percentile và trimmed mean.
3. Chọn thống kê mô tả theo estimand và quyết định cần hỗ trợ.
4. Tính weighted mean đúng theo số quan sát hoặc trọng số phù hợp.
5. Nhận diện sai lầm khi lấy trung bình các trung bình nhóm.
6. Giải thích nghịch lý Simpson khi tỷ trọng nhóm khác nhau.
7. Chuẩn hóa kết quả nhóm bằng một cơ cấu trọng số chung.
8. Phân biệt outlier hợp lệ với lỗi dữ liệu.
9. Dùng IQR, MAD, standard deviation và percentile để mô tả độ phân tán.
10. Đọc histogram, box plot, ECDF và biểu đồ theo nhóm.
11. Kiểm tra grain, denominator, missingness và cohort maturity.
12. Tránh diễn giải thay đổi tổng thể như thay đổi trong từng nhóm.
13. Dùng Python/pandas, R và SQL để phân tích phân phối và nhóm.
14. Trình bày trung bình cùng median, quantile, sample size và giới hạn.
15. Tự giải bài tập và đối chiếu kết quả.

## 3. Mean đang trả lời câu hỏi nào?

Arithmetic mean (trung bình cộng) được tính bằng tổng các giá trị chia cho số quan sát:

\[
\bar{x}=\frac{1}{n}\sum_{i=1}^{n}x_i.
\]

Mean trả lời câu hỏi: **nếu tổng giá trị được chia đều cho n đơn vị, mỗi đơn vị tương ứng bao nhiêu?**

Ví dụ, tổng số giờ hỗ trợ của 10 ticket là 40 giờ, mean là 4 giờ/ticket. Đây là một mô tả hợp lệ về tổng khối lượng trên mỗi ticket trong tập đó.

Nhưng mean không nhất thiết là:
- Giá trị mà một ticket điển hình có.
- Giá trị mà khách hàng thường trải nghiệm.
- Median của phân phối.
- Giá trị của một nhóm cụ thể.
- Dự báo chính xác cho ticket tiếp theo.
- Bằng chứng rằng mọi nhóm đều có cùng hiệu suất.

Trước khi tính mean, hãy nói rõ đơn vị quan sát, tập quan sát và ý nghĩa của tổng. Nếu mỗi customer có số booking khác nhau, mean trên booking trả lời câu hỏi khác mean trên customer.

## 4. Phân phối quyết định cách đọc trung bình

Một phân phối có thể có các hình dạng khác nhau:

- **Đối xứng:** hai phía quanh trung tâm tương đối cân bằng; mean và median thường gần nhau.
- **Lệch phải:** nhiều giá trị nhỏ, một số giá trị rất lớn; mean thường lớn hơn median.
- **Lệch trái:** nhiều giá trị lớn, một số giá trị rất nhỏ; mean thường nhỏ hơn median.
- **Nhiều đỉnh:** có thể là hỗn hợp các nhóm khác nhau, chẳng hạn booking ngắn và dài ngày.
- **Đuôi dày:** giá trị cực đoan xuất hiện thường xuyên hơn so với phân phối đuôi mỏng.

~~~mermaid
flowchart LR
    A[Phân phối đối xứng] --> B[Mean gần Median]
    C[Lệch phải] --> D[Mean thường lớn hơn Median]
    E[Lệch trái] --> F[Mean thường nhỏ hơn Median]
    G[Nhiều đỉnh] --> H[Tách nhóm và kiểm tra cơ cấu]
~~~

Mean là một điểm cân bằng có tính toán học. Nó có thể nằm ở vùng ít quan sát khi phân phối có nhiều đỉnh hoặc lệch mạnh. Vì vậy, hãy xem biểu đồ phân phối trước khi dùng mean để mô tả “điển hình”.

## 5. Mean, median, mode và percentile khác nhau thế nào?

| Thống kê | Cách hiểu | Nhạy với outlier? | Câu hỏi phù hợp |
| --- | --- | --- | --- |
| Mean | Tổng chia số quan sát | Cao | Tổng nguồn lực bình quân trên mỗi đơn vị |
| Median (P50) | 50% quan sát không vượt quá giá trị này | Thấp hơn mean | Quan sát ở giữa phân phối |
| Mode | Giá trị hoặc nhóm xuất hiện thường xuyên nhất | Không theo cách của mean | Giá trị phổ biến nhất, nhất là dữ liệu rời rạc |
| P75/P90/P95 | Ngưỡng mà một tỷ lệ quan sát không vượt quá | Có thể nhạy ở đuôi và phụ thuộc mẫu | Trải nghiệm ở phần đuôi phân phối |
| Trimmed mean | Mean sau khi bỏ tỷ lệ quan sát ở hai đuôi theo quy tắc | Thấp hơn mean thường | Trung tâm ít bị cực đoan chi phối |
| Winsorized mean | Thay giá trị đuôi bằng ngưỡng đã chọn rồi tính mean | Thấp hơn mean thường | Tóm tắt có giới hạn ảnh hưởng đuôi |

Median không “tốt hơn” mean trong mọi trường hợp. Nếu mục tiêu là dự báo tổng số giờ cần bố trí, mean có thể quan trọng. Nếu mục tiêu là mô tả thời gian của ticket điển hình, median và percentile thường dễ diễn giải hơn.

Percentile cần đi kèm định nghĩa cách tính, đặc biệt với mẫu nhỏ hoặc khi so sánh giữa công cụ. Một số thư viện dùng quy tắc nội suy khác nhau.

## 6. Ca thực hành: thời gian xử lý ticket bị lệch phải

Một nhóm hỗ trợ muốn đánh giá thời gian từ lúc ticket được mở đến khi được giải quyết. Dữ liệu giả định của 10 ticket (giờ) như sau:

| Ticket | Thời gian (giờ) |
| --- | ---: |
| T01 | 1 |
| T02 | 1 |
| T03 | 1 |
| T04 | 2 |
| T05 | 2 |
| T06 | 2 |
| T07 | 3 |
| T08 | 3 |
| T09 | 4 |
| T10 | 21 |

Tổng thời gian là 40 giờ, số ticket là 10, nên:

\[
\bar{x}=\frac{40}{10}=4\text{ giờ}.
\]

Median là trung bình của giá trị thứ 5 và thứ 6 sau khi sắp xếp; cả hai đều bằng 2, nên median bằng 2 giờ.

Một ticket mất 21 giờ kéo mean từ mức gần trung tâm lên 4 giờ. Mean vẫn phản ánh đúng tổng thời gian chia cho 10 ticket, nhưng không mô tả tốt trải nghiệm của ticket ở giữa phân phối.

Không được tự động xóa ticket 21 giờ. Đó có thể là một sự cố thật cần được điều tra, là loại ticket đặc biệt hoặc là lỗi timestamp. Cần kiểm tra nguồn gốc trước khi quyết định cách xử lý.

## 7. Diễn giải mean và median cùng nhau

Với bộ dữ liệu ở mục 6:

- Mean: 4 giờ.
- Median: 2 giờ.
- Mean lớn gấp đôi median.
- Phân phối có đuôi phải do ticket 21 giờ.

Một câu báo cáo tốt:

> Trong 10 ticket giả định, thời gian xử lý trung bình là 4 giờ và median là 2 giờ. Chênh lệch cho thấy một số ticket có thời gian dài kéo mean lên. Cần xem thêm P90, loại ticket và nguyên nhân của trường hợp 21 giờ trước khi kết luận về trải nghiệm điển hình hoặc năng lực vận hành.

Cách viết này giữ lại cả hai ý nghĩa:
- Mean phản ánh tổng khối lượng chia trên mỗi ticket.
- Median mô tả vị trí giữa của phân phối.

Không nên chỉ viết “thời gian xử lý là 4 giờ” vì người đọc có thể hiểu đó là thời gian phổ biến hoặc SLA.

## 8. Khi mean là thống kê phù hợp

Mean có ý nghĩa khi câu hỏi liên quan đến tổng chia cho số đơn vị hoặc kỳ vọng trên một đơn vị:

- Tổng giờ hỗ trợ / số ticket, nếu mỗi ticket là đơn vị cần tính.
- Tổng doanh thu / số booking, nếu muốn doanh thu trung bình trên booking.
- Tổng chi phí / số chuyến, nếu mỗi chuyến có trọng số như nhau.
- Expected value trong mô hình dự báo hoặc mô phỏng.
- Ước lượng trung bình population khi thiết kế mẫu và giả định phù hợp.

Ngay cả khi phân phối lệch, mean vẫn có thể là estimand đúng. Ví dụ, để lập ngân sách tổng kỳ vọng, việc các giao dịch lớn kéo mean lên có thể chính là điều cần quan tâm.

Điều quan trọng là nói rõ:
- Mean của biến nào?
- Trên đơn vị nào?
- Trong population và khoảng thời gian nào?
- Mỗi đơn vị có trọng số như nhau hay không?
- Có cần thêm median/percentile để mô tả trải nghiệm không?

## 9. Khi median hoặc percentile hữu ích hơn

Median phù hợp khi muốn mô tả điểm giữa và giảm ảnh hưởng của đuôi dài. Percentile hữu ích khi quan tâm phần đuôi:

- P50: mức giữa phân phối.
- P75: 75% quan sát không vượt quá mức này.
- P90: 90% quan sát không vượt quá mức này.
- P95: 95% quan sát không vượt quá mức này.

Với thời gian xử lý ticket, P90 có thể giúp theo dõi nhóm ticket chậm. Với thời gian chờ, P95 có thể liên quan trực tiếp đến trải nghiệm tệ ở đuôi.

Không nên gọi P90 là “thời gian tối đa”. Vẫn có 10% quan sát vượt P90. Nếu SLA yêu cầu 90% ticket hoàn tất trong 8 giờ, hãy đo trực tiếp tỷ lệ ticket không vượt 8 giờ và ghi rõ denominator.

## 10. Weighted mean: khi mỗi nhóm có quy mô khác nhau

Giả sử hai khu vực có mean thời gian xử lý khác nhau:

| Khu vực | Số ticket | Mean (giờ) |
| --- | ---: | ---: |
| A | 90 | 2 |
| B | 10 | 10 |

Mean tổng thể không phải trung bình đơn giản của 2 và 10. Phải tính theo số ticket:

\[
\bar{x}_{weighted}
=\frac{90\times2+10\times10}{90+10}
=\frac{280}{100}=2.8\text{ giờ}.
\]

Nếu lấy trung bình hai mean nhóm, kết quả là 6 giờ; con số đó gán trọng số 50% cho mỗi khu vực dù khu vực A có 90% ticket.

Với nhóm rời nhau, cùng một biến và cùng cách xử lý missingness:

\[
\bar{x}_{overall}
=\frac{\sum_g n_g\bar{x}_g}{\sum_g n_g}.
\]

Nếu mỗi quan sát có trọng số survey, xác suất chọn hoặc trọng số kinh tế riêng, công thức phải dùng đúng trọng số của estimand. Không mặc định mọi trọng số đều là số dòng.

## 11. Vì sao trung bình các trung bình nhóm thường sai?

Mean nhóm có mẫu số riêng. Khi lấy trung bình không trọng số, bạn đang trả lời câu hỏi khác: “mean của các mean nhóm là bao nhiêu nếu mỗi nhóm được coi ngang nhau?”

Điều đó chỉ phù hợp khi:
- Mục tiêu thật sự là trung bình trên các nhóm với trọng số bằng nhau; hoặc
- Các nhóm có cùng sample size và cùng định nghĩa quan sát, nên hai cách tình cờ trùng nhau.

Ví dụ ở mục 10:
- Mean theo ticket: 2,8 giờ.
- Mean không trọng số của hai mean khu vực: 6 giờ.

Hai con số đều tính được, nhưng chúng không phải cùng estimand. Ghi rõ trọng số và đơn vị trước khi tổng hợp.


## 12. Nghịch lý Simpson: xu hướng trong nhóm có thể đảo chiều ở tổng thể

Nghịch lý Simpson xảy ra khi một xu hướng xuất hiện trong từng nhóm riêng nhưng biến mất hoặc đảo chiều sau khi gộp nhóm. Nguyên nhân thường là các nhóm có tỷ trọng khác nhau và bản thân nhóm liên quan đến outcome.

Ví dụ giả định về tỷ lệ hoàn tất booking theo độ dài hành trình:

| Nhóm hành trình | Kênh A: hoàn tất / đủ điều kiện | Tỷ lệ A | Kênh B: hoàn tất / đủ điều kiện | Tỷ lệ B |
| --- | ---: | ---: | ---: | ---: |
| Ngắn | 18 / 90 | 20% | 1 / 10 | 10% |
| Dài | 8 / 10 | 80% | 63 / 90 | 70% |
| **Tổng** | **26 / 100** | **26%** | **64 / 100** | **64%** |

Trong từng nhóm:
- Nhóm hành trình ngắn: A cao hơn B 10 điểm phần trăm.
- Nhóm hành trình dài: A cao hơn B 10 điểm phần trăm.

Nhưng khi gộp:
- A có 26% hoàn tất.
- B có 64% hoàn tất.

Kết quả tổng thể cho thấy B cao hơn rất nhiều. Lý do là A có phần lớn booking thuộc nhóm hành trình ngắn (90%), trong khi B có phần lớn booking thuộc nhóm hành trình dài (90%). Nhóm hành trình dài có tỷ lệ hoàn tất cao ở cả hai kênh.

Không thể từ bảng này kết luận kênh A tốt hơn trong mọi bối cảnh hoặc kênh B gây ra tỷ lệ cao hơn. Bảng chỉ cho thấy cơ cấu nhóm khác nhau có thể đảo chiều so sánh. Cần xem mục tiêu so sánh, phân bổ traffic, eligibility và các yếu tố gây khác biệt trước khi đưa ra kết luận.

## 13. Chuẩn hóa theo một cơ cấu nhóm chung

Nếu muốn so sánh hai kênh trên cùng một cơ cấu hành trình, có thể áp dụng trọng số chuẩn hóa 50% ngắn và 50% dài cho cả hai:

\[
p_A^{std}=0.5(20\%)+0.5(80\%)=50\%.
\]

\[
p_B^{std}=0.5(10\%)+0.5(70\%)=40\%.
\]

Theo cơ cấu chuẩn hóa này, A cao hơn B 10 điểm phần trăm. Con số này khác tỷ lệ quan sát tổng thể vì nó trả lời một câu hỏi khác: tỷ lệ dự kiến nếu hai kênh có cùng phân bổ nhóm ngắn/dài.

Cần ghi rõ:
- Cơ cấu chuẩn hóa được chọn từ đâu.
- Vì sao trọng số đó phù hợp với mục tiêu.
- Các nhóm có được định nghĩa giống nhau không.
- Có đủ dữ liệu trong từng nhóm không.
- Có nhóm nào không có quan sát (positivity/overlap problem) không.

Chuẩn hóa không tự tạo ra hiệu ứng nhân quả. Nếu khách tự chọn kênh, nhóm hành trình còn liên quan với nhiều yếu tố khác, so sánh chuẩn hóa vẫn có thể bị confounding.

## 14. Phân biệt weighted mean theo quan sát và standardized mean

Hai phép tính thường bị nhầm:

1. **Weighted mean quan sát:** tổng hợp các nhóm theo đúng số quan sát hoặc trọng số thực tế trong population.
2. **Standardized mean/rate:** tính kết quả giả định trên một cơ cấu nhóm chung được chọn trước.

Weighted mean quan sát mô tả dữ liệu đang có. Standardized estimate giúp so sánh trên cùng cơ cấu đã chọn. Cả hai có thể đúng nhưng phục vụ câu hỏi khác nhau.

Ví dụ mean thời gian xử lý ticket:
- Muốn biết tổng giờ xử lý chia cho tổng ticket thực tế: dùng trọng số số ticket.
- Muốn so sánh hai trung tâm hỗ trợ trên cùng tỷ trọng loại ticket: chuẩn hóa theo một mix chung.
- Muốn lập lịch cho tuần tới: cần dự báo mix ticket tương lai, không nhất thiết dùng mix lịch sử.

Không gọi standardized rate là “tỷ lệ thực tế”. Hãy ghi rõ đó là kết quả đã chuẩn hóa và nêu trọng số.

## 15. Vì sao cơ cấu nhóm thay đổi theo thời gian có thể làm dashboard gây hiểu nhầm?

Một metric tổng thể có thể tăng hoặc giảm chỉ vì tỷ trọng nhóm thay đổi, ngay cả khi kết quả trong từng nhóm gần như không đổi.

Ví dụ:
- Tuần này có nhiều booking ngắn ngày hơn.
- Kênh marketing mới thu hút nhiều khách mới.
- Một khu vực lớn mở rộng hoạt động.
- Ticket đơn giản được tự phục vụ nên ticket khó chiếm tỷ trọng lớn hơn.
- Đối tác mới có loại tài sản khác với đối tác hiện tại.

Khi so sánh theo thời gian, hãy trình bày đồng thời:
- Metric tổng thể.
- Metric trong các nhóm chính.
- Tỷ trọng hoặc số lượng của từng nhóm.
- Định nghĩa denominator và eligibility.
- Thay đổi nguồn, policy hoặc quy trình.

Nếu cần đánh giá thay đổi hiệu suất, có thể chuẩn hóa theo mix cố định hoặc dùng mô hình điều chỉnh. Nhưng phải nói rõ cơ cấu tham chiếu và giả định.

## 16. Outlier: giá trị cực đoan không tự động là lỗi

Outlier là quan sát khác xa phần lớn dữ liệu. Một giá trị cực đoan có thể do:
- Lỗi nhập liệu, sai đơn vị hoặc sai timestamp.
- Lỗi join khiến một giao dịch bị nhân nhiều lần.
- Một sự kiện hiếm nhưng có thật.
- Nhóm khách hoặc loại giao dịch khác biệt.
- Hành vi phân phối đuôi dài vốn có.

Không xóa outlier chỉ vì nó làm mean “xấu”. Trước khi xử lý, kiểm tra:
1. Giá trị có nằm trong miền hợp lệ không?
2. Đơn vị có nhất quán không?
3. Có đối chiếu được với nguồn gốc không?
4. Có phải duplicate hoặc lỗi pipeline không?
5. Có thuộc một phân khúc/loại giao dịch hợp lệ không?
6. Mục tiêu phân tích có cần giữ phần đuôi không?

Nếu là lỗi, sửa hoặc loại theo quy tắc chất lượng có thể tái lập và lưu số lượng bị ảnh hưởng. Nếu là quan sát hợp lệ, giữ trong phân tích chính nếu estimand cần phản ánh population đó; có thể bổ sung phân tích độ nhạy.

## 17. Không winsorize hoặc trim chỉ để có kết quả dễ nhìn

Trimmed mean bỏ một tỷ lệ quan sát ở hai đuôi trước khi tính mean. Winsorized mean thay các giá trị ở đuôi bằng ngưỡng phân vị. Hai kỹ thuật có thể giảm ảnh hưởng của cực đoan, nhưng làm thay đổi thống kê mục tiêu.

Chỉ dùng khi:
- Có lý do thống kê/nghiệp vụ rõ.
- Quy tắc và tỷ lệ trim được xác định trước hoặc có giải trình.
- Báo cáo mean gốc và kết quả robust cạnh nhau khi phù hợp.
- Có phân tích độ nhạy với các quy tắc hợp lý.
- Không loại bỏ nhóm cần được quan sát vì chính nhóm đó gây chi phí hoặc rủi ro.

Không chọn tỷ lệ trim sau khi thử nhiều mức rồi chỉ báo con số có lợi. Với dữ liệu tài chính hoặc thời gian xử lý, đuôi dài có thể chính là phần quan trọng của rủi ro.

## 18. Dùng IQR và MAD để mô tả độ phân tán bền vững hơn

Interquartile range:

\[
IQR=Q_3-Q_1=P75-P25.
\]

IQR mô tả độ rộng của 50% quan sát ở giữa. Nó ít bị ảnh hưởng bởi cực đoan ở đuôi hơn range hoặc standard deviation.

Median absolute deviation:

\[
MAD=median(|x_i-median(x)|).
\]

MAD đo độ lệch tuyệt đối quanh median. Một số thư viện có tùy chọn scale MAD để ước lượng tương đương standard deviation dưới giả định phân phối chuẩn; cần ghi rõ dùng raw MAD hay scaled MAD.

| Thống kê phân tán | Nhạy với outlier | Ý nghĩa |
| --- | --- | --- |
| Range | Rất cao | Max trừ min |
| Standard deviation | Cao | Độ phân tán quanh mean |
| IQR | Thấp hơn | Độ rộng P25 đến P75 |
| MAD | Thấp hơn | Độ lệch tuyệt đối quanh median |

Không thay standard deviation bằng IQR trong một công thức suy luận nếu phương pháp yêu cầu SD. Hãy chọn thống kê theo câu hỏi và phương pháp ước lượng.

## 19. Độ lệch chuẩn và IQR không trả lời cùng một câu hỏi

Standard deviation đo độ phân tán quanh mean, nên nhạy với đuôi dài. IQR đo khoảng giữa 50% quan sát. Cả hai đều hữu ích.

Ví dụ:
- Nếu lập mô hình dự báo tổng nguồn lực, SD có thể cần cho mô hình sai số.
- Nếu mô tả ticket điển hình, median và IQR thường dễ đọc.
- Nếu quản lý SLA ở đuôi, P90/P95 có thể hữu ích hơn cả SD lẫn IQR.

Báo cáo tốt không nhất thiết chọn một chỉ số duy nhất. Có thể trình bày mean ± SD cho mục tiêu tổng thể, đồng thời median [P25, P75] và P90 để mô tả phân phối lệch.


## 20. Đọc histogram, box plot và ECDF trước khi tóm tắt

Mỗi biểu đồ giúp nhìn một khía cạnh:

- **Histogram:** hình dạng phân phối và các vùng có nhiều quan sát.
- **Box plot:** median, quartiles và các điểm nằm xa whiskers theo quy ước biểu đồ.
- **ECDF:** tỷ lệ quan sát không vượt quá từng giá trị; hữu ích khi so sánh toàn bộ phân phối.
- **Violin plot:** hình dạng mật độ cùng vị trí trung tâm, nhưng cần chú ý cách làm trơn.
- **Small multiples:** biểu đồ riêng cho từng nhóm để không che khác biệt.

Sơ đồ đọc phân phối:

~~~text
Dữ liệu số
   |
   v
Kiểm tra đơn vị, missing, duplicate và grain
   |
   v
Vẽ histogram / ECDF / box plot
   |
   +---- Đối xứng, ít đuôi ----> Mean + SD có thể dễ diễn giải
   |
   +---- Lệch / nhiều cực đoan -> Median + IQR + percentiles
   |
   +---- Nhiều đỉnh / nhóm khác -> Tách nhóm, kiểm tra composition
   |
   v
Chọn thống kê theo mục tiêu và báo cáo giới hạn
~~~

Box plot đánh dấu “outlier” theo quy tắc vẽ (thường dựa trên 1,5 × IQR), không phải bằng chứng rằng record sai hoặc cần xóa. Luôn kiểm tra nguồn và ngữ cảnh.

## 21. Cỡ mẫu và sự bất định của mean/median

Một median tính từ 10 ticket có thể thay đổi nhiều khi thêm vài quan sát. Một mean tính từ hàng nghìn ticket thường ổn định hơn, nhưng vẫn có thể bị ảnh hưởng bởi phụ thuộc theo khách/đối tác, sampling bias hoặc thay đổi population.

Khi báo cáo thống kê trung tâm, ghi:
- Sample size.
- Khoảng thời gian và population.
- Số nhóm và kích thước từng nhóm.
- Missing/excluded count.
- Độ phân tán.
- Khoảng tin cậy hoặc uncertainty interval khi phù hợp.

Đừng suy ra độ chính xác chỉ từ sample size. Nếu các dòng không độc lập hoặc mẫu không đại diện, standard error thông thường có thể quá nhỏ.

## 22. Confidence interval không sửa được estimand sai

Khoảng tin cậy quanh mean chỉ mô tả bất định của một ước lượng theo mô hình lấy mẫu và giả định đã dùng. Nó không tự:
- Chuyển mean thành median.
- Điều chỉnh cơ cấu nhóm.
- Sửa duplicate hoặc denominator sai.
- Loại bỏ selection bias.
- Biến tương quan thành quan hệ nhân quả.
- Khắc phục một population được định nghĩa sai.

Nếu cần khoảng tin cậy cho median hoặc percentile, chọn phương pháp phù hợp, chẳng hạn bootstrap với đơn vị resampling đúng. Với dữ liệu theo partner/customer, có thể cần cluster bootstrap thay vì resample từng dòng.

## 23. Đừng so mean của các nhóm có sample size quá nhỏ như thể chúng chắc chắn

Một nhóm có 5 booking và mean 12 ngày có thể thay đổi mạnh khi một booking mới xuất hiện. Nhóm có 5.000 booking và mean 8 ngày thường có độ bất định nhỏ hơn nếu thiết kế dữ liệu tương tự.

Khi xếp hạng nhóm:
- Hiển thị sample size và uncertainty.
- Đặt ngưỡng tối thiểu để công bố hoặc xếp hạng nếu policy yêu cầu.
- Không gọi nhóm có mean lớn nhất là nhóm “kém nhất” nếu n nhỏ.
- Xem phân phối và composition.
- Dùng shrinkage/hierarchical model nếu bài toán và năng lực phù hợp; không tự áp dụng chỉ để làm bảng đẹp.

Một dashboard xếp hạng đối tác theo mean có thể khiến đối tác nhỏ bị đánh giá quá mức do vài giao dịch hiếm.

## 24. Missing data có thể làm thay đổi mean và median

Nếu thời gian xử lý bị thiếu ở những ticket chưa đóng, tính mean trên ticket đã đóng có thể đánh giá thấp thời gian thực tế. Đây không chỉ là vấn đề missing value; nó có thể là censoring hoặc outcome chưa mature.

Cần hỏi:
- Vì sao giá trị thiếu?
- Missing có khác theo nhóm không?
- Có phải chưa đến thời điểm quan sát đủ không?
- Loại bỏ missing có làm thay đổi population không?
- Có cần survival analysis hoặc cách xử lý censoring không?

Không thay missing bằng 0 nếu 0 không đúng ý nghĩa. Không chỉ báo mean của các record complete mà bỏ qua tỷ lệ missing và lý do missing.

## 25. Grain và denominator: trung bình trên đơn vị nào?

Một booking có thể có nhiều event, một khách có nhiều booking, một đối tác có nhiều tài sản. Nếu query join bảng one-to-many rồi tính AVG, một số booking có thể bị lặp và được tính nhiều lần.

Trước khi tổng hợp:
1. Nêu rõ grain của bảng đầu vào.
2. Xác định khóa duy nhất của đơn vị phân tích.
3. Kiểm tra cardinality của join.
4. Tạo một record/đơn vị nếu estimand yêu cầu.
5. Xác định denominator cho rate.
6. Đối chiếu count trước và sau join.

Ví dụ mean thời gian thuê trên booking khác mean thời gian thuê trên customer. Nếu khách có nhiều booking, mean trên booking gán trọng số lớn hơn cho khách hoạt động nhiều. Mean trên customer trước tiên tính trung bình mỗi khách rồi mới tổng hợp; đây là estimand khác.

## 26. Tỷ lệ phần trăm là mean của biến nhị phân, nhưng phải dùng đúng trọng số

Nếu outcome là 0/1, mean của biến đó bằng tỷ lệ outcome = 1:

\[
\bar{y}=\frac{\sum_i y_i}{n}=\frac{\text{successes}}{\text{eligible units}}.
\]

Khi tổng hợp tỷ lệ nhóm, phải cộng numerator và denominator, hoặc weighted average theo denominator:

\[
p_{overall}=\frac{\sum_g successes_g}{\sum_g eligible_g}.
\]

Không lấy trung bình đơn giản các tỷ lệ nhóm trừ khi mục tiêu là mỗi nhóm có trọng số bằng nhau. Cũng không dùng số lượng success làm denominator thay cho số đơn vị eligible.

## 27. Khi nào nên phân tầng, khi nào nên chuẩn hóa hoặc điều chỉnh?

| Cách tiếp cận | Phù hợp khi | Điểm cần thận trọng |
| --- | --- | --- |
| Báo cáo từng nhóm | Muốn nhìn rõ khác biệt và quy mô | Nhiều nhóm làm bảng khó đọc; nhóm nhỏ |
| Weighted aggregate | Muốn mô tả population theo cơ cấu thực tế | Cơ cấu có thể thay đổi theo thời gian |
| Standardization | Muốn so sánh trên cùng mix tham chiếu | Chọn trọng số và kiểm tra overlap |
| Regression adjustment | Có covariates phù hợp và mô hình được kiểm tra | Functional form, confounding, missingness |
| Stratified sampling/analysis | Thiết kế có strata hoặc cần kiểm soát mix | Cần dùng đúng weights và design |

Không có phương pháp nào luôn đúng. Chọn theo estimand: mô tả population hiện tại, so sánh trên cơ cấu chung hay ước lượng hiệu ứng.

## 28. Khác biệt nhóm không tự chứng minh nguyên nhân

Nếu nhóm A có mean cao hơn nhóm B, chưa thể nói membership ở A gây ra mức cao đó. Nhóm có thể khác về:
- Thời gian, khu vực hoặc mùa vụ.
- Loại booking/tài sản.
- Khách mới/cũ.
- Eligibility hoặc quy trình tuyển mẫu.
- Giá, chính sách và khả năng tiếp cận.
- Chất lượng dữ liệu hoặc mức độ thiếu.

Muốn kết luận nhân quả, cần thiết kế và giả định phù hợp như randomized experiment hoặc phương pháp causal inference có kiểm tra. Điều chỉnh theo một vài biến không tự loại bỏ mọi confounding.

## 29. Báo cáo kết quả mà không che phân phối

Một bảng tóm tắt tốt có thể hiển thị:

| Nhóm | n | Mean | SD | Median | P25–P75 | P90 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 500 | 4,8 | 6,2 | 2,0 | 1,0–5,0 | 13,0 |
| B | 120 | 7,1 | 11,5 | 2,5 | 1,0–8,0 | 22,0 |

Các số trong bảng chỉ là ví dụ giả định. Khi báo cáo thực tế:
- Dùng cùng đơn vị và quy tắc percentile.
- Ghi thời gian, population và filter.
- Hiển thị n để người đọc hiểu quy mô.
- Nêu missing/excluded rows.
- Không so mean giữa các nhóm nếu mix khác mà không giải thích.
- Dùng biểu đồ để người đọc nhìn được đuôi và nhiều đỉnh.

Nếu không gian dashboard hạn chế, ưu tiên hiển thị mean cùng median hoặc P90, n và một đường link tới phân phối chi tiết.

## 30. Một quy trình ra quyết định trước khi dùng mean

Trước khi đưa mean vào slide hoặc dashboard, đi qua các câu hỏi:

1. Mean đang tính trên đơn vị nào?
2. Tổng và denominator có đúng không?
3. Phân phối có lệch, nhiều đỉnh hoặc đuôi dài không?
4. Outlier là lỗi hay quan sát hợp lệ?
5. Có nhóm nào khác biệt về kích thước hoặc tỷ trọng không?
6. Trung bình nhóm đã được weighted đúng chưa?
7. Tổng thể và within-group có thể đảo chiều không?
8. Mean có đúng estimand cần hỗ trợ quyết định không?
9. Cần median, percentile, IQR hoặc phân tích sensitivity nào?
10. Có uncertainty, sample size và missingness đi kèm không?

Nếu chưa trả lời được, không phát hành một con số mean đơn lẻ như thể nó mô tả toàn bộ dữ liệu.


## 31. Python: tóm tắt phân phối bằng pandas

Ví dụ với dữ liệu ticket ở mục 6:

~~~python
import numpy as np
import pandas as pd

hours = pd.Series([1, 1, 1, 2, 2, 2, 3, 3, 4, 21])

summary = {
    "n": int(hours.count()),
    "mean": float(hours.mean()),
    "median": float(hours.median()),
    "p25": float(hours.quantile(0.25)),
    "p75": float(hours.quantile(0.75)),
    "p90": float(hours.quantile(0.90)),
    "sd_sample": float(hours.std(ddof=1)),
    "iqr": float(hours.quantile(0.75) - hours.quantile(0.25)),
    "mad_raw": float(np.median(np.abs(hours - hours.median()))),
}

print(pd.Series(summary))
~~~

Với bộ dữ liệu này, mean là 4 và median là 2. Quantile mặc định của pandas dùng phương pháp nội suy; nếu cần so sánh chính xác với công cụ khác, ghi rõ quantile method và version.

## 32. Python: weighted mean và không lấy trung bình các mean nhóm

~~~python
groups = pd.DataFrame({
    "area": ["A", "B"],
    "n": [90, 10],
    "mean_hours": [2.0, 10.0],
})

weighted_mean = (
    (groups["n"] * groups["mean_hours"]).sum()
    / groups["n"].sum()
)

unweighted_group_mean = groups["mean_hours"].mean()

print({
    "weighted_mean_hours": weighted_mean,
    "unweighted_mean_of_group_means": unweighted_group_mean,
})
~~~

Kết quả lần lượt là 2,8 giờ và 6 giờ. Cần chọn con số theo câu hỏi. Nếu mô tả một ticket ngẫu nhiên trong population gồm 100 ticket, weighted mean 2,8 giờ là phù hợp. Nếu mục tiêu là mô tả trung bình của hai khu vực với trọng số ngang nhau, 6 giờ là một estimand khác và phải gọi đúng tên.

## 33. Python: phát hiện nghịch lý Simpson và chuẩn hóa cơ cấu

~~~python
rates = pd.DataFrame({
    "channel": ["A", "A", "B", "B"],
    "trip_group": ["short", "long", "short", "long"],
    "eligible": [90, 10, 10, 90],
    "completed": [18, 8, 1, 63],
})

rates["rate"] = rates["completed"] / rates["eligible"]

overall = (
    rates.groupby("channel")
    .agg(
        eligible=("eligible", "sum"),
        completed=("completed", "sum"),
    )
)
overall["rate"] = overall["completed"] / overall["eligible"]

# Cơ cấu tham chiếu 50% short, 50% long.
reference_weights = {"short": 0.5, "long": 0.5}

standardized = (
    rates.assign(
        weight=rates["trip_group"].map(reference_weights)
    )
    .assign(weighted_rate=lambda d: d["rate"] * d["weight"])
    .groupby("channel")["weighted_rate"]
    .sum()
)

print("Within-group rates:")
print(rates[["channel", "trip_group", "eligible", "rate"]])
print("Observed overall rates:")
print(overall)
print("Standardized rates:")
print(standardized)
~~~

Kết quả:
- Trong từng nhóm, A cao hơn B 10 điểm phần trăm.
- Tỷ lệ quan sát tổng thể: A 26%, B 64%.
- Tỷ lệ chuẩn hóa 50/50: A 50%, B 40%.

Đây là minh họa mô tả. Không diễn giải chuẩn hóa như hiệu ứng nhân quả nếu chưa có thiết kế và giả định phù hợp.

## 34. R: mean, median, quantile và chuẩn hóa theo nhóm

~~~r
hours <- c(1, 1, 1, 2, 2, 2, 3, 3, 4, 21)

c(
  n = length(hours),
  mean = mean(hours),
  median = median(hours),
  p25 = unname(quantile(hours, 0.25)),
  p75 = unname(quantile(hours, 0.75)),
  p90 = unname(quantile(hours, 0.90)),
  sd = sd(hours),
  iqr = IQR(hours),
  mad_raw = mad(hours, constant = 1)
)
~~~

Trong R, mad() mặc định nhân với hằng số hiệu chỉnh để ước lượng SD dưới phân phối chuẩn; constant = 1 trả về raw MAD. Ghi lựa chọn này khi so sánh với Python.

Ví dụ chuẩn hóa tỷ lệ:

~~~r
rates <- data.frame(
  channel = c("A", "A", "B", "B"),
  trip_group = c("short", "long", "short", "long"),
  eligible = c(90, 10, 10, 90),
  completed = c(18, 8, 1, 63)
)

rates$rate <- rates$completed / rates$eligible
rates$weight <- 0.5
rates$weighted_rate <- rates$rate * rates$weight

aggregate(
  weighted_rate ~ channel,
  data = rates,
  FUN = sum
)
~~~

Kết quả chuẩn hóa là 50% cho A và 40% cho B. Nếu reference weights thay đổi, standardized result cũng thay đổi; luôn lưu cơ cấu tham chiếu.

## 35. SQL: tính tỷ lệ nhóm và tổng thể từ numerator/denominator

Ví dụ PostgreSQL với một dòng trên eligible booking và cột trip_group đã được chuẩn hóa:

~~~sql
SELECT
    channel,
    CASE
      WHEN GROUPING(trip_group) = 1 THEN 'ALL'
      ELSE trip_group
    END AS trip_group,
    COUNT(*) AS eligible_bookings,
    SUM(CASE WHEN completed THEN 1 ELSE 0 END) AS completed_bookings,
    SUM(CASE WHEN completed THEN 1.0 ELSE 0.0 END)
      / NULLIF(COUNT(*), 0) AS completion_rate
FROM analytics.approved_booking_outcomes
GROUP BY GROUPING SETS (
    (channel, trip_group),
    (channel)
)
ORDER BY channel, GROUPING(trip_group), trip_group;
~~~

Không lấy AVG(completion_rate) từ bảng đã tổng hợp nhóm nếu không có trọng số đúng. Hãy cộng numerator và denominator từ grain gốc hoặc dùng weighted average đã xác định rõ.

## 36. SQL: standardized rate theo trọng số tham chiếu

Ví dụ khi reference mix đã được định nghĩa và lưu trong một bảng cấu hình:

~~~sql
WITH group_rates AS (
    SELECT
        channel,
        trip_group,
        COUNT(*) AS eligible,
        SUM(CASE WHEN completed THEN 1 ELSE 0 END)::numeric
          / NULLIF(COUNT(*), 0) AS rate
    FROM analytics.approved_booking_outcomes
    GROUP BY channel, trip_group
)
SELECT
    r.channel,
    SUM(r.rate * w.reference_weight) AS standardized_rate
FROM group_rates AS r
JOIN analytics.reference_trip_mix AS w
  ON w.trip_group = r.trip_group
GROUP BY r.channel;
~~~

Trước khi dùng kết quả, xác minh:
- Reference weights cộng đúng 1.
- Mọi channel có dữ liệu cho mọi nhóm cần chuẩn hóa.
- Nhóm và eligibility được định nghĩa nhất quán.
- Bảng reference mix có version, owner và ngày hiệu lực.
- Không có group thiếu bị loại âm thầm khỏi phép tính.


## 37. Chọn thống kê theo quyết định cần hỗ trợ

Một số ví dụ:

| Câu hỏi kinh doanh | Thống kê nên cân nhắc | Vì sao |
| --- | --- | --- |
| Tổng giờ hỗ trợ cần bố trí bình quân mỗi ticket | Mean | Liên hệ trực tiếp tổng giờ/tổng ticket |
| Ticket điển hình được giải quyết bao lâu? | Median và IQR | Ít bị một số ticket rất lâu chi phối |
| 90% ticket có hoàn tất trong SLA không? | Tỷ lệ đạt ngưỡng và P90 | Đo trực tiếp phần đuôi |
| Nhóm nào có doanh thu bình quân/booking cao? | Mean có trọng số đúng, kèm median | Cần phân biệt tổng doanh thu và booking điển hình |
| Kênh nào có conversion tốt hơn trên cùng mix? | Within-group và standardized rate | Tránh composition effect |
| Rủi ro của giao dịch cực lớn là bao nhiêu? | Mean, quantiles và tail metrics | Không được bỏ đuôi nếu đuôi là rủi ro |
| Đối tác nhỏ nào có hiệu suất thấp? | Phân phối, n và uncertainty | Tránh xếp hạng quá mức từ mẫu nhỏ |

Đừng chọn median chỉ vì nó ổn định hơn. Hãy chọn statistic trả lời đúng câu hỏi và bổ sung các thống kê khác để người đọc không hiểu nhầm.

## 38. So sánh theo thời gian: giữ cố định định nghĩa và xem cả mix

Khi báo cáo mean theo tuần/tháng, kiểm tra:
- Mỗi kỳ có cùng population và eligibility không?
- Ticket/booking đã đủ thời gian quan sát chưa?
- Thời gian mở/đóng được tính cùng timezone không?
- Có thay đổi kênh, khu vực, loại booking hoặc policy không?
- Có nhóm mới được thêm vào hoặc nhóm cũ biến mất không?
- Tỷ trọng từng nhóm thay đổi thế nào?

Có thể trình bày hai góc nhìn:
1. **Actual mix:** mean/rate theo cơ cấu thật của từng kỳ, phản ánh kết quả tổng thể thực tế.
2. **Fixed mix:** kết quả chuẩn hóa trên cơ cấu tham chiếu cố định, giúp nhìn thay đổi within-group trên cùng mix.

Hai chuỗi không thay thế nhau. Actual mix hữu ích cho tổng vận hành; fixed mix giúp tách composition effect. Báo cáo cần ghi reference period và weights.

## 39. Phân tích độ nhạy khi xử lý outlier

Nếu một số giá trị lớn ảnh hưởng mạnh tới mean, hãy so sánh các kịch bản có căn cứ:

- Giữ toàn bộ quan sát hợp lệ.
- Sửa hoặc loại record đã xác minh là lỗi.
- Báo thêm median/IQR/P90.
- Tính trimmed hoặc winsorized mean với quy tắc định trước nếu phù hợp.
- Phân tích riêng nhóm giao dịch có cơ chế khác biệt.
- Đối chiếu với nguồn dữ liệu gốc.

Bảng độ nhạy cần ghi số quan sát trước/sau, rule, lý do và kết quả. Không được giấu kết quả gốc hoặc chỉ công bố kịch bản thuận lợi.

Nếu extreme value là sự kiện có thật và có ý nghĩa kinh doanh, phân tích tail có thể quan trọng hơn một mean “ổn định”.

## 40. Ví dụ cách trình bày cho lãnh đạo

Thay vì viết:

> Thời gian xử lý ticket trung bình là 4 giờ.

Hãy viết:

> Trong 10 ticket giả định, mean thời gian xử lý là 4 giờ/ticket, median là 2 giờ và có một ticket mất 21 giờ. Mean phản ánh tổng thời gian trên mỗi ticket, trong khi median cho thấy vị trí giữa phân phối. Trước khi đánh giá SLA, cần xem P90, loại ticket, nguyên nhân của trường hợp 21 giờ và tỷ lệ ticket chưa đủ thời gian quan sát.

Với so sánh kênh:

> Tỷ lệ hoàn tất quan sát tổng thể là 26% ở kênh A và 64% ở kênh B. Tuy nhiên, A cao hơn B trong cả nhóm hành trình ngắn và dài; chênh lệch tổng thể xuất phát từ cơ cấu nhóm khác nhau. Khi chuẩn hóa cả hai kênh theo mix 50/50, tỷ lệ lần lượt là 50% và 40%. Đây là so sánh mô tả theo cơ cấu tham chiếu, chưa phải bằng chứng nhân quả.

Cách trình bày tốt phân biệt rõ actual, standardized và within-group results; nêu giới hạn thay vì chọn một con số duy nhất.

## 41. Những lỗi thường gặp khi dùng trung bình

| Lỗi | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| Dùng mean để mô tả phân phối lệch mà không có median | Đuôi dài có thể kéo mean xa phần lớn quan sát | Báo mean cùng median, quantiles và biểu đồ |
| Xóa outlier vì làm kết quả xấu | Có thể loại bỏ sự kiện thật quan trọng | Kiểm tra nguồn, đơn vị và sensitivity |
| Lấy trung bình không trọng số các mean nhóm | Gán trọng số sai cho nhóm có n khác nhau | Dùng numerator/denominator hoặc weights đúng |
| Chỉ báo tỷ lệ tổng thể | Cơ cấu nhóm có thể đảo chiều so sánh | Báo within-group và group mix |
| Gọi standardized rate là actual rate | Hai estimand khác nhau | Ghi rõ reference weights |
| So sánh mean của nhóm n nhỏ | Ước lượng không ổn định | Hiển thị n và uncertainty |
| Không kiểm tra grain sau join | Record có thể bị nhân nhiều lần | Kiểm uniqueness và join cardinality |
| Bỏ qua missing/censoring | Mean trên complete cases có thể lệch | Báo missingness và xử lý theo cơ chế |
| Dùng P90 như giá trị tối đa | Vẫn có 10% quan sát lớn hơn P90 | Diễn giải đúng percentile |
| Diễn giải khác biệt mô tả thành nhân quả | Có thể còn confounding | Dùng thiết kế causal phù hợp |
| So sánh theo thời gian khi mix thay đổi | Composition effect bị nhầm là performance | Actual mix và fixed mix |
| Chỉ hiển thị một số trung bình | Người đọc không thấy phân phối và quy mô | Kèm n, spread và segment details |

## 42. Bài tập thực hành: đọc trung bình và cơ cấu nhóm

Dùng các dữ liệu giả định trong bài. Hãy tự giải trước khi xem đáp án.

### A. Mean, median và phân phối

1. Tính mean và median của 10 ticket có thời gian 1, 1, 1, 2, 2, 2, 3, 3, 4, 21 giờ.
2. Vì sao mean là 4 giờ nhưng không thể kết luận ticket điển hình mất 4 giờ?
3. Nêu ba lý do có thể tạo ra một outlier 21 giờ.
4. Khi nào mean là statistic phù hợp hơn median?
5. Nếu muốn biết 90% ticket có hoàn tất trong 8 giờ không, nên báo statistic nào?
6. Phân biệt IQR và standard deviation.
7. Vì sao box plot đánh dấu một điểm là outlier không đủ lý do để xóa điểm đó?
8. Nêu ba thống kê nên báo cùng mean khi phân phối lệch phải.

### B. Weighted mean và Simpson's paradox

9. Khu vực A có 90 ticket mean 2 giờ; khu vực B có 10 ticket mean 10 giờ. Tính overall weighted mean.
10. Tính mean không trọng số của hai mean nhóm. Nó trả lời câu hỏi gì?
11. Vì sao không thể mặc định mean của các mean là mean tổng thể?
12. Tính conversion rate tổng thể của kênh A và B trong bảng ở mục 12.
13. So sánh within-group rates của A và B.
14. Tính standardized rate khi short/long có trọng số 50/50.
15. Giải thích vì sao actual overall rate và standardized rate có thể đảo chiều.
16. Nêu ít nhất bốn trường cần ghi khi công bố standardized rate.

### C. Chất lượng dữ liệu và suy luận

17. Vì sao grain và join cardinality ảnh hưởng mean?
18. Một số ticket chưa đóng nên thiếu resolution time. Vì sao bỏ chúng có thể gây bias?
19. Nêu hai khác biệt giữa actual mix và fixed mix.
20. Vì sao standardized rate không tự chứng minh causal effect?
21. Khi so sánh mean của nhóm có n rất nhỏ, cần bổ sung gì?
22. Nêu hai trường hợp nên dùng cluster bootstrap thay vì bootstrap từng dòng.
23. Vì sao P90 không phải giá trị tối đa?
24. Nếu outlier là một sự cố vận hành có thật, nên xử lý thế nào trong báo cáo?

### D. Thực hành và diễn giải

25. Viết Python tính mean, median, P25, P75 và IQR.
26. Viết công thức SQL tính tỷ lệ từ numerator và denominator, tránh average các tỷ lệ nhóm.
27. Vì sao cần ghi quantile interpolation method khi so sánh giữa công cụ?
28. Viết hai câu báo cáo phân biệt mean và median của ticket.
29. Nêu năm câu hỏi cần trả lời trước khi đưa mean lên dashboard.
30. Viết một khuyến nghị cho bảng kênh A/B ở mục 12 mà không đưa ra kết luận nhân quả.

## 43. Đáp án và hướng suy luận cho 30 bài tập

1. Tổng là 40 giờ, mean = 40/10 = 4 giờ. Giá trị thứ 5 và thứ 6 đều là 2, median = 2 giờ.
2. Ticket 21 giờ kéo mean lên; median mô tả vị trí giữa. Mean vẫn phản ánh tổng giờ trên mỗi ticket.
3. Sự cố thật, ticket có loại đặc biệt, lỗi timestamp/đơn vị, duplicate hoặc lỗi join.
4. Khi mục tiêu là tổng giá trị chia cho số đơn vị, expected value hoặc lập kế hoạch tổng nguồn lực theo mỗi đơn vị.
5. Tỷ lệ ticket hoàn tất trong 8 giờ và/hoặc P90; cần định nghĩa denominator và cohort đã mature.
6. IQR = P75 − P25, mô tả 50% giữa; SD đo độ phân tán quanh mean và nhạy hơn với cực đoan.
7. Quy tắc box plot chỉ đánh dấu điểm xa; không xác minh nguồn, lỗi đo hay tính hợp lệ nghiệp vụ.
8. Median, IQR, P90/P95, n và histogram là các lựa chọn hữu ích.
9. (90×2 + 10×10) / 100 = 2,8 giờ.
10. (2+10)/2 = 6 giờ; nó mô tả mean của hai khu vực với trọng số ngang nhau.
11. Vì nhóm có sample size khác nhau; mỗi mean nhóm cần trọng số theo n nếu muốn mean trên toàn bộ quan sát có trọng số đều.
12. A: (18+8)/(90+10)=26%. B: (1+63)/(10+90)=64%.
13. Short: A 20%, B 10%. Long: A 80%, B 70%. A cao hơn B 10 điểm phần trăm trong mỗi nhóm.
14. A: 0,5×20% + 0,5×80% = 50%. B: 0,5×10% + 0,5×70% = 40%.
15. A có 90% short; B có 90% long. Vì long có conversion cao hơn, cơ cấu quan sát làm B có actual overall cao hơn dù A cao hơn trong từng nhóm.
16. Reference population/mix, trọng số từng nhóm, định nghĩa nhóm, overlap/positivity, sample size và phương pháp tính.
17. Join one-to-many có thể lặp record, làm thay đổi trọng số và denominator; mean sau join không còn trên grain ban đầu.
18. Ticket chưa đóng thường có thời gian dài hơn nhưng chưa có outcome cuối; complete-case mean có thể đánh giá thấp duration và bỏ qua censoring.
19. Actual mix dùng tỷ trọng thật từng kỳ; fixed mix dùng cùng một bộ trọng số tham chiếu để so sánh trên cơ cấu chung.
20. Standardization chỉ điều chỉnh theo nhóm đã chọn; confounding, selection và các biến chưa đo vẫn có thể tồn tại.
21. n, phân phối, uncertainty/CI, missingness và giới hạn; tránh xếp hạng chắc chắn khi mẫu quá nhỏ.
22. Khi quan sát phụ thuộc trong cùng customer, partner, store, cohort hoặc cluster randomization unit.
23. P90 là ngưỡng 90% quan sát không vượt quá; khoảng 10% vẫn cao hơn.
24. Giữ trong phân tích chính nếu hợp lệ; mô tả riêng, phân tích tail và nêu nguyên nhân. Chỉ sửa/loại nếu xác minh là lỗi theo rule có thể tái lập.
25. Ví dụ: x.mean(), x.median(), x.quantile([.25,.75]), và x.quantile(.75)-x.quantile(.25).
26. SUM(successes)::numeric / NULLIF(SUM(eligible),0), hoặc tính từ grain gốc với đúng denominator.
27. Vì các quy tắc nội suy khác nhau có thể cho percentile khác, nhất là mẫu nhỏ.
28. Ví dụ: “Mean thời gian ticket là 4 giờ; median là 2 giờ. Chênh lệch cho thấy đuôi phải kéo mean lên; cần xem P90 và ticket 21 giờ trước khi đánh giá SLA.”
29. Unit/grain, denominator, shape/outliers, group mix, missingness, n và uncertainty.
30. “A cao hơn B trong cả hai nhóm hành trình, nhưng actual overall thấp hơn do A có tỷ trọng short lớn hơn. Trên mix tham chiếu 50/50, A đạt 50% và B 40%; đây là so sánh mô tả, cần kiểm tra phân bổ kênh và confounding trước khi kết luận hiệu quả.”

## 44. Checklist trước khi công bố một con số trung bình

~~~text
A. DEFINITIONS
[ ] Metric, unit of analysis, grain và population được ghi.
[ ] Numerator/denominator hoặc tổng/số quan sát đúng.
[ ] Filter, thời gian, timezone và cohort maturity được xác định.
[ ] Missing/excluded rows được đếm và giải thích.

B. DISTRIBUTION
[ ] Đã xem histogram/ECDF/box plot.
[ ] Đã kiểm tra skewness, multiple modes và tail.
[ ] Mean được đặt cạnh median và quantiles khi cần.
[ ] Outlier đã được kiểm tra nguồn, không xóa tùy tiện.
[ ] Spread (SD/IQR/MAD) và n được hiển thị phù hợp.

C. GROUPS / WEIGHTS
[ ] Sample size và tỷ trọng từng nhóm được kiểm.
[ ] Không lấy trung bình các group means sai trọng số.
[ ] Rate được tổng hợp từ numerator/denominator.
[ ] Within-group và overall được so sánh.
[ ] Standardized rate có reference mix và weights rõ.
[ ] Không diễn giải mô tả thành nhân quả.

D. UNCERTAINTY / COMMUNICATION
[ ] CI/uncertainty phù hợp với thiết kế khi cần.
[ ] Nhóm nhỏ và phụ thuộc theo cluster được xem xét.
[ ] Percentile method và version được ghi khi cần.
[ ] Kết luận nêu rõ mean đang trả lời câu hỏi nào.
[ ] Hạn chế và hành động tiếp theo được ghi.

~~~

### Ba câu hỏi tự kiểm

1. Mean này có đại diện cho đơn vị mà người đọc nghĩ nó đại diện không?
2. Nếu tách nhóm hoặc xem phân phối, kết luận có thay đổi không?
3. Tôi có thể giải thích trọng số, denominator và các quan sát cực đoan không?

Nếu chưa trả lời được, hãy bổ sung phân phối, subgroup hoặc sensitivity analysis trước khi phát hành.

## 45. Kết luận: trung bình chỉ hữu ích khi biết nó đang tóm tắt điều gì

Mean là một thống kê quan trọng, nhưng không phải lúc nào cũng mô tả tốt quan sát điển hình. Với phân phối lệch phải, một vài giá trị lớn có thể kéo mean lên; median, IQR và percentile giúp người đọc thấy vị trí giữa và phần đuôi. Outlier cần được xác minh trước khi sửa hoặc loại vì nó có thể là lỗi dữ liệu hoặc một sự kiện thật có ý nghĩa.

Khi có nhiều nhóm, tỷ trọng và sample size quyết định cách tổng hợp. Weighted mean phải dùng trọng số đúng; mean không trọng số của các mean nhóm thường trả lời một câu hỏi khác. Nghịch lý Simpson cho thấy kết quả tổng thể có thể đảo chiều so với within-group. Standardization giúp so sánh trên cùng mix tham chiếu nhưng không tự chứng minh quan hệ nhân quả.

Trong ca ticket, mean là 4 giờ trong khi median là 2 giờ vì một ticket mất 21 giờ. Trong ca kênh, A cao hơn B ở từng nhóm hành trình nhưng actual overall thấp hơn do cơ cấu short/long khác nhau. Cả hai trường hợp đều cho thấy cần nhìn dữ liệu ở nhiều mức trước khi đưa ra khuyến nghị.

**Thông điệp cuối:** Đừng hỏi “mean là bao nhiêu?” trước khi hỏi “mean của ai, trên đơn vị nào, với phân phối và cơ cấu nhóm nào?”. Một báo cáo tốt đặt mean trong bối cảnh của median, quantiles, weights, sample size và mục tiêu kinh doanh để biến con số tóm tắt thành bằng chứng có thể diễn giải.

