# Đo độ trễ, thông lượng, điểm bão hòa và xu hướng bộ nhớ theo cùng tải để nghiệm thu hiệu năng

> **Trọng tâm bài học:** Đọc đồng thời độ trễ, thông lượng hữu ích, dấu hiệu bão hòa và xu hướng bộ nhớ trong các bảng cố định để lập quyết định nghiệm thu có thể đối chiếu. **Nguyên tắc cốt lõi:** Chỉ so sánh khi ranh giới đếm, công việc và điều kiện giống nhau; phân biệt kết quả đã biết với giả thuyết và điều chưa đủ chứng cứ.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt đầu vào, số hoàn tất, số thành công và số chưa hoàn tất trong một cửa sổ quan sát.
- Tính p50, p95, p99 của bảng L theo quy ước nearest-rank; diễn giải phân vị F đúng quần thể thành công.
- So sánh hai bản dựng với cùng điều kiện, không đánh đồng việc hoàn tất nhiều yêu cầu với phục vụ đúng nghiệp vụ.
- Nhận ra dấu hiệu phù hợp với bão hòa trong số liệu sẵn có, đồng thời chỉ rõ điều chưa thể suy ra về điểm bão hòa.
- Tính thay đổi bộ nhớ sau cùng lượng công việc và cùng trạng thái nghỉ, phân biệt mức hiện tại với mức đỉnh.
- Viết biên bản nghiệm thu có tiêu chí, phép tính, kết luận và giới hạn chứng cứ.

Trong đồ án ứng dụng Python, một phiên bản không được coi là tốt hơn chỉ vì một con số thời gian giảm. Nó có thể trả lỗi nhanh hơn, hoàn thành ít công việc hơn hoặc giữ lại nhiều bộ nhớ hơn. Nghiệm thu hiệu năng phải trả lời đồng thời: kết quả có đúng không, người dùng chờ bao lâu, bao nhiêu công việc hoàn thành và tài nguyên có biểu hiện bất ổn không?

Bài này thuộc phạm vi xây dựng và phát hành ứng dụng Python, từ công cụ dòng lệnh đến dịch vụ web. Tình huống minh họa là dịch vụ web Python giả tưởng **Sổ việc Nhỏ**, do nhóm đồ án sở hữu, có API và cơ sở dữ liệu. Bài tập chỉ đọc các bảng số liệu tổng hợp, hữu hạn, được cung cấp sẵn bên dưới. Không cần ứng dụng đang chạy, địa chỉ dịch vụ, tài khoản, cài đặt thư viện hay thực thi mã.

> **Giới hạn thực hành:** Tất cả số liệu trong bài là dữ liệu tổng hợp phục vụ học tập, không phải kết quả đo một hệ thống thật. Chỉ thực hiện phép tính tĩnh và lập luận trên những bảng cố định này. Không tạo lưu lượng, không chạy công cụ tải hoặc stress, không thăm dò mục tiêu và không tìm giới hạn chịu tải thực tế. Kết luận nghiệm thu chỉ có giá trị trong tình huống giấy đã định nghĩa, không phải giấy chứng nhận triển khai sản xuất.

Sản phẩm cuối là một biên bản ngắn dựa trên dữ liệu đã cho, không phải chương trình đo hay kịch bản thực thi.

## 1. Định nghĩa phép so sánh trước khi nhìn kết quả

### 1.1. Hai bản dựng và điều kiện cố định

Bảng sau là **hồ sơ giả định đã cung cấp**, không phải yêu cầu dựng môi trường mới.

| Thuộc tính | Giá trị cố định của tình huống |
| --- | --- |
| Ứng dụng | Sổ việc Nhỏ, dịch vụ Python của nhóm đồ án |
| Bản đối chiếu | A: `build-A`; B: `build-B` |
| Môi trường | Python 3.13; cùng hệ điều hành và bộ phụ thuộc đã khóa phiên bản |
| Tiến trình ứng dụng | Một tiến trình ASGI; không thay số tiến trình giữa A và B |
| Tài nguyên giả định | Một vCPU; cùng hạn mức bộ nhớ; vùng kết nối cơ sở dữ liệu có 2 ô |
| Dữ liệu nghiệp vụ | Cùng bản sao dữ liệu giả lập, cùng số bản ghi và kích thước nội dung |
| Cấu hình | Cùng chế độ nhật ký, quan sát bộ nhớ, xác thực và bộ nhớ đệm ban đầu |
| Công việc W | 200 yêu cầu nghiệp vụ: 160 lượt đọc danh sách và 40 lượt thêm việc |
| Lịch đầu vào W | Cùng lịch giả lập đã cố định trong cửa sổ 20 giây; trung bình 10 yêu cầu/giây |
| Chính sách | Không thử lại; không gộp nhiều yêu cầu thành một; không tính hai lần cùng công việc |
| Đúng nghiệp vụ | Thành công chỉ khi cả trạng thái trả về và nội dung đều đúng theo đáp án giả lập |

Số yêu cầu đầu vào và tỉ lệ đọc/ghi bằng nhau vẫn chưa đủ để gọi là “cùng tải”. Kích thước nội dung, phân bố thời điểm đến và trạng thái dữ liệu cũng thuộc điều kiện so sánh. Một lượt đọc vài bản ghi không tương đương một lượt xuất toàn bộ dữ liệu.

Ở đây, toàn bộ điều kiện trên đã được cố định trong đề. Không suy ra rằng B khác A ở đúng một dòng mã, cũng không gán cải thiện cho một thay đổi cụ thể: đề không cung cấp bản sửa mã để chứng minh quan hệ nhân quả.

### 1.2. Ba nhóm dữ liệu không được cộng lẫn

Bài cung cấp ba nhóm độc lập:

1. **L:** 20 độ trễ minh họa cách tính phân vị, không dùng nghiệm thu A/B.
2. **F:** Sáu dòng kết quả A/B tại cùng công việc W, dùng so sánh độ trễ, thông lượng và dấu hiệu bão hòa. Mỗi dòng là một lần quan sát độc lập, bắt đầu không có công việc tồn và cùng dữ liệu ban đầu.
3. **M:** Hai chuỗi bộ nhớ A/B, mỗi chuỗi theo một tiến trình liên tục qua bốn chu kỳ W. Đây là bộ dữ liệu riêng, không phải phần nối tiếp của các dòng F.

Không nối F với M thành một phiên đo dài. Không xem ba dòng độc lập của F là ba đoạn thời gian liên tiếp để suy ra hàng đợi tăng dần.

Sơ đồ sau là luồng **đọc hồ sơ có sẵn**, không phải luồng thực thi ứng dụng hay thu thập thêm dữ liệu. L chỉ phục vụ học cách tính phân vị; F và M là hai nhánh chứng cứ khác phạm vi.

