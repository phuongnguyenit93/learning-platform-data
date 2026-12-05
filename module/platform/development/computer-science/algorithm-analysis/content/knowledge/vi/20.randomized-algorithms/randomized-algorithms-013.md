# Hạt giống cố định, tái hiện kết quả và giới hạn của thử nghiệm ngẫu nhiên

Thuật toán ngẫu nhiên sử dụng các lựa chọn ngẫu nhiên để quyết định cách thực hiện. Trong chương trình thực tế, các lựa chọn này thường được tạo bởi bộ sinh số giả ngẫu nhiên (PRNG). PRNG bắt đầu từ một trạng thái ban đầu gọi là **hạt giống** (seed), sau đó sinh ra một chuỗi giá trị theo quy tắc xác định.

Khi cố định hạt giống và giữ nguyên thuật toán, bộ sinh số, thứ tự gọi và môi trường thực thi, ta có thể tái hiện cùng một chuỗi lựa chọn và cùng một lần chạy. Điều này rất hữu ích để tìm lỗi, so sánh hai phiên bản và lưu lại một thí nghiệm. Tuy nhiên, một lần chạy có thể tái hiện được không chứng minh rằng thuật toán có hiệu năng tốt trung bình, cũng không chứng minh rằng kết quả ngẫu nhiên là đại diện cho mọi trường hợp.

Bài học này giải thích mối quan hệ giữa hạt giống, trạng thái PRNG và khả năng tái hiện; phân biệt chạy lại để gỡ lỗi với lặp lại độc lập để thu thập bằng chứng thống kê; trình bày cách thiết kế thí nghiệm, đo độ bất định và báo cáo kết quả; đồng thời chỉ ra giới hạn của hạt giống cố định trong chương trình song song và hệ thống bảo mật.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích hạt giống khởi tạo trạng thái của PRNG như thế nào.
- Nêu điều kiện để tái hiện một lần chạy ngẫu nhiên.
- Phân biệt việc lặp lại cùng một seed với việc chạy nhiều thử nghiệm độc lập.
- Thiết kế quy trình ghi nhận seed, bộ sinh số và môi trường thực thi.
- Phân biệt khả năng tái hiện, tính hợp lệ thống kê và khả năng khái quát hóa.
- Tính trung bình mẫu, độ lệch chuẩn và khoảng tin cậy cơ bản.
- Nhận biết khi phân phối thời gian chạy có đuôi dài và trung bình dễ bị chi phối.
- Phân biệt thuật toán Monte Carlo với thuật toán Las Vegas.
- Giải thích cách khuếch đại xác suất thành công bằng các lần chạy độc lập.
- Quản lý luồng ngẫu nhiên trong chương trình song song.
- Nhận biết khi nào seed cố định hoặc công khai không phù hợp với yêu cầu bảo mật.

## 2. Hạt giống và bộ sinh số giả ngẫu nhiên

### 2.1. PRNG là một máy trạng thái xác định

Một PRNG duy trì trạng thái nội bộ \(s_t\). Mỗi lần được gọi, nó cập nhật trạng thái và trả về một giá trị:

\[
s_{t+1}=F(s_t),
\qquad
u_t=G(s_t).
\]

Trong đó:

- \(s_t\) là trạng thái tại bước \(t\).
- \(F\) là hàm chuyển trạng thái.
- \(G\) chuyển trạng thái thành giá trị đầu ra \(u_t\).
- \(s_0\) là trạng thái khởi tạo.

Hạt giống được dùng để tạo trạng thái ban đầu:

\[
s_0=I(\text{seed}),
\]

với \(I\) là quy tắc khởi tạo của bộ sinh số.

Sau khi seed đã được cố định, chuỗi đầu ra:

\[
u_1,u_2,\ldots,u_k
\]

được xác định bởi PRNG và số lần gọi. Vì vậy, PRNG không tạo ra ngẫu nhiên vật lý mới ở mỗi lần gọi; nó tính tiếp một chuỗi giả ngẫu nhiên từ trạng thái hiện tại.

### 2.2. Ví dụ về việc tái hiện

Giả sử một thuật toán chọn pivot bằng cách gọi PRNG để lấy một chỉ số trong đoạn hiện tại.

Nếu lần chạy thứ nhất bắt đầu bằng seed 20261205, nó có thể sinh ra các chỉ số:

    7, 2, 5, 1, 4, ...

Khi chạy lại với cùng:

- Thuật toán.
- Phiên bản PRNG.
- Seed.
- Đầu vào.
- Thứ tự gọi PRNG.

ta nhận lại cùng chuỗi chỉ số và thường nhận lại cùng đường thực thi.

Nếu đổi seed, chuỗi chỉ số thường thay đổi. Nếu đổi thứ tự gọi PRNG, ngay cả khi seed không đổi, giá trị được dùng tại từng quyết định cũng có thể thay đổi.

### 2.3. Seed không phải toàn bộ trạng thái

Seed thường chỉ khởi tạo PRNG. Trong một lần chạy dài, trạng thái đã tiến triển qua nhiều bước. Nếu chương trình cần tiếp tục từ giữa lần chạy, chỉ lưu seed ban đầu có thể không đủ.

Để tiếp tục chính xác từ một điểm dừng, có thể cần lưu:

- Trạng thái hiện tại của PRNG.
- Vị trí hoặc bộ đếm trong luồng ngẫu nhiên.
- Trạng thái của thuật toán.
- Hàng đợi công việc hoặc trạng thái các luồng xử lý.
- Các thông tin đầu vào và cấu hình liên quan.

Đây là khác biệt giữa **khởi chạy lại từ đầu** và **khôi phục một lần chạy đang dở**.

### 2.4. PRNG tốt cần có những đặc tính nào?

Một PRNG dùng cho mô phỏng và thuật toán thường được đánh giá theo:

- **Tính xác định:** cùng trạng thái tạo cùng chuỗi.
- **Chu kỳ đủ dài:** chuỗi không lặp lại quá sớm trong phạm vi sử dụng.
- **Phân phối đầu ra:** các giá trị có phân phối phù hợp với yêu cầu.
- **Tương quan:** các phần của chuỗi không có cấu trúc tương quan gây sai lệch cho phép đo.
- **Hiệu năng:** chi phí sinh số không lấn át thuật toán đang đo.
- **Khả năng tái hiện:** thuật toán và trạng thái có thể được lưu để chạy lại.