```mermaid
flowchart TD
    A["Hồ sơ W và tiêu chí cố định"] --> B{"Cùng điều kiện và đủ dữ kiện bắt buộc?"}
    B -->|Không| C["Ghi chưa đủ chứng cứ; không tự điền số"]
    B -->|Có| D["F: kiểm tra N = S + E + U"]
    B -->|Có| E["M: xác nhận trạng thái mốc và đơn vị"]
    D --> F["Đọc phân vị thành công, thông lượng và dấu hiệu chờ"]
    E --> G["Đối chiếu đỉnh RSS và xu hướng 30–120 s"]
    F --> H["Đối chiếu từng điều kiện nghiệm thu"]
    G --> H
    H --> I["Biên bản A/B và giới hạn suy luận"]
```

## 2. Từ điển chỉ số: phải biết tử số, mẫu số và phạm vi

Google SRE phân biệt độ trễ, lượng công việc đến, lỗi và mức bão hòa. Độ trễ của yêu cầu thành công cần được phân biệt với độ trễ của yêu cầu thất bại; một lỗi trả về rất nhanh không chứng minh trải nghiệm tốt. [Nguồn: Google SRE, Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/).

Trong bài này, các ký hiệu có nghĩa như sau:

| Ký hiệu/chỉ số | Nghĩa và phạm vi trong dữ liệu F |
| --- | --- |
| T | Cửa sổ quan sát cố định, 20 giây |
| N | Số yêu cầu nghiệp vụ đi vào trong cửa sổ, 200 |
| S | Số yêu cầu hoàn tất đúng nghiệp vụ trước mốc kết thúc cửa sổ |
| E | Số yêu cầu đã hoàn tất nhưng thất bại trước mốc kết thúc |
| U | Số yêu cầu chưa hoàn tất tại mốc kết thúc, gồm đang chờ và đang xử lý |
| D | Số đã hoàn tất, bằng S + E |
| Q cuối | Số còn chờ ô kết nối cơ sở dữ liệu tại mốc kết thúc |
| Độ trễ thành công | Khoảng từ khi yêu cầu đi vào ranh giới ứng dụng đến khi kết quả đúng hoàn tất |
| Ô DB bận trung bình | Trung bình theo thời gian của số ô đang được dùng, trên tổng số 2 ô |
| CPU trung bình | Phần trăm thời gian dùng một vCPU trong cửa sổ; không phải mức cực đại |

Độ trễ nói trên bao gồm thời gian chờ bên trong ứng dụng và thao tác cơ sở dữ liệu. Nó **không** đại diện thời gian từ thiết bị người dùng qua mạng đến màn hình, cũng không đại diện thời gian hoàn tất tác vụ nền sau phản hồi. Với công cụ dòng lệnh, ranh giới tương ứng có thể là từ nhận đầu vào đến khi ghi xong đầu ra, nhưng không được đổi ranh giới giữa hai bản dựng.

Các công thức tĩnh dùng trong bài:

```text
Kiểm tra bảo toàn số lượng: N = S + E + U
Tốc độ đầu vào trung bình = N / T
Thông lượng hoàn tất = (S + E) / T
Thông lượng hữu ích = S / T
Tỉ lệ thất bại đã biết trên đầu vào = E / N × 100%
Tỉ lệ chưa hoàn tất = U / N × 100%
Tỉ lệ thành công trong cửa sổ = S / N × 100%
Mức sử dụng ô DB trung bình = ô DB bận trung bình / 2 × 100%
```

“Thông lượng” cần đi kèm nhãn **hoàn tất** hoặc **hữu ích**. Nếu chỉ viết “10 yêu cầu/giây” mà không nêu đây là đầu vào hay đầu ra, người đọc chưa biết ứng dụng đã làm được gì.

U không được tự động đổi thành thành công hoặc lỗi. Đây là quan sát chưa đầy đủ ở mốc cắt. Bài không có đầu vào tồn từ trước, không hủy công việc và không thử lại, vì vậy có thể dùng đẳng thức bảo toàn trên. Không áp dụng máy móc đẳng thức đó cho báo cáo có phạm vi đếm khác.

## 3. Đọc phân phối độ trễ thay vì chỉ nhìn trung bình

### 3.1. Bảng L: ví dụ hữu hạn để tự tính

Đây là 20 giá trị độ trễ thành công, tính bằng mili giây, đã sắp tăng dần:

| Vị trí | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Độ trễ (ms) | 80 | 85 | 90 | 95 | 100 | 105 | 110 | 115 | 120 | 125 |

| Vị trí | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Độ trễ (ms) | 130 | 135 | 140 | 145 | 150 | 160 | 180 | 210 | 300 | 700 |

Quy ước duy nhất cho bài này là **nearest-rank**: với n giá trị đã sắp xếp, phân vị p lấy phần tử thứ `ceil(p × n)`, đánh số từ 1. Hàm `ceil` ở đây chỉ có nghĩa làm tròn lên đến số nguyên, không phải yêu cầu chạy mã.

- p50: vị trí `ceil(0,50 × 20) = 10`, nên bằng **125 ms**.
- p95: vị trí `ceil(0,95 × 20) = 19`, nên bằng **300 ms**.
- p99: vị trí `ceil(0,99 × 20) = 20`, nên bằng **700 ms**.
- Tổng độ trễ là 3.275 ms; trung bình là `3.275 / 20 = 163,75 ms`.

Trung bình 163,75 ms không cho biết trực tiếp rằng có một quan sát 700 ms. Trong chính mẫu này, p95 = 300 ms nghĩa là ít nhất 95% giá trị không lớn hơn 300 ms theo quy ước đã chọn. Nó không bảo đảm 95% người dùng tương lai luôn được phục vụ dưới mức đó.

Với 20 giá trị, p99 trùng giá trị lớn nhất. Một quan sát có thể thay đổi kết quả đáng kể. Không dùng mẫu minh họa này để tuyên bố p99 ổn định của một dịch vụ. p50 nearest-rank ở mẫu chẵn cũng không nhất thiết bằng trung vị lấy trung bình hai phần tử giữa; hai quy ước không được trộn lẫn.

### 3.2. Những cách tổng hợp sai cần tránh

Các p95/p99 trong bảng F là **số tổng hợp đã cho**, tính trên các yêu cầu thành công của từng dòng theo cùng quy ước. Bảng không cung cấp toàn bộ giá trị gốc của F, nên không thể tái tính hoặc ghép phân phối từ các p95 đó.