PRNG không tự động bảo đảm các đặc tính này chỉ vì nó có seed. Chất lượng phụ thuộc thiết kế bộ sinh, cách khởi tạo và cách sử dụng.

## 3. Seed cố định giúp tái hiện điều gì?

### 3.1. Tái hiện một đường thực thi

Một lần chạy thuật toán ngẫu nhiên có thể được mô hình hóa bằng:

\[
C(A,x,r),
\]

trong đó \(x\) là đầu vào, \(r\) là chuỗi ngẫu nhiên mà thuật toán sử dụng và \(C\) là chi phí.

Nếu PRNG và seed xác định \(r\), ta có thể viết:

\[
C(A,x,\operatorname{PRNG}(\text{seed})).
\]

Với cùng \(x\) và seed, một lần chạy có thể được tái hiện. Điều này giúp:

- Tái tạo lỗi chỉ xuất hiện ở một lựa chọn pivot hiếm.
- Kiểm tra một nhánh xử lý ngẫu nhiên cụ thể.
- So sánh kết quả trước và sau khi sửa mã.
- Lưu lại một tình huống khó trong bộ kiểm thử hồi quy.
- Cho phép người khác điều tra cùng một ví dụ.

### 3.2. Điều kiện để kết quả thực sự giống nhau

Cùng seed là điều kiện hữu ích, nhưng không phải lúc nào cũng đủ để có đầu ra giống từng bit.

Khả năng tái hiện còn phụ thuộc vào:

1. **Đầu vào:** dữ liệu phải giống nhau, gồm cả thứ tự và cách mã hóa.
2. **PRNG:** thuật toán sinh số và phiên bản phải giống nhau.
3. **Phân phối:** cách chuyển số nguyên ngẫu nhiên thành số thực, chỉ số hoặc lựa chọn có trọng số phải giống nhau.
4. **Thứ tự gọi:** các nhánh điều kiện có thể làm chương trình gọi PRNG số lần khác nhau.
5. **Song song:** lịch thực thi và thứ tự tiêu thụ số ngẫu nhiên có thể thay đổi.
6. **Môi trường:** phiên bản thư viện, trình biên dịch, phần cứng và phép toán số thực có thể ảnh hưởng kết quả.
7. **Trạng thái bên ngoài:** thời gian, luồng dữ liệu, hệ thống tệp hoặc dịch vụ mạng có thể đưa thêm tính không xác định.

Vì vậy, khi một kết quả không tái hiện được, không nên chỉ kiểm tra seed. Cần kiểm tra toàn bộ điều kiện làm cho đường thực thi trở nên xác định.

### 3.3. Tái hiện đầu ra và tái hiện hiệu năng là hai việc khác nhau

Một chương trình có thể tạo ra cùng đầu ra nhưng thời gian chạy khác nhau do:

- Tải hệ thống khác nhau.
- Bộ nhớ đệm đã nóng hoặc còn lạnh.
- Tranh chấp CPU hoặc I/O.
- Lịch lập lịch của hệ điều hành.
- Tác động của trình thu gom bộ nhớ.
- Tần số CPU thay đổi.

Seed chủ yếu giúp tái hiện các lựa chọn ngẫu nhiên. Nó không cố định mọi yếu tố ảnh hưởng đến thời gian thực tế.

## 4. Chạy lại cùng seed không tạo ra nhiều mẫu độc lập

Đây là một điểm rất quan trọng khi thực hiện thí nghiệm.

Giả sử chạy thuật toán mười lần với cùng đầu vào và cùng seed. Nếu chương trình hoàn toàn xác định dưới seed đó, cả mười lần sử dụng cùng chuỗi ngẫu nhiên. Ta chỉ quan sát lại một trường hợp ngẫu nhiên mười lần.

Các lần chạy có thể hữu ích để đo độ dao động của thời gian do hệ thống, nhưng chúng không cung cấp mười mẫu độc lập về hành vi ngẫu nhiên của thuật toán.

### 4.1. Hai mục đích khác nhau

| Mục đích | Cách chạy | Điều có thể kết luận |
|---|---|---|
| Gỡ lỗi một đường thực thi | Lặp lại cùng seed và đầu vào | Có thể tái hiện cùng quyết định ngẫu nhiên |
| Đo biến thiên do thuật toán | Dùng nhiều seed độc lập theo thiết kế | Có thể ước lượng phân phối chi phí theo seed |
| Đo nhiễu hệ thống | Lặp lại cùng cấu hình trong các thời điểm hoặc điều kiện khác nhau | Đánh giá dao động của môi trường |
| So sánh hai thuật toán | Dùng cùng tập đầu vào và thiết kế seed có kiểm soát | Có thể giảm nhiễu khi so sánh cặp |

Không nên dùng số lần chạy lặp lại cùng seed để tuyên bố đã thu thập nhiều mẫu độc lập về hành vi ngẫu nhiên của thuật toán.

### 4.2. Seed độc lập không chỉ là các số khác nhau

Hai seed khác nhau không tự động bảo đảm hai chuỗi đầu ra độc lập về mặt toán học. Chất lượng của việc tách luồng phụ thuộc vào PRNG và phương pháp khởi tạo.

Một thiết kế thí nghiệm tốt cần:

- Dùng bộ sinh được thiết kế cho mục đích đó.
- Tạo các seed hoặc luồng theo phương pháp được tài liệu hóa.
- Tránh tự tạo seed bằng quy tắc đơn giản nếu chưa biết đặc tính của PRNG.
- Không khởi tạo lại cùng một seed trong từng luồng xử lý nếu mục tiêu là tạo các chuỗi khác nhau.
- Kiểm tra thư viện có hỗ trợ tách luồng hoặc bộ đếm độc lập hay không.

### 4.3. Khi nào nên dùng cùng seed?

Cùng seed rất hữu ích khi so sánh hai phiên bản thuật toán trên cùng các quyết định ngẫu nhiên.

Ví dụ, ta có phiên bản A và phiên bản B của một thuật toán chọn pivot. Chạy cả hai trên cùng đầu vào và cùng seed giúp giảm một phần biến thiên do các quyết định ngẫu nhiên khác nhau.

Đây là thiết kế so sánh cặp. Với mỗi seed \(i\), ghi lại:

\[
D_i=T_{A,i}-T_{B,i}.
\]

Sau đó phân tích trung bình của các chênh lệch:

\[
\overline D=\frac{1}{m}\sum_{i=1}^{m}D_i.
\]

Nếu hai kết quả trong một cặp có tương quan dương, phương pháp này thường giảm phương sai của chênh lệch so với việc ghép các lần chạy không liên quan. Tuy nhiên, lợi ích phụ thuộc cách hai thuật toán tiêu thụ số ngẫu nhiên; cùng seed không có nghĩa chúng thực hiện cùng các quyết định logic.

## 5. Thiết kế một thí nghiệm ngẫu nhiên có thể tái hiện

Một thí nghiệm có giá trị cần vừa tái hiện được, vừa có thiết kế thống kê phù hợp.

### 5.1. Xác định câu hỏi trước khi chạy

Ví dụ:

- Thuật toán A có thời gian chạy trung bình thấp hơn B không?
- Số phép so sánh của thuật toán thay đổi bao nhiêu theo seed?
- Xác suất thuật toán vượt quá giới hạn thời gian là bao nhiêu?
- Thuật toán có giữ được chất lượng nghiệm khi tăng kích thước đầu vào không?

Câu hỏi xác định đại lượng cần đo. Nếu câu hỏi là thời gian chạy trung bình, chỉ ghi lại lần chạy nhanh nhất là không phù hợp.

### 5.2. Cố định các yếu tố cần kiểm soát

Để so sánh có ý nghĩa, cần ghi và kiểm soát:

- Tập đầu vào.
- Kích thước và cấu trúc đầu vào.
- Phiên bản mã nguồn.
- Cấu hình thuật toán.
- Bộ sinh số và cách khởi tạo.
- Số lần chạy.
- Cách đo thời gian.
- Môi trường phần cứng và phần mềm.
- Quy tắc loại bỏ lần chạy lỗi hoặc ngoại lệ.

Cần phân biệt yếu tố được cố định để so sánh và yếu tố được thay đổi để đo ảnh hưởng.

### 5.3. Tách thí nghiệm gỡ lỗi và thí nghiệm thống kê

Một quy trình thực tế thường có hai pha:

**Pha gỡ lỗi**

- Dùng một seed cố định.
- Tái hiện lỗi.
- Kiểm tra trạng thái và các quyết định.
- Sửa lỗi rồi chạy lại cùng seed.
- Lưu trường hợp đã gây lỗi thành kiểm thử hồi quy.

**Pha đo lường**

- Chọn trước số lần chạy và quy tắc lấy seed.
- Dùng nhiều seed hoặc luồng ngẫu nhiên phù hợp.
- Chạy trên tập đầu vào đại diện cho câu hỏi.
- Lưu kết quả từng lần chạy.
- Tính thống kê và độ bất định.
- Công bố cách tạo seed và điều kiện chạy.

Pha gỡ lỗi trả lời câu hỏi “vì sao lần chạy này thất bại?”. Pha đo lường trả lời câu hỏi “hành vi của thuật toán biến thiên ra sao trong mô hình đã chọn?”.

### 5.4. Không chọn seed sau khi đã xem kết quả

Giả sử người thực hiện chạy 100 seed rồi chỉ báo cáo seed cho thời gian tốt nhất. Kết quả này bị thiên lệch do chọn lọc.

Tương tự, nếu thử nhiều seed đến khi thuật toán cho nghiệm đẹp rồi chỉ giữ lại nghiệm đó, ta không còn ước lượng trung thực chất lượng của một lần chạy ngẫu nhiên thông thường.

Để hạn chế việc chọn lọc:

- Xác định quy tắc tạo hoặc lấy seed trước khi chạy.
- Lưu toàn bộ kết quả, kể cả kết quả kém.
- Không loại lần chạy chỉ vì nó chậm hoặc cho nghiệm xấu.
- Nếu phải loại dữ liệu do lỗi môi trường, nêu tiêu chí và số lần bị loại.
- Tách tập seed dùng điều chỉnh tham số khỏi tập seed dùng đánh giá cuối cùng.

### 5.5. Lưu seed và kết quả theo từng lần chạy

Một bảng kết quả nên có tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| run_id | Mã lần chạy |
| input_id | Định danh đầu vào |
| input_size | Kích thước đầu vào |
| seed | Seed đã dùng hoặc mã tham chiếu an toàn |
| rng_name | Tên bộ sinh số |
| rng_version | Phiên bản bộ sinh hoặc thư viện |
| algorithm_version | Phiên bản thuật toán |
| elapsed_time | Thời gian chạy |
| operation_count | Số thao tác nếu đo được |
| result_quality | Chất lượng nghiệm hoặc kết quả |
| success | Trạng thái thành công |
| environment | Môi trường thực thi |
| notes | Lỗi hoặc điều kiện đặc biệt |

Nếu seed chứa thông tin nhạy cảm trong một hệ thống bảo mật, không ghi seed bí mật trực tiếp vào báo cáo công khai. Có thể lưu tham chiếu đến bản ghi được bảo vệ hoặc cơ chế tái hiện có kiểm soát.

## 6. Thống kê kết quả của nhiều lần chạy

Gọi \(X_i\) là chi phí đo được ở lần chạy thứ \(i\), với \(i=1,\ldots,m\).

Nếu các lần chạy được thiết kế như những mẫu độc lập từ cùng một phân phối, trung bình mẫu là:

\[
\overline X=\frac{1}{m}\sum_{i=1}^{m}X_i.
\]

Trung bình mẫu là ước lượng tự nhiên cho kỳ vọng chi phí:

\[
E[X].
\]

Nhưng chỉ báo cáo trung bình là chưa đủ, đặc biệt khi phân phối chi phí có độ phân tán lớn.

### 6.1. Phương sai và độ lệch chuẩn mẫu

Phương sai mẫu:

\[
s^2=\frac{1}{m-1}\sum_{i=1}^{m}(X_i-\overline X)^2.
\]

Độ lệch chuẩn mẫu:

\[
s=\sqrt{s^2}.
\]