Không lấy trung bình p95 của nhiều dòng rồi gọi kết quả là p95 chung. Tài liệu Prometheus giải thích rằng các phân vị tính sẵn không thể gộp như số đếm; histogram lưu phân bố theo nhóm có cách tổng hợp khác. Bài này không cài đặt hay truy vấn hệ thống quan sát đó. [Nguồn: Prometheus, Histograms and summaries](https://prometheus.io/docs/practices/histograms/).

Tương tự, không lấy trung bình đơn giản hai thông lượng nếu thời lượng hai cửa sổ khác nhau. Với dữ liệu đếm phù hợp, thông lượng gộp được tính bằng tổng số công việc chia tổng thời gian. Ở F, mọi cửa sổ đều 20 giây nên việc cộng số đếm và thời lượng đặc biệt rõ ràng.

## 4. Bảng F: kết quả cố định tại cùng công việc W

Các số độ trễ sau chỉ mô tả S, tức yêu cầu hoàn tất thành công trước mốc cắt. Số E và U vẫn phải xuất hiện trong quyết định nghiệm thu để tránh chọn lọc những yêu cầu nhanh đã xong.

| Dòng | N | S | E | U | p50 thành công (ms) | p95 thành công (ms) | p99 thành công (ms) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | 200 | 190 | 4 | 6 | 180 | 420 | 760 |
| A2 | 200 | 188 | 4 | 8 | 185 | 450 | 800 |
| A3 | 200 | 189 | 4 | 7 | 182 | 440 | 780 |
| B1 | 200 | 200 | 0 | 0 | 125 | 240 | 420 |
| B2 | 200 | 200 | 0 | 0 | 128 | 250 | 430 |
| B3 | 200 | 200 | 0 | 0 | 126 | 245 | 425 |

Các dòng mang cùng số thứ tự là cặp đối chiếu theo cùng bản sao dữ liệu và lịch W. Không hiểu chúng là yêu cầu chạy lại phép đo.

Bảng tài nguyên thuộc **chính sáu cửa sổ F**:

| Dòng | CPU trung bình (%) | Ô DB bận trung bình / 2 | Q đầu | Q cuối | Đang xử lý cuối |
| --- | --- | --- | --- | --- | --- |
| A1 | 62 | 1,84 / 2 | 0 | 4 | 2 |
| A2 | 64 | 1,90 / 2 | 0 | 6 | 2 |
| A3 | 63 | 1,88 / 2 | 0 | 5 | 2 |
| B1 | 55 | 1,28 / 2 | 0 | 0 | 0 |
| B2 | 56 | 1,32 / 2 | 0 | 0 | 0 |
| B3 | 55 | 1,30 / 2 | 0 | 0 | 0 |

Trong dữ liệu giả lập này, mọi U đều được phân loại hết thành Q cuối và số đang xử lý cuối. Chẳng hạn A1 có `6 = 4 + 2`. Thời gian hoàn tất cuối cùng của những công việc U không có trong F. Độ trễ lỗi cũng chưa được cung cấp, nên không báo cáo phân vị lỗi hay độ trễ chung của toàn bộ N.

### 4.1. Đọc một dòng trước khi so sánh

Với A1:

- Kiểm tra số lượng: `190 + 4 + 6 = 200`.
- Đầu vào trung bình: `200 / 20 = 10 yêu cầu/giây`.
- Thông lượng hoàn tất: `(190 + 4) / 20 = 9,70 yêu cầu/giây`.
- Thông lượng hữu ích: `190 / 20 = 9,50 yêu cầu/giây`.
- Thất bại đã biết trên đầu vào: `4 / 200 = 2%`.
- Chưa hoàn tất: `6 / 200 = 3%`.
- Thành công trong cửa sổ: `190 / 200 = 95%`.
- Mức sử dụng ô DB trung bình: `1,84 / 2 = 92%`.

Nếu tính lỗi trên số đã hoàn tất thì A1 có `4 / 194 ≈ 2,06%`. Đây là một chỉ số khác 2%, không phải lỗi làm tròn. Biên bản phải giữ nguyên mẫu số và tên chỉ số đã chọn. Tiêu chí trong bài dùng mẫu số N.

Với B1, đầu vào cũng là 10 yêu cầu/giây nhưng cả thông lượng hoàn tất lẫn hữu ích đều là 10 yêu cầu/giây. Vì vậy B1 không chỉ trả nhanh hơn trên phần đã thành công; nó còn có kết quả đầy đủ hơn trong cùng cửa sổ.

### 4.2. So sánh có hướng và có đơn vị

Chọn A làm mốc, mức giảm p95 của cặp A1/B1 là:

```text
Giảm tuyệt đối = 420 − 240 = 180 ms
Giảm tương đối = (420 − 240) / 420 × 100% ≈ 42,9%
```

Không chia cho 240 nếu phát biểu là “giảm so với A”. Cũng không đổi câu đó thành “nhanh gấp 42,9 lần”.

Tổng hợp **số đếm** trên ba cửa sổ của mỗi bản:

| Chỉ số gộp F | A | B |
| --- | --- | --- |
| Tổng thời gian cửa sổ | 60 s | 60 s |
| Tổng đầu vào | 600 | 600 |
| Thành công | 567 | 600 |
| Thất bại đã hoàn tất | 12 | 0 |
| Chưa hoàn tất ở các mốc cắt | 21 | 0 |
| Thông lượng hoàn tất | 579 / 60 = 9,65 yêu cầu/s | 600 / 60 = 10 yêu cầu/s |
| Thông lượng hữu ích | 567 / 60 = 9,45 yêu cầu/s | 600 / 60 = 10 yêu cầu/s |
| Tỉ lệ thành công trong cửa sổ | 94,5% | 100% |

Thông lượng hữu ích tăng `10 − 9,45 = 0,55 yêu cầu/s`, tương đương khoảng `0,55 / 9,45 × 100% = 5,82%`. Tỉ lệ thành công tăng **5,5 điểm phần trăm**, không phải 5,5% tương đối.

Đây là phép tổng hợp ba cửa sổ độc lập, không phải tốc độ của một phiên liên tục 60 giây. Ba quan sát cùng hướng giúp mô tả tính nhất quán trong đề, nhưng không đủ để khẳng định ý nghĩa thống kê hay độ tin cậy dài hạn.

## 5. Điểm bão hòa: nhận diện dấu hiệu, không suy ra công suất cực đại

Về khái niệm, điểm bão hòa là vùng điều kiện mà một tài nguyên hạn chế làm khả năng hoàn tất công việc không còn theo kịp nhu cầu. Nó thường đi cùng chờ đợi, độ trễ tăng hoặc công việc chưa hoàn tất. Mức sử dụng không đồng nghĩa trực tiếp với bão hòa; cần đọc nhiều chỉ số cùng phạm vi. Google SRE lưu ý rằng hiệu năng có thể suy giảm trước khi mức sử dụng đạt 100%. [Nguồn: Google SRE, Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/).

Trong F, các bằng chứng có thể đọc được là:

- A dùng trung bình 92%, 95%, 94% số ô DB, kèm Q cuối lần lượt 4, 6, 5.
- A có thông lượng hoàn tất thấp hơn đầu vào trong cả ba cửa sổ và có U khác 0.
- A có p95 thành công 420–450 ms, cao hơn B tại cùng W.
- B có mức sử dụng ô DB trung bình 64%, 66%, 65%, Q cuối bằng 0 và hoàn tất đủ 200 công việc ở từng cửa sổ.
- CPU trung bình của A chỉ 62–64%. Điều này không bác bỏ khả năng có chờ tài nguyên khác; CPU cũng chỉ là số trung bình trong đề.

Nhận xét phù hợp là: **“A có dấu hiệu phù hợp với áp lực bão hòa ở vùng kết nối DB trong các cửa sổ W đã cho; B không biểu hiện cùng mẫu dấu hiệu trong dữ liệu này.”**

Những điều **không** được viết:

| Kết luận quá mức | Vì sao chưa đủ chứng cứ |
| --- | --- |
| “Điểm bão hòa chính xác là 10 yêu cầu/giây” | Chỉ có một lịch W cố định; chưa có bằng chứng xác định ranh giới |
| “B chịu được tối đa một số yêu cầu/giây cụ thể” | F không cung cấp công suất cực đại |
| “CPU thấp nên hệ thống không bão hòa” | Có tài nguyên chờ khác; trung bình có thể che biến động |
| “Hai ô DB là nguyên nhân gốc đã được chứng minh” | Sự đi cùng giữa ô bận, Q và độ trễ chỉ hỗ trợ giả thuyết |
| “Tăng số ô DB chắc chắn sửa được A” | Không có dữ liệu về tác động lên DB, tính đúng đắn hay tài nguyên khác |
| “A có hàng đợi tăng liên tục qua A1, A2, A3” | Ba dòng là ba lần quan sát độc lập, không phải chuỗi thời gian |

Vì giới hạn bài học là phân tích tĩnh, không bổ sung một kế hoạch tăng đầu vào, tìm giới hạn hay cấu hình công cụ để xác định công suất. Trong biên bản, ô “điểm bão hòa định lượng” phải ghi **“chưa xác định từ dữ liệu được cấp”**. Đây là câu trả lời đúng, không phải phần bỏ sót.

## 6. Bộ nhớ: cùng công việc, cùng thời điểm lấy mốc, cùng loại số đo

### 6.1. Phân biệt các đại lượng

Trong bảng M:

- **RSS hiện tại** là phần bộ nhớ thường trú của một tiến trình theo định nghĩa của bộ dữ liệu giả lập, đã quy đổi sang MiB.
- **Bộ nhớ Python đang được theo dấu** là kích thước hiện tại của các khối cấp phát nằm trong phạm vi theo dấu, không phải toàn bộ RSS.
- **Đỉnh RSS đã cung cấp** là đỉnh quan sát riêng trong khoảng, không phải giá trị RSS hiện tại ở mốc cuối.

Tài liệu `tracemalloc` định nghĩa cặp current/peak cho các khối bộ nhớ được theo dấu. Phạm vi theo dấu không bao gồm các khối đã cấp phát trước khi bắt đầu theo dấu. Do đó không dùng số theo dấu thay cho toàn bộ bộ nhớ tiến trình. [Nguồn: Python 3.13, tracemalloc](https://docs.python.org/3.13/library/tracemalloc.html).

Một nhầm lẫn khác là coi `ru_maxrss` như RSS hiện tại. Tài liệu Python mô tả trường này là **maximum resident set size**; nó không phải một chuỗi mức hiện tại có thể lên xuống sau từng chu kỳ. Bài không yêu cầu gọi API này. [Nguồn: Python 3.13, resource](https://docs.python.org/3.13/library/resource.html).

Một MiB bằng 1.048.576 byte. Không trộn MiB với MB, không trộn một tiến trình với tổng của nhiều tiến trình. Cũng không trừ số bộ nhớ theo dấu khỏi RSS rồi đặt tên phần còn lại là “rò rỉ native”: hai phạm vi đo không cung cấp phép phân rã đơn giản như vậy.

### 6.2. Bảng M: chuỗi hữu hạn sau các chu kỳ giống nhau

Đây là bộ dữ liệu tổng hợp **đã đóng sẵn**. Mỗi bản có một tiến trình xuyên suốt chuỗi. Mốc 0 là sau khởi tạo theo cùng điều kiện; mỗi mốc tiếp theo cách 30 giây, gồm 20 giây của W và 10 giây không có đầu vào mới. Tại mọi mốc trong bảng, toàn bộ công việc của chu kỳ đã kết thúc, Q = 0 và số đang xử lý = 0. Phần mô tả này chỉ định nghĩa ý nghĩa bảng, không phải hướng dẫn thực thi chu kỳ.

| Mốc (s) | Chu kỳ W đã kết thúc | RSS A (MiB) | Theo dấu hiện tại A (MiB) | RSS B (MiB) | Theo dấu hiện tại B (MiB) |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | 72 | 16 | 70 | 15 |
| 30 | 1 | 78 | 20 | 73 | 16 |
| 60 | 2 | 84 | 24 | 74 | 16 |
| 90 | 3 | 90 | 28 | 74 | 16 |
| 120 | 4 | 96 | 32 | 74 | 16 |

Tóm tắt đỉnh RSS riêng của M trong khoảng 0–120 s, đã có sẵn trong đề: **A = 100 MiB; B = 79 MiB**. Các đỉnh này có thể xảy ra giữa các mốc nên không bằng cực đại của cột RSS hiện tại.

Trong F, U của A được chốt ở mốc 20 giây. Trong M, mốc bộ nhớ nằm sau phần nghỉ của chu kỳ riêng. Vì vậy không dùng Q = 0 của M để xóa U khỏi F, cũng không dùng U của F để giải thích tự động xu hướng M.

### 6.3. Phép tính xu hướng và cách diễn giải

Tiêu chí bộ nhớ của đề tách bước tăng đầu tiên khỏi đoạn sau. Từ mốc 30 đến 120 giây:

```text
A: ΔRSS = 96 − 78 = 18 MiB
   Tốc độ thay đổi theo hai đầu mốc = 18 / 90 = 0,20 MiB/s = 12 MiB/phút
   Δbộ nhớ theo dấu = 32 − 20 = 12 MiB

B: ΔRSS = 74 − 73 = 1 MiB
   Tốc độ thay đổi theo hai đầu mốc = 1 / 90 ≈ 0,0111 MiB/s ≈ 0,67 MiB/phút
   Δbộ nhớ theo dấu = 16 − 16 = 0 MiB
```

Đây là độ dốc nối hai đầu của một đoạn quan sát, không phải mô hình hồi quy hay dự báo. Trong toàn chuỗi, A tăng RSS đều qua bốn chu kỳ; B tăng ban đầu rồi ba mốc cuối cùng cùng ở 74 MiB. Các số hiện có gợi ý A giữ lại bộ nhớ qua các chu kỳ, còn B có đoạn bằng phẳng trong khoảng ngắn đã cho.

Tuy vậy:

- Bộ nhớ tăng không tự chứng minh có rò rỉ. Bộ nhớ đệm, dữ liệu giữ lại theo thiết kế hoặc cơ chế quản lý bộ nhớ có thể tạo mẫu tăng.
- RSS chưa giảm về mức khởi tạo không tự chứng minh đối tượng Python vẫn còn sống.
- Bộ nhớ theo dấu đứng yên không tự chứng minh mọi phần bộ nhớ của tiến trình đều đứng yên.
- Một đoạn bằng phẳng ngắn không chứng minh ứng dụng ổn định vô thời hạn.
- Không kéo dài độ dốc A để dự đoán một thời điểm cạn bộ nhớ; đề không cho mô hình hay hạn mức cần cho dự báo đó.

Cách viết đúng là “A không đạt tiêu chí xu hướng bộ nhớ của tình huống M” thay vì “đã xác nhận lỗi rò rỉ ở một hàm cụ thể”.

## 7. Tiêu chí nghiệm thu đã cố định cho tình huống

Các mức dưới đây là **quy ước học tập**, không phải chuẩn mặc định cho Python, ASGI hay mọi sản phẩm. Chúng được công bố trước khi đưa ra quyết định và áp dụng giống nhau cho A/B.

| Nhóm | Điều kiện đạt |
| --- | --- |
| Tính hợp lệ của phép so sánh | Điều kiện tại mục 1 giữ nguyên; số đếm từng dòng F bảo toàn |
| Đúng và đủ trong cửa sổ F | Mỗi dòng có S/N ≥ 99%, E/N ≤ 1%, U = 0 |
| Thông lượng hữu ích F | Mỗi dòng đạt ít nhất 9,9 yêu cầu/s |
| Độ trễ thành công F | Mỗi dòng p95 ≤ 300 ms và p99 ≤ 600 ms |
| Dấu hiệu tài nguyên F | Mỗi dòng Q cuối = 0 và mức sử dụng ô DB trung bình ≤ 85% |
| Mức đỉnh bộ nhớ M | Đỉnh RSS đã cung cấp ≤ 90 MiB |
| Xu hướng bộ nhớ M | Từ 30 đến 120 s: ΔRSS ≤ 2 MiB và độ dốc hai đầu ≤ 1 MiB/phút |

Quy tắc tổng hợp: **phải đạt mọi điều kiện bắt buộc**. Không lấy một chỉ số tốt bù cho điều kiện khác bị trượt. Số thiếu không tự coi là đạt; nếu dữ liệu bắt buộc thiếu thì ghi “chưa đủ chứng cứ”.

Các tiêu chí trên không đánh giá riêng độ trễ lỗi, độ trễ toàn bộ N, tính bền vững của dữ liệu sau sự cố hay thời gian hoàn tất tác vụ nền. Chúng cũng không thay thế kiểm thử chức năng, bảo mật, tính tương thích của bản đóng gói và thủ tục phát hành. Trong tình huống này, tính đúng của các kết quả được gắn nhãn S là dữ kiện đã cung cấp, không phải điều suy từ tốc độ.

### Kết quả đối chiếu

| Nhóm | A | B |
| --- | --- | --- |
| Bảo toàn số đếm | Đạt cả 3 dòng | Đạt cả 3 dòng |
| Đúng và đủ trong F | Không đạt: S/N thấp hơn 99%, E/N = 2%, U > 0 | Đạt: 100%, 0%, 0 ở cả 3 dòng |
| Thông lượng hữu ích | Không đạt: 9,50; 9,40; 9,45 yêu cầu/s | Đạt: 10 yêu cầu/s mỗi dòng |
| p95 và p99 | Không đạt ở cả 3 dòng | Đạt ở cả 3 dòng |
| Dấu hiệu tài nguyên | Không đạt: Q cuối > 0; ô DB dùng 92–95% | Đạt: Q cuối = 0; ô DB dùng 64–66% |
| Đỉnh RSS M | Không đạt: 100 MiB | Đạt: 79 MiB |
| Xu hướng RSS M | Không đạt: +18 MiB; 12 MiB/phút | Đạt: +1 MiB; khoảng 0,67 MiB/phút |
| Kết luận trong tình huống giấy | Không nghiệm thu | Đạt các tiêu chí được cấp |

CPU không có ngưỡng nghiệm thu riêng trong đề. Không tự thêm ngưỡng sau khi thấy kết quả, và không viết rằng mức CPU trung bình chứng minh không có đột biến ngắn.

## 8. Sản phẩm mẫu: biên bản nghiệm thu đầu-cuối

Một biên bản có thể ngắn mà vẫn kiểm tra được. Nó cần chỉ ra bản dựng, dữ liệu dùng, tiêu chí, phép tính tiêu biểu và giới hạn. Không ghi tên công cụ hay phiên bản đo chưa có trong đề.

**Đầu vào:** Nhóm sở hữu Sổ việc Nhỏ cần đối chiếu build-A và build-B. Nhóm chỉ có hồ sơ W gồm 200 yêu cầu trong cửa sổ 20 s, sáu dòng F, chuỗi M và tiêu chí ở mục 7. **Đầu ra:** Biên bản quyết định A/B, kèm bằng chứng và những điều chưa thể xác nhận. Người duyệt trước hết kiểm tra điều kiện mục 1 và bảo toàn số đếm, sau đó đối chiếu từng dòng F, tính đoạn RSS 30–120 s của M, rồi mới ký kết luận trên giấy.

Ví dụ biên bản hoàn chỉnh cho tình huống này:

> **Phạm vi:** Đối chiếu build-A và build-B của Sổ việc Nhỏ bằng bảng tổng hợp F và M đã cung cấp, trong điều kiện cố định ở mục 1. Không có thực thi trên dịch vụ thật.
>
> **Kết quả:** B đạt mọi tiêu chí học tập. Ở F, mỗi cửa sổ B hoàn tất đúng 200/200 yêu cầu trong 20 s, thông lượng hữu ích 10 yêu cầu/s, p95 240–250 ms, p99 420–430 ms, Q cuối bằng 0. A không đạt nhiều điều kiện; thông lượng hữu ích gộp của A là 567/60 = 9,45 yêu cầu/s, so với 10 của B.
>
> **Bộ nhớ:** Trong M, B có đỉnh RSS 79 MiB. Từ 30 đến 120 s, RSS tăng 1 MiB, tương đương khoảng 0,67 MiB/phút, đạt giới hạn đã định. A tăng 18 MiB trên cùng đoạn và không đạt.
>
> **Diễn giải:** Ô DB bận cao, Q cuối khác 0 và số chưa hoàn tất ở A phù hợp với áp lực bão hòa trong W. Đây chưa phải chứng minh nguyên nhân gốc. B không có cùng mẫu dấu hiệu trong bảng đã cho.
>
> **Giới hạn:** Chưa xác định điểm bão hòa định lượng hay công suất tối đa. Phân vị F chỉ áp dụng cho yêu cầu thành công đã hoàn tất. Không có chứng cứ về độ ổn định dài hạn, thời gian từ thiết bị người dùng hoặc các điều kiện khác W. Kết luận đạt của B không tự cho phép triển khai sản xuất.

Nếu chuyển kết quả sang hồ sơ phát hành của một đồ án, phải giữ ranh giới và giới hạn này. Không đổi “đạt trên dữ liệu tổng hợp” thành “đã đo và đạt trên môi trường triển khai”.

**Vì sao thiết kế biên bản như vậy?**

1. **Giữ cả S, E và U bên cạnh độ trễ:** p95 của phần thành công có thể đẹp dù còn việc chưa xong. Chẳng hạn A1 vẫn có 4 lỗi và 6 việc chưa hoàn tất; biên bản không để p95 thay thế kiểm tra đúng và đủ.
2. **Nghiệm thu F theo từng dòng, chỉ gộp số đếm để mô tả:** tiêu chí áp dụng cho mỗi cửa sổ nên một dòng không đạt không được che bởi dòng khác. Thông lượng gộp 567/60 có nghĩa rõ ràng, còn trung bình các p95 không tạo ra p95 chung.
3. **Tách M khỏi F và tách hiện tại khỏi đỉnh:** đỉnh 79 MiB và thay đổi +1 MiB của B trả lời hai điều kiện khác nhau. Việc các mốc M đều đã nghỉ giúp so sánh xu hướng công bằng, không cho phép xóa U của F.
4. **Đặt giới hạn ngay trong kết luận:** “đạt tiêu chí được cấp” khác với “đã sẵn sàng sản xuất”. Cách viết này ngăn người đọc suy ra công suất tối đa, nguyên nhân gốc hoặc độ ổn định dài hạn mà dữ liệu không có.

**Nhánh biên và ngoại lệ:** Nếu một giá trị bằng đúng ngưỡng đã cho, chẳng hạn p95 bằng 300 ms, riêng điều kiện `p95 ≤ 300 ms` vẫn đạt vì dấu so sánh có bao gồm bằng; các điều kiện khác vẫn phải xét độc lập. Nếu bản trích hồ sơ không chứa một giá trị bắt buộc như đỉnh RSS của B, phần bộ nhớ phải ghi “chưa đủ chứng cứ”, không lấy 74 MiB ở mốc cuối thay cho đỉnh. Đây là quy tắc xử lý hồ sơ thiếu, không thay đổi bảng M đầy đủ của bài; với bảng M đang có, B vẫn đạt như biên bản trên.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân hoặc hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Ghi “nhanh hơn” nhưng không nói chỉ số | Nhầm giảm thời gian với tăng tốc độ; người duyệt không biết mốc so sánh | Nêu rõ p95 thành công của A1/B1: giảm 180 ms, khoảng 42,9% so với A1 |
| Loại U khỏi báo cáo để p95 trông đẹp | Chọn riêng phần đã hoàn tất làm mất dấu công việc chậm chưa xong | Giữ U/N và điều kiện U = 0 bên cạnh phân vị thành công; A1 vẫn có U/N = 3% |
| Gọi mọi phản hồi hoàn tất là thành công | Cộng E vào S làm báo cáo phóng đại công việc đúng nghiệp vụ | Tách E khỏi S; A1 hoàn tất 9,70 yêu cầu/s nhưng thông lượng hữu ích chỉ 9,50 yêu cầu/s |
| Dùng mốc RSS khi A còn công việc, B đã nghỉ | Trạng thái khác nhau khiến phần bộ nhớ phục vụ công việc bị hiểu nhầm là giữ lại | Chỉ so mốc M có trạng thái kết thúc giống nhau; không ghép mốc cắt 20 s của F vào M |
| Gộp RSS hiện tại với giá trị đỉnh | Nhầm ảnh chụp tại mốc với cực đại trong khoảng, có thể bỏ sót điều kiện đỉnh | Ghi riêng RSS B ở mốc 120 s là 74 MiB và đỉnh RSS B trong M là 79 MiB |
| Nói B có “34% công suất dự phòng” vì ô DB dùng 66% | Đổi mức sử dụng một tài nguyên thành khả năng hoàn tất của toàn dịch vụ mà không có chứng cứ | Chỉ ghi B2 dùng trung bình 66% ô DB và Q cuối = 0 tại W; công suất tối đa chưa xác định |
| Đánh đồng ASGI hoặc async với hiệu năng cao | Suy ra kết quả từ tên kiến trúc, bỏ qua chờ DB và điều kiện nghiệm thu | Quyết định theo F/M và điều kiện cố định; cả A/B đều cùng một tiến trình ASGI |
| Xem kết quả tổng hợp giả lập là chứng cứ đã chạy thật | Mất nguồn gốc dữ liệu khiến kết luận vượt thẩm quyền của hồ sơ | Giữ nguyên nhãn dữ liệu tổng hợp và phạm vi nghiệm thu trên giấy; không ghi đã đo trên môi trường triển khai |

## Bài thực hành

Chỉ dùng L, F, M và tiêu chí đã cung cấp. Không tạo thêm quan sát hay thay số liệu cho dễ đạt. Mỗi bài độc lập, không cần đáp án bài trước; thứ tự đi từ phân biệt số đếm đến xử lý giới hạn rồi tổng hợp quyết định.

1. **Kiểm tra một cửa sổ.** Dữ kiện A2: N = 200, S = 188, E = 4, U = 8, T = 20 s. Kiểm tra N = S + E + U; trả về thông lượng hoàn tất, thông lượng hữu ích và tỉ lệ chưa hoàn tất, kèm đơn vị và mẫu số.
2. **Sửa nhầm đầu vào với đầu ra.** Với A1 có N = 200, S = 190, E = 4, U = 6 trong 20 s, một bạn viết: “A1 đạt 10 yêu cầu/giây vì có 200 yêu cầu trong 20 giây”. Viết lại thành một câu phân biệt đầu vào và hai tốc độ đầu ra thích hợp.
3. **So sánh phân vị và giới hạn gộp.** Dùng p95 A2 = 450 ms, B2 = 250 ms và ba p95 của B là 240, 250, 245 ms. Tính mức giảm A2/B2 theo ms và phần trăm so với A2; giải thích vì sao không gọi trung bình ba p95 đó là p95 gộp của B.
4. **Phân biệt dấu hiệu với kết luận vượt dữ liệu.** Dùng riêng sáu dòng F và bảng tài nguyên của chúng. Lập hai cột: ba dấu hiệu hỗ trợ nhận xét về áp lực bão hòa của A và một thông tin chưa thể xác định. Không đề xuất tạo thêm lưu lượng để điền cột còn thiếu.
5. **So mốc bộ nhớ đúng tiêu chí.** Dùng riêng M. Tính thay đổi RSS từ 0 đến 120 s của hai bản, rồi tính thay đổi và độ dốc hai đầu từ 30 đến 120 s. Trả về bảng hai bản với các đơn vị MiB, MiB/phút và giải thích vì sao tiêu chí dùng đoạn 30–120 s.
6. **Viết kết luận có giới hạn.** Với M của B: RSS tại 60, 90, 120 s đều bằng 74 MiB; bộ nhớ theo dấu tại ba mốc đều là 16 MiB. Viết hai câu: một câu mô tả đúng điều quan sát được và một câu nêu điều chưa thể chứng minh. Không khẳng định “không bao giờ rò rỉ”.
7. **Tổng hợp biên bản.** Dùng hồ sơ W, toàn bộ F/M và tiêu chí mục 7. Viết biên bản tối đa 200 từ, có quyết định A/B, hai phép tính và ít nhất hai giới hạn chứng cứ. Không đưa ra hành động tạo tải hoặc tìm công suất.

<details>
<summary>Đáp án gợi ý cho 7 bài thực hành</summary>

1. A2: `188 + 4 + 8 = 200`; thông lượng hoàn tất `192/20 = 9,60 yêu cầu/s`; hữu ích `188/20 = 9,40 yêu cầu/s`; chưa hoàn tất `8/200 × 100% = 4%`. E được tính vào hoàn tất nhưng không vào hữu ích, còn U chưa có kết quả cuối ở mốc cắt.
2. “A1 nhận trung bình 10 yêu cầu/s, hoàn tất 9,70 yêu cầu/s và hoàn tất đúng 9,50 yêu cầu/s trong cửa sổ 20 s.” Hai số đầu ra dùng lần lượt S + E và S nên không thể thay bằng tốc độ đầu vào khi U khác 0.
3. p95 giảm `450 − 250 = 200 ms`, tương đương `200/450 × 100% ≈ 44,4%`. Trung bình ba p95 của B là 245 ms nhưng không phải p95 gộp: các giá trị phân vị đã rút gọn không chứa phân phối gốc để tìm lại vị trí 95% của toàn bộ quan sát.
4. Cột bằng chứng có thể ghi: ô DB dùng trung bình 92–95%; Q cuối 4–6; thông lượng hoàn tất thấp hơn đầu vào trong cả ba cửa sổ. Cột chưa biết ghi “điểm bão hòa định lượng chưa xác định”. Những dấu hiệu cùng xuất hiện hỗ trợ giả thuyết chờ tài nguyên, không chứng minh nguyên nhân gốc hay công suất tối đa.
5. Bảng tính:

   | Bản | ΔRSS 0–120 s | ΔRSS 30–120 s | Độ dốc 30–120 s |
   | --- | --- | --- | --- |
   | A | 96 − 72 = 24 MiB | 96 − 78 = 18 MiB | 18 / 90 × 60 = 12 MiB/phút |
   | B | 74 − 70 = 4 MiB | 74 − 73 = 1 MiB | 1 / 90 × 60 ≈ 0,67 MiB/phút |

   Đoạn 30–120 s tách bước tăng đầu tiên theo quy ước đề; nó không xóa bước tăng đó khỏi báo cáo tổng thể. Theo tiêu chí ΔRSS ≤ 2 MiB và độ dốc ≤ 1 MiB/phút, riêng xu hướng này của B đạt, A không đạt. Đây là độ dốc hai đầu, không phải dự báo.
6. “Trong M, RSS của B bằng 74 MiB và bộ nhớ theo dấu bằng 16 MiB ở ba mốc cuối. Đoạn quan sát ngắn này chưa chứng minh ổn định dài hạn hoặc không có rò rỉ.” Phải giữ cả khoảng quan sát và phạm vi đo vì một chuỗi bằng phẳng hữu hạn không chứng minh tính chất vô thời hạn.
7. Một biên bản đáp ứng yêu cầu có thể viết:

   > Phạm vi: đối chiếu build-A/B của Sổ việc Nhỏ bằng dữ liệu tổng hợp F/M đã cấp, cùng W, không thực thi trên hệ thống thật. B đạt mọi tiêu chí học tập, A không đạt. Trong F, A có thông lượng hữu ích gộp 567/60 = 9,45 yêu cầu/s, B đạt 600/60 = 10 yêu cầu/s; A còn lỗi và việc chưa hoàn tất. p95/p99 thành công của B đạt ngưỡng ở cả ba dòng. Trong M, B có đỉnh 79 MiB; RSS 30–120 s tăng 74 − 73 = 1 MiB, độ dốc 1/90 × 60 ≈ 0,67 MiB/phút, đều đạt. A có đỉnh 100 MiB và xu hướng +18 MiB nên không đạt. Ô DB bận cao và Q cuối khác 0 của A chỉ hỗ trợ giả thuyết áp lực bão hòa. Chưa xác định điểm bão hòa định lượng hay công suất tối đa; phân vị F chỉ đại diện phần thành công đã hoàn tất. Kết luận không chứng minh ổn định dài hạn và không tự cho phép triển khai sản xuất.

   Mẫu này quyết định theo mọi nhóm tiêu chí đã cho, có phép tính kiểm tra được, giữ nhãn dữ liệu tổng hợp và không đổi phạm vi phân vị.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một phản hồi có trạng thái thành công nhưng nội dung sai không được xếp vào S của bài?
2. Với nearest-rank, tại sao p50 của L khác cách lấy trung bình hai phần tử giữa, còn p99 lại bằng giá trị lớn nhất?
3. Nếu A1 được báo cáo E/D thay vì E/N, tử số có đổi không và vì sao hai phần trăm khác nhau?
4. Vì sao CPU trung bình 62–64% không đủ để bác bỏ dấu hiệu chờ DB của A hoặc khẳng định không có đột biến CPU?
5. Bộ nhớ theo dấu hiện tại khác RSS và đỉnh RSS ở điểm nào? Có thể gọi RSS trừ bộ nhớ theo dấu là “rò rỉ native” không?
6. Nếu một điều kiện bắt buộc bị thiếu dữ liệu, vì sao không thể nghiệm thu chỉ vì các điều kiện còn lại đều đạt?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. S đòi hỏi cả trạng thái lẫn nội dung đúng theo đáp án giả lập. Một phản hồi hoàn tất sai nội dung thuộc E theo định nghĩa của đề; xếp vào S sẽ làm sai thông lượng hữu ích và tỉ lệ thành công.
2. Nearest-rank chọn phần tử thứ `ceil(p × n)`, không nội suy. Với n = 20, p50 lấy phần tử 10 là 125 ms, còn trung bình phần tử 10/11 là 127,5 ms; p99 lấy phần tử 20 là 700 ms. Kết quả khác do quy ước và cỡ mẫu, không phải phép tính nào cũng dùng cùng định nghĩa.
3. Tử số vẫn là E = 4 nhưng D = 194 còn N = 200. Vì vậy E/D ≈ 2,06% mô tả phần thất bại trong số đã hoàn tất, còn E/N = 2% mô tả thất bại đã biết trên đầu vào. Chúng trả lời hai câu hỏi khác nhau; tiêu chí của bài dùng E/N.
4. Công việc có thể chờ ô DB dù CPU chưa dùng hết; số trung bình CPU cũng không thể hiện mọi đỉnh ngắn. Trong F phải đọc thêm Q, U và mức dùng ô DB, chứ không dùng CPU làm điều kiện phủ quyết các chỉ số khác.
5. Bộ nhớ theo dấu chỉ bao gồm các khối thuộc phạm vi theo dấu; RSS là bộ nhớ thường trú của tiến trình theo bảng, còn đỉnh RSS là cực đại trong khoảng quan sát. Không gọi hiệu số là rò rỉ native vì hai phạm vi không cung cấp phép phân rã như vậy và cũng không cho biết phần nào bị giữ lại sai thiết kế.
6. Quy tắc yêu cầu mọi điều kiện bắt buộc đều có chứng cứ đạt. Khi thiếu một điều kiện, kết luận phải là “chưa đủ chứng cứ” cho phần đó, không tự điền 0 hay cho chỉ số tốt khác bù vào; thiếu dữ liệu cũng không tự chứng minh điều kiện đã trượt.

</details>

## Checklist nghiệm thu

- [ ] Ghi rõ đây là dữ liệu tổng hợp của Sổ việc Nhỏ, không phải kết quả thực thi trên hệ thống thật.
- [ ] Xác nhận hồ sơ W, ranh giới ứng dụng, trạng thái dữ liệu, lịch đầu vào và điều kiện A/B giống nhau theo mục 1.
- [ ] Kiểm tra N = S + E + U ở đủ sáu dòng F; không xóa U hoặc gán kết quả cuối cho U.
- [ ] Gắn nhãn đầu vào, thông lượng hoàn tất và thông lượng hữu ích riêng, kèm cửa sổ 20 s và đơn vị yêu cầu/s.
- [ ] Ghi rõ phân vị F chỉ tính trên thành công đã hoàn tất; không gọi trung bình p95 là phân vị gộp.
- [ ] Đối chiếu mọi ngưỡng F theo từng dòng và đúng mẫu số N; giữ nguyên dấu ≤, ≥ và điều kiện U = 0.
- [ ] Đọc Q, ô DB bận và CPU trong cùng cửa sổ; ghi điểm bão hòa định lượng là chưa xác định, không suy công suất dự phòng.
- [ ] Tách M khỏi F, ghi mốc M đã kết thúc công việc, giữ đơn vị MiB và không thay đỉnh RSS bằng RSS tại mốc cuối.
- [ ] Tính ΔRSS và độ dốc đúng đoạn 30–120 s; không dùng độ dốc ngắn để dự báo cạn bộ nhớ hay kết luận rò rỉ đã được chứng minh.
- [ ] Áp dụng quy tắc mọi điều kiện phải đạt; ghi “chưa đủ chứng cứ” khi thiếu số bắt buộc và không đổi tiêu chí sau khi thấy kết quả.
- [ ] Giữ giới hạn của kết luận trong biên bản; không biến nghiệm thu trên giấy thành xác nhận triển khai, không tạo lưu lượng hoặc tìm công suất để hoàn thành bài.

## Tóm tắt

Nghiệm thu hiệu năng là quyết định dựa trên một hợp đồng so sánh rõ ràng, không phải chọn con số đẹp nhất. Độ trễ cần đúng quần thể; thông lượng cần đúng loại công việc; dấu hiệu bão hòa cần đọc cùng chờ đợi và tài nguyên; bộ nhớ cần đúng phạm vi và đúng trạng thái lấy mốc. Với bảng cố định trong bài, B đạt tiêu chí đã cho, A không đạt. Điểm bão hòa chính xác và công suất cực đại vẫn chưa xác định, và không cần thăm dò thêm để hoàn thành bài phân tích này.

## Tài liệu tham khảo

Các nguồn chính thống dưới đây dùng để đối chiếu khái niệm, không phải yêu cầu cài đặt hoặc vận hành công cụ. L, F, M và các ngưỡng nghiệm thu là dữ kiện học tập của bài, không lấy từ các tài liệu này.

1. [Google SRE Book: Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/). Tra mục “The Four Golden Signals” để phân biệt độ trễ thành công/thất bại, nhu cầu, lỗi và bão hòa; mục về phần đuôi giải thích giới hạn của số trung bình.
2. [Prometheus: Histograms and summaries](https://prometheus.io/docs/practices/histograms/). Tra phần tổng quan về phân vị tính sẵn và histogram để đối chiếu vì sao không gộp phân vị bằng trung bình các p95.
3. [Python 3.13: tracemalloc](https://docs.python.org/3.13/library/tracemalloc.html). Tra định nghĩa current/peak của `get_traced_memory()` và phạm vi snapshot để phân biệt bộ nhớ theo dấu với toàn bộ tiến trình; không cần gọi API.
4. [Python 3.13: resource](https://docs.python.org/3.13/library/resource.html). Tra mô tả `ru_maxrss` trong `getrusage()` để xác nhận đây là maximum resident set size, không phải RSS hiện tại ở từng mốc.