Độ lệch chuẩn cho biết mức độ phân tán của các lần chạy quanh trung bình. Hai thuật toán có cùng trung bình nhưng độ lệch chuẩn khác nhau có thể tạo trải nghiệm vận hành rất khác nhau.

### 6.2. Sai số chuẩn của trung bình

Nếu các mẫu độc lập và có phương sai hữu hạn, sai số chuẩn ước lượng của trung bình là:

\[
SE(\overline X)=\frac{s}{\sqrt m}.
\]

Khi số mẫu tăng, sai số chuẩn thường giảm theo \(1/\sqrt m\). Muốn giảm sai số chuẩn xuống một nửa, thường cần khoảng bốn lần số mẫu, nếu các điều kiện khác giữ nguyên.

Tăng số lần chạy không sửa được một thiết kế sai. Nếu mọi lần chạy đều dùng cùng seed và cùng trạng thái, ta không có thêm thông tin về biến thiên theo seed.

### 6.3. Khoảng tin cậy cho trung bình

Khi các giả định phù hợp, một khoảng tin cậy gần đúng mức \(1-\alpha\) cho kỳ vọng có dạng:

\[
\overline X
\pm
t_{m-1,1-\alpha/2}\frac{s}{\sqrt m}.
\]

Trong đó \(t\) là phân vị của phân phối Student với \(m-1\) bậc tự do.

Cần lưu ý:

- Khoảng tin cậy mô tả độ bất định của ước lượng trung bình theo mô hình lấy mẫu.
- Nó không nói rằng từng lần chạy nằm trong khoảng đó.
- Nó không khắc phục việc seed được chọn thiên lệch.
- Nếu phân phối có đuôi rất dài hoặc mẫu nhỏ, xấp xỉ có thể kém.
- Nếu các lần chạy phụ thuộc, công thức sai số chuẩn thông thường có thể không hợp lệ.

### 6.4. Khi chi phí có giới hạn

Nếu đại lượng đo được luôn nằm trong đoạn \([a,b]\), bất đẳng thức Hoeffding cho các mẫu độc lập cho biết:

\[
P(|\overline X-E[X]|\ge\varepsilon)
\le
2\exp\left(
-\frac{2m\varepsilon^2}{(b-a)^2}
\right).
\]

Muốn xác suất sai lệch vượt quá \(\varepsilon\) không lớn hơn \(\delta\), một điều kiện đủ là:

\[
m\ge
\frac{(b-a)^2}{2\varepsilon^2}
\ln\frac{2}{\delta}.
\]

Công thức này hữu ích để hiểu mối quan hệ giữa số lần chạy, độ chính xác và mức tin cậy. Nó đòi hỏi giới hạn \([a,b]\) có cơ sở và các mẫu độc lập. Không nên áp dụng máy móc cho thời gian chạy không bị chặn hoặc phân phối có đuôi dài.

## 7. Không chỉ nhìn vào trung bình

Thời gian chạy của thuật toán ngẫu nhiên có thể lệch mạnh. Một số ít lần chạy rất chậm có thể làm trung bình tăng đáng kể.

Nên xem xét thêm:

- **Trung vị:** giá trị ở giữa khi sắp xếp các lần chạy.
- **Phân vị 90%, 95%, 99%:** mô tả các lần chạy chậm ở phần đuôi.
- **Độ lệch chuẩn:** mức phân tán quanh trung bình.
- **Tỷ lệ vượt ngưỡng:** xác suất thực nghiệm thời gian vượt giới hạn.
- **Tỷ lệ thành công:** số lần đạt điều kiện đúng hoặc chất lượng chia cho tổng số lần.
- **Phân phối chất lượng nghiệm:** quan trọng với thuật toán tối ưu ngẫu nhiên.

Ví dụ, hai thuật toán có thời gian trung bình lần lượt là 1 giây và 1,1 giây. Nếu thuật toán thứ hai có phân vị 99% chỉ 1,3 giây còn thuật toán thứ nhất thường xuyên vượt 10 giây, trung bình đơn lẻ không thể hiện đầy đủ rủi ro vận hành.

### 7.1. Đuôi dài và giới hạn của số mẫu nhỏ

Với phân phối có đuôi dài, một mẫu nhỏ có thể không chứa lần chạy cực chậm. Khi đó trung bình mẫu có thể đánh giá thấp rủi ro.

Nên:

- Tăng số lần chạy nếu cần ước lượng phần đuôi.
- Báo cáo phân vị cùng số mẫu.
- Ghi rõ timeout và cách xử lý lần chạy bị timeout.
- Không thay timeout bằng một giá trị tùy ý mà không giải thích.
- Dùng phương pháp thống kê phù hợp với phân phối và mục tiêu đo lường.

Nếu nhiều lần chạy bị dừng ở giới hạn thời gian, dữ liệu thời gian bị kiểm duyệt ở ngưỡng đó. Không thể xem tất cả chúng như những lần chạy hoàn tất đúng tại ngưỡng.

## 8. Thuật toán Monte Carlo và Las Vegas

Seed cố định đặc biệt hữu ích khi phân tích hai loại thuật toán ngẫu nhiên.

### 8.1. Thuật toán Monte Carlo

Thuật toán Monte Carlo có thời gian chạy được giới hạn theo mô hình, nhưng có thể trả về kết quả sai với xác suất nhỏ.

Ví dụ, một thuật toán kiểm tra tính chất có thể trả lời đúng với xác suất ít nhất \(1-\varepsilon\), với mọi đầu vào hợp lệ theo giả định của nó.

Đối với một seed cụ thể, thuật toán có thể:

- Trả lời đúng.
- Trả lời sai trong giới hạn xác suất cho phép.

Chạy lại cùng seed thường tái hiện cùng kết quả sai hoặc đúng. Điều đó hữu ích để gỡ lỗi, nhưng không làm giảm xác suất lỗi thống kê.

### 8.2. Thuật toán Las Vegas

Thuật toán Las Vegas luôn trả về kết quả đúng, nhưng thời gian chạy có thể ngẫu nhiên.

Ví dụ, một cấu trúc dữ liệu hoặc thuật toán tìm kiếm có thể dùng lựa chọn ngẫu nhiên để quyết định số bước, nhưng vẫn kiểm tra điều kiện trước khi trả kết quả.

Với seed cố định, ta có một thời gian chạy cụ thể. Nhiều seed khác nhau cho phép ước lượng kỳ vọng và phần đuôi của thời gian chạy.

### 8.3. So sánh

| Đặc điểm | Monte Carlo | Las Vegas |
|---|---|---|
| Tính đúng đắn | Có xác suất sai bị chặn | Luôn đúng |
| Chi phí | Thường có cận thời gian rõ theo mô hình | Thời gian có thể ngẫu nhiên |
| Seed cố định | Tái hiện kết quả đúng hoặc sai | Tái hiện đường chạy và thời gian |
| Đại lượng cần đánh giá | Xác suất lỗi, chi phí | Kỳ vọng và phân phối thời gian |
| Cách cải thiện | Khuếch đại xác suất đúng | Cải thiện phân phối thời gian |

Một thuật toán thực tế có thể kết hợp hai kiểu đặc tính. Khi mô tả, hãy nêu rõ điều gì được bảo đảm và điều gì là ngẫu nhiên.

## 9. Khuếch đại xác suất thành công

Nếu một thuật toán Monte Carlo có xác suất thành công ít nhất \(1-\varepsilon\), ta có thể chạy nhiều lần độc lập và kết hợp kết quả để giảm xác suất sai.

Giả sử mỗi lần chạy có xác suất sai không quá \(\varepsilon<1/2\), các lần chạy độc lập và kết quả có thể bỏ phiếu đa số. Khi đó, xác suất đa số sai giảm nhanh theo số lần lặp.

Một dạng cận Chernoff cho thấy:

\[
P(\text{đa số sai})
\le
\exp\left(-2k(1/2-\varepsilon)^2\right),
\]

với \(k\) là số lần chạy độc lập, trong mô hình các lần chạy có xác suất sai không quá \(\varepsilon\).

Điều kiện độc lập rất quan trọng. Chạy lại cùng seed không tạo ra các lần thử độc lập. Nếu mọi lần chạy lặp cùng một chuỗi giả ngẫu nhiên, lỗi của lần chạy đầu có thể lặp lại y hệt.

### 9.1. Kết hợp kết quả cần phù hợp với bài toán

Bỏ phiếu đa số phù hợp khi các lần chạy trả về cùng một đáp án rời rạc. Với thuật toán tối ưu, có thể giữ nghiệm tốt nhất theo hàm mục tiêu nếu biết cách đánh giá nghiệm. Với thuật toán lấy mẫu, có thể gộp mẫu hoặc ước lượng theo công thức thích hợp.

Không nên lặp lại thuật toán một cách máy móc. Phải xác định:

- Kết quả nào được xem là thành công.
- Các lần chạy có độc lập không.
- Quy tắc kết hợp đầu ra.
- Chi phí tăng thêm.
- Xác suất lỗi sau khi khuếch đại.

## 10. Seed trong kiểm thử và gỡ lỗi

### 10.1. Ghi seed khi phát hiện lỗi

Khi một kiểm thử ngẫu nhiên thất bại, báo cáo lỗi nên ghi:

- Seed.
- Đầu vào hoặc cách tạo đầu vào.
- Phiên bản PRNG.
- Phiên bản thuật toán.
- Cấu hình.
- Trạng thái hoặc bước xảy ra lỗi nếu có.
- Kết quả mong đợi và kết quả thực tế.

Một kiểm thử có thể in seed khi thất bại để người phát triển tái hiện.

Ví dụ mã giả:

    seed = choose_seed()
    rng = RandomGenerator(seed)
    result = run_algorithm(input, rng)

    if not check(result):
        print("FAILED_SEED =", seed)
        save_input(input)
        save_algorithm_version()

Khi tái hiện lỗi, dùng lại seed và đầu vào đã lưu. Nếu chương trình thay đổi cách tiêu thụ số ngẫu nhiên, cùng seed có thể không còn tái hiện đúng lỗi cũ; khi đó cần lưu thêm trạng thái hoặc dữ liệu trung gian.

### 10.2. Bộ kiểm thử hồi quy có seed cố định

Sau khi tìm được lỗi, nên chuyển trường hợp đó thành kiểm thử hồi quy.

Một bộ kiểm thử tốt có thể gồm:

- Một số seed cố định đại diện cho các trường hợp đã biết.
- Các đầu vào biên.
- Các đầu vào ngẫu nhiên được lưu trực tiếp.
- Các bất biến cần kiểm tra.
- Một nhóm seed mới được tạo trong mỗi lần chạy kiểm thử mở rộng.

Seed cố định giúp lỗi đã biết không biến mất khỏi bộ kiểm thử. Seed mới giúp tiếp tục khám phá các trường hợp chưa biết.

### 10.3. Tránh phụ thuộc vào một seed duy nhất

Nếu mọi kiểm thử chỉ dùng một seed, chương trình có thể vô tình hoạt động tốt trên đúng chuỗi đó nhưng thất bại với chuỗi khác.

Nên kết hợp:

1. Kiểm thử xác định với seed cố định.
2. Kiểm thử ngẫu nhiên với nhiều seed.
3. Kiểm thử các đầu vào biên và trường hợp xấu.
4. Lưu lại mọi trường hợp thất bại để tái hiện.

## 11. Seed và đo hiệu năng

### 11.1. Phân biệt thời gian thuật toán với thời gian sinh số

Nếu thuật toán gọi PRNG rất thường xuyên, chi phí sinh số có thể chiếm phần đáng kể trong thời gian chạy.

Có hai câu hỏi khác nhau:

- Thuật toán có bao nhiêu phép toán cốt lõi nếu coi việc lấy số ngẫu nhiên là một thao tác trừu tượng?
- Chương trình thực tế mất bao lâu khi sử dụng PRNG cụ thể?

Khi đo triển khai, nên tính cả chi phí PRNG nếu đó là một phần của chương trình. Khi phân tích mô hình, cần nói rõ thao tác ngẫu nhiên được tính chi phí ra sao.

### 11.2. Quy trình benchmark có thể tái hiện

Một benchmark hữu ích nên ghi:

- Mã nguồn hoặc commit.
- Trình biên dịch và tùy chọn biên dịch.
- Phiên bản runtime và thư viện.
- CPU, RAM, hệ điều hành.
- Tập đầu vào và cách sinh đầu vào.
- PRNG, phiên bản và seed.
- Số lần chạy.
- Quy tắc khởi động nóng hoặc lạnh.
- Cách đo thời gian và đơn vị.
- Thống kê được báo cáo.

Nên tách giai đoạn khởi tạo khỏi giai đoạn đo nếu câu hỏi chỉ quan tâm phần xử lý. Nếu câu hỏi là chi phí toàn hệ thống, cần đo cả khởi tạo.

### 11.3. So sánh thuật toán bằng thiết kế cặp

Khi so sánh A và B, dùng cùng đầu vào và một tập seed được thiết kế trước có thể làm giảm một số yếu tố gây nhiễu.

Với mỗi cặp đầu vào-seed, tính:

\[
D_i=T_{A,i}-T_{B,i}.
\]

Sau đó báo cáo:

- Trung bình của \(D_i\).
- Độ lệch chuẩn của \(D_i\).
- Khoảng tin cậy phù hợp.
- Phân vị của thời gian nếu phần đuôi quan trọng.

Nếu A và B tiêu thụ số ngẫu nhiên theo cách khác nhau, cùng seed không đảm bảo cùng quyết định tương ứng. Khi cần so sánh theo cùng các mẫu ngẫu nhiên logic, có thể thiết kế bộ sinh theo sự kiện hoặc theo chỉ số, nhưng phải bảo đảm cách ánh xạ đó không làm thay đổi phân phối mà thuật toán cần.

## 12. Ngẫu nhiên trong chương trình song song

Trong chương trình tuần tự, thứ tự gọi PRNG thường được xác định bởi đường thực thi. Trong chương trình song song, nhiều luồng có thể gọi bộ sinh số theo thứ tự thay đổi theo lịch thực thi.

### 12.1. Dùng chung một PRNG có trạng thái

Nếu nhiều luồng cùng truy cập một PRNG có trạng thái:

- Có thể phát sinh tranh chấp khóa.
- Thứ tự lấy số phụ thuộc lịch chạy.
- Một luồng có thể tiêu thụ số mà lần chạy khác dành cho luồng khác.
- Kết quả có thể không tái hiện khi số luồng hoặc lịch lập lịch thay đổi.

Khóa đồng bộ có thể bảo vệ trạng thái nhưng không tự động bảo đảm ánh xạ cùng chuỗi số cho cùng tác vụ giữa các lần chạy.

### 12.2. Tách luồng ngẫu nhiên

Một cách tiếp cận là cấp luồng ngẫu nhiên riêng cho từng tác vụ hoặc nhóm tác vụ.

Cần bảo đảm:

- Các luồng được khởi tạo theo phương pháp được PRNG hỗ trợ.
- Không vô tình dùng lại cùng trạng thái.
- Mã định danh tác vụ ổn định nếu cần tái hiện.
- Số luồng xử lý và cách phân chia công việc được ghi nhận.
- Không giả định seed cộng với mã luồng luôn tạo ra các luồng độc lập.

### 12.3. PRNG dựa trên bộ đếm hoặc khóa theo sự kiện

Một số thiết kế cho phép tính giá trị giả ngẫu nhiên từ một khóa, bộ đếm và mã sự kiện:

\[
u=H(\text{key},\text{counter},\text{event\_id}).
\]

Cách tổ chức này có thể giúp kết quả không phụ thuộc thứ tự luồng gọi như PRNG trạng thái chung, nếu các mã sự kiện được định nghĩa ổn định và không trùng lặp.

Tuy nhiên, việc dùng bộ đếm hoặc hàm băm tùy tiện không tự động tạo ra PRNG chất lượng. Cần dùng thiết kế đã được phân tích và thư viện phù hợp.

### 12.4. Tái hiện chương trình song song còn có yếu tố khác

Ngay cả khi luồng ngẫu nhiên được tách đúng, kết quả số thực có thể khác do thứ tự cộng, thứ tự giảm tổng hoặc tranh chấp dữ liệu. Phép cộng số thực không có tính kết hợp tuyệt đối:

\[
(a+b)+c \ne a+(b+c)
\]

trong số học dấu phẩy động.

Do đó, tái hiện song song có thể cần cố định cách phân chia tác vụ, thứ tự gộp kết quả và các phép toán không xác định.

## 13. Seed cố định và an toàn bảo mật

Seed cố định rất phù hợp cho mô phỏng và gỡ lỗi, nhưng không phải lúc nào cũng phù hợp cho mục đích bảo mật.

### 13.1. Không dùng seed công khai cho bí mật

Nếu PRNG thông thường được khởi tạo bằng seed công khai hoặc dễ đoán, kẻ tấn công có thể dự đoán chuỗi đầu ra.

Không nên dùng PRNG mô phỏng với seed cố định để tạo:

- Token xác thực.
- Mã đặt lại mật khẩu.
- Khóa mã hóa.
- Nonce cần khó đoán.
- Giá trị ngẫu nhiên có vai trò bảo vệ quyền truy cập.

Các trường hợp này cần bộ sinh số ngẫu nhiên mật mã (CSPRNG) và nguồn entropy phù hợp.

### 13.2. Seed bí mật cũng cần được quản lý

Trong một hệ thống bảo mật, seed có thể là dữ liệu nhạy cảm. Cần:

- Dùng nguồn sinh seed an toàn.
- Bảo vệ seed khỏi bị đọc trái phép.
- Không ghi seed bí mật vào log công khai.
- Không tái sử dụng seed theo cách làm lộ quan hệ giữa các luồng.
- Dùng API mật mã được thiết kế cho mục đích cụ thể.

Nếu cần tái hiện một sự cố bảo mật, có thể lưu dữ liệu cần thiết trong kho kiểm soát truy cập, với quy trình cấp quyền và kiểm toán phù hợp.

### 13.3. Seed công khai trong thuật toán công khai

Một seed công khai có thể hữu ích cho tính minh bạch hoặc kiểm chứng một phép tính có thể tái hiện. Nhưng nếu đối thủ được phép chọn đầu vào sau khi biết seed, họ có thể khai thác chuỗi đã biết.

Cần xác định thứ tự:

1. Đầu vào được cam kết trước hay sau khi seed được công bố?
2. Seed có thể bị chọn lại không?
3. Ai kiểm soát nguồn seed?
4. Đối thủ có thể thử nhiều seed để chọn kết quả thuận lợi không?

Một cơ chế công bố seed có thể tạo ra tính minh bạch, nhưng không tự động chống được hành vi chọn lọc hoặc thao túng.

## 14. Giới hạn của thử nghiệm ngẫu nhiên

Thử nghiệm là công cụ quan sát và kiểm tra, không thay thế chứng minh.

### 14.1. Không thể thử hết mọi seed

Không gian seed thường rất lớn. Một thử nghiệm chỉ quan sát một tập nhỏ các trạng thái ban đầu. Không thấy lỗi trong các lần chạy đã thử không chứng minh lỗi không tồn tại.

### 14.2. Một mẫu tốt không chứng minh kỳ vọng tốt

Một seed có thể tạo ra thời gian chạy rất nhanh, nhưng các seed khác có thể tạo ra phân hoạch xấu hoặc đường thực thi dài.

Cần nhiều lần chạy phù hợp với mô hình thống kê để ước lượng kỳ vọng hoặc phần đuôi.

### 14.3. Thử nghiệm không chứng minh độc lập

Việc chọn các seed khác nhau không tự chứng minh các chuỗi PRNG độc lập. Phải dựa vào đặc tính của bộ sinh và cách tách luồng.

### 14.4. Thử nghiệm không chứng minh tính đúng đắn cho mọi đầu vào

Một thuật toán có thể cho kết quả đúng trên hàng triệu mẫu nhưng vẫn sai trên một đầu vào biên.

Cần kết hợp:

- Chứng minh tính đúng đắn.
- Kiểm tra bất biến.
- Kiểm thử biên.
- Kiểm thử ngẫu nhiên.
- Kiểm thử hồi quy.
- Phân tích xác suất nếu thuật toán có sai số.

### 14.5. Thử nghiệm không chứng minh phân phối mô hình phù hợp với thực tế

Nếu benchmark dùng hoán vị đều nhưng dữ liệu sản xuất có thứ tự hoặc phân cụm, kết quả có thể không khái quát được.

Phải kiểm tra giả định phân phối và cách tạo dữ liệu.

### 14.6. Thử nhiều cấu hình tạo ra vấn đề chọn lọc

Nếu thử nhiều tham số, seed, đầu vào và phiên bản rồi chỉ công bố kết quả tốt nhất, ước lượng sẽ thiên lệch.

Nên phân biệt dữ liệu dùng phát triển với dữ liệu dùng đánh giá cuối cùng, và ghi lại toàn bộ thử nghiệm đã thực hiện.

## 15. Ví dụ tổng hợp: đánh giá Quicksort ngẫu nhiên

Giả sử cần so sánh hai phiên bản Quicksort:

- A chọn pivot ngẫu nhiên bằng PRNG trạng thái.
- B chọn pivot bằng một cơ chế khác đã được triển khai.

Một quy trình thí nghiệm có thể như sau.

### Bước 1: Xác định câu hỏi

So sánh thời gian và số phép so sánh trên các mảng có kích thước \(n\), với các phân phối đầu vào đã xác định.

### Bước 2: Chọn dữ liệu

Tạo một nhóm đầu vào:

- Mảng ngẫu nhiên.
- Mảng đã sắp xếp.
- Mảng sắp xếp ngược.
- Mảng có nhiều giá trị trùng lặp.

Lưu chính xác dữ liệu đầu vào hoặc quy tắc sinh dữ liệu.

### Bước 3: Chốt giao thức seed

Chọn trước danh sách seed hoặc quy tắc sinh seed. Không thay seed chỉ vì kết quả không thuận lợi.

Ghi phiên bản PRNG và cách chuyển đầu ra thành chỉ số pivot.

### Bước 4: Chạy thử và lưu dữ liệu thô

Mỗi lần chạy lưu:

- Định danh đầu vào.
- Seed.
- Phiên bản A hoặc B.
- Số phép so sánh.
- Thời gian.
- Kết quả sắp xếp có đúng không.

### Bước 5: Kiểm tra tính đúng đắn

Sau mỗi lần chạy, kiểm tra:

- Mảng đầu ra có được sắp xếp không?
- Đầu ra có giữ nguyên đa tập phần tử không?
- Có phần tử nào bị mất hoặc lặp không?

### Bước 6: Phân tích kết quả

Tính trung bình, độ lệch chuẩn, trung vị và phân vị cao. Vẽ hoặc lập bảng theo kích thước đầu vào.

Nếu so sánh A và B bằng cùng đầu vào và seed, phân tích chênh lệch theo cặp. Nêu rõ cùng seed có tạo cùng chuỗi quyết định logic hay chỉ dùng cùng giá trị khởi tạo.

### Bước 7: Diễn giải đúng phạm vi

Nếu A nhanh hơn trong thí nghiệm, kết luận phù hợp là A nhanh hơn trên tập dữ liệu, seed, cấu hình và môi trường đã thử, với độ bất định đã báo cáo.

Không thể từ đó kết luận A luôn nhanh hơn trên mọi đầu vào hoặc mọi môi trường.

## 16. Danh sách kiểm tra khả năng tái hiện

Trước khi công bố một kết quả, hãy kiểm tra:

- [ ] Đã ghi seed hoặc phương pháp tạo seed.
- [ ] Đã ghi tên và phiên bản PRNG.
- [ ] Đã ghi đầu vào hoặc quy tắc sinh đầu vào.
- [ ] Đã ghi phiên bản thuật toán và cấu hình.
- [ ] Đã ghi môi trường phần cứng và phần mềm.
- [ ] Đã xác định rõ lần chạy dùng để gỡ lỗi hay đo thống kê.
- [ ] Các lần chạy thống kê không chỉ lặp cùng một seed.
- [ ] Đã lưu dữ liệu từng lần chạy, không chỉ kết quả tổng hợp.
- [ ] Đã báo cáo số mẫu và độ phân tán.
- [ ] Đã giải thích cách xử lý timeout và lần chạy lỗi.
- [ ] Đã nêu giới hạn của phân phối đầu vào.
- [ ] Đã kiểm tra yêu cầu bảo mật trước khi công khai seed.

## 17. Bài tập tự kiểm tra

### Bài 1: Cùng seed

Một chương trình dùng PRNG và chạy hai lần với cùng đầu vào, cùng seed, cùng phiên bản thư viện và cùng thứ tự gọi. Điều gì được kỳ vọng?

**Lời giải.** Chuỗi giả ngẫu nhiên và các quyết định dựa trên chuỗi đó sẽ được tái hiện. Nếu các yếu tố khác cũng xác định, đường thực thi có thể giống nhau.

### Bài 2: Mười lần cùng seed

Một nhóm chạy thuật toán mười lần với cùng seed rồi dùng mười thời gian chạy để ước lượng biến thiên theo seed. Cách làm này có hợp lệ không?

**Lời giải.** Không. Các lần chạy lặp cùng chuỗi ngẫu nhiên nên không phải mười mẫu độc lập về hành vi theo seed. Chúng có thể đo nhiễu thời gian của hệ thống, nhưng không đo được phân phối chi phí theo các lựa chọn ngẫu nhiên khác nhau.

### Bài 3: Lưu seed khi kiểm thử thất bại

Một kiểm thử ngẫu nhiên thất bại nhưng không lưu seed. Vì sao việc điều tra khó hơn?

**Lời giải.** Không thể tái tạo dễ dàng chuỗi quyết định đã dẫn đến lỗi. Cần lưu seed, đầu vào, PRNG, phiên bản thuật toán và trạng thái liên quan.

### Bài 4: Chọn kết quả tốt nhất

Một nhà nghiên cứu thử 200 seed và chỉ báo cáo seed có thời gian chạy nhanh nhất. Vấn đề là gì?

**Lời giải.** Đây là chọn lọc kết quả sau khi quan sát. Thời gian tốt nhất không đại diện cho kỳ vọng hoặc phân vị thông thường. Cần báo cáo toàn bộ giao thức và thống kê của các lần chạy đã định trước.

### Bài 5: Khoảng tin cậy

Một thí nghiệm có \(m\) lần chạy độc lập, độ lệch chuẩn mẫu là \(s\). Sai số chuẩn của trung bình được ước lượng thế nào?

**Lời giải.**

\[
SE(\overline X)=\frac{s}{\sqrt m}.
\]

Công thức giả định các lần chạy độc lập và cùng phân phối với phương sai hữu hạn.

### Bài 6: Monte Carlo và Las Vegas

Một thuật toán luôn trả kết quả đúng nhưng thời gian chạy thay đổi theo seed. Nó thuộc kiểu nào?

**Lời giải.** Đây là đặc trưng của thuật toán Las Vegas: tính đúng đắn được bảo đảm, còn chi phí có tính ngẫu nhiên.

### Bài 7: Khuếch đại xác suất

Một thuật toán có xác suất sai nhỏ hơn \(1/3\). Chạy lại cùng seed nhiều lần có làm giảm xác suất sai không?

**Lời giải.** Không. Cần các lần chạy độc lập và một quy tắc kết hợp phù hợp, chẳng hạn bỏ phiếu đa số khi mỗi lần chạy trả về cùng loại đáp án.

### Bài 8: Chương trình song song

Nhiều luồng cùng gọi một PRNG trạng thái chung. Vì sao kết quả có thể thay đổi giữa các lần chạy dù seed không đổi?

**Lời giải.** Thứ tự luồng lấy giá trị phụ thuộc lịch lập lịch. Mỗi luồng có thể nhận các phần khác nhau của chuỗi ngẫu nhiên. Cần thiết kế luồng riêng hoặc bộ sinh theo sự kiện với cách phân công ổn định.

### Bài 9: Bảo mật

Có nên dùng một seed cố định công khai để tạo token đăng nhập không?

**Lời giải.** Không. Token cần khó dự đoán. Phải dùng CSPRNG và nguồn entropy phù hợp, không dùng PRNG mô phỏng với seed công khai.

## 18. Quy trình thực hành đề xuất

Khi phát triển một thuật toán ngẫu nhiên, có thể áp dụng quy trình sau:

1. Chọn PRNG phù hợp với mục đích sử dụng.
2. Xác định cách khởi tạo và lưu seed.
3. Ghi phiên bản PRNG và quy tắc chuyển đổi đầu ra.
4. Dùng seed cố định để tái hiện lỗi và tạo kiểm thử hồi quy.
5. Khi đo thống kê, chọn nhiều seed hoặc luồng theo giao thức đã định trước.
6. Kiểm tra các lần chạy độc lập và giả định phân phối.
7. Lưu dữ liệu thô cho từng lần chạy.
8. Tính trung bình, độ phân tán và phân vị phù hợp với câu hỏi.
9. Báo cáo khoảng tin cậy hoặc giới hạn sai số khi có giả định phù hợp.
10. Kiểm tra ảnh hưởng của song song, môi trường và chi phí sinh số.
11. Không chọn lọc seed hoặc kết quả sau khi đã quan sát.
12. Kiểm tra yêu cầu bảo mật trước khi lưu hoặc công bố seed.

## 19. Kết luận

Hạt giống cố định biến một lần chạy giả ngẫu nhiên thành một trường hợp có thể tái hiện, giúp gỡ lỗi và kiểm thử hồi quy. Để tái hiện đáng tin cậy, cần lưu cả đầu vào, PRNG, phiên bản, thứ tự gọi và các yếu tố môi trường có ảnh hưởng.

Tái hiện cùng seed và thu thập nhiều mẫu độc lập là hai mục tiêu khác nhau. Đo hiệu năng hoặc xác suất thành công cần một giao thức thí nghiệm xác định trước, nhiều lần chạy phù hợp, dữ liệu thô và thống kê về độ bất định. Trung bình cần được xem cùng độ phân tán và phần đuôi, nhất là khi thời gian chạy có thể biến thiên mạnh.

Thử nghiệm ngẫu nhiên giúp khám phá hành vi và cung cấp bằng chứng thực nghiệm, nhưng không thay thế chứng minh tính đúng đắn hay bảo đảm cho mọi đầu vào. Với chương trình song song, phải quản lý luồng ngẫu nhiên và thứ tự tính toán. Với ứng dụng bảo mật, cần CSPRNG và quản lý seed an toàn; seed mô phỏng cố định không phải cơ chế tạo bí mật.
