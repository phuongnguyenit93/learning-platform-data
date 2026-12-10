# Metamorphic testing khi khó xác định đáp án cho từng đầu vào

Trong nhiều hệ thống, người kiểm thử có thể đưa một đầu vào cụ thể và biết chính xác đầu ra mong đợi. Ví dụ, nhập 2 và 3 vào hàm cộng thì kết quả phải là 5. Nhưng với một số chức năng, việc tính trước đầu ra đúng rất khó hoặc tốn kém: hệ thống tìm đường tối ưu, mô hình học máy phân loại ảnh, thuật toán lập lịch, công cụ phân tích dữ liệu lớn hoặc dịch vụ tìm kiếm phức tạp.

Khi không có một đáp án chuẩn dễ xác định cho từng đầu vào, người kiểm thử vẫn có thể kiểm tra mối quan hệ giữa kết quả của nhiều lần chạy. **Metamorphic testing** (kiểm thử quan hệ biến đổi) sử dụng một phép biến đổi có chủ đích lên đầu vào và một quan hệ đã biết giữa đầu ra ban đầu với đầu ra sau biến đổi. Thay vì phải biết chính xác từng đầu ra, ta kiểm tra xem quan hệ được kỳ vọng có được giữ đúng hay không.

Ví dụ, có thể khó xác định toàn bộ thứ tự kết quả đúng của một bộ tìm kiếm phức tạp. Tuy nhiên, nếu chỉ thay đổi cách sắp xếp các bản ghi đầu vào mà không đổi nội dung, tập kết quả phù hợp với cùng điều kiện tìm kiếm có thể phải giữ nguyên. Đây là một quan hệ có thể kiểm tra mà không cần tự tính lại mọi kết quả.

Bài học này giải thích vấn đề test oracle, cách xác định phép biến đổi và quan hệ metamorphic, cách xây dựng test case từ nhiều lần chạy, các ví dụ thực tế, điều kiện áp dụng và cách truy vết kết quả. Mục tiêu là bổ sung một cách kiểm tra có căn cứ khi đáp án tuyệt đối cho từng đầu vào khó xác định.

## 1. Vấn đề test oracle

Test oracle là nguồn hoặc quy tắc dùng để xác định kết quả thực tế có đúng hay không. Oracle có thể là:

- Giá trị đầu ra được tính trước.
- Đặc tả hoặc quy tắc nghiệp vụ.
- Bảng dữ liệu chuẩn đã được xác nhận.
- Một triển khai độc lập đáng tin cậy.
- Bất biến hoặc quan hệ toán học.
- Trạng thái dữ liệu cần được duy trì.
- Một quan hệ giữa nhiều lần chạy của cùng hệ thống.

Với các bài toán đơn giản, oracle thường dễ tạo. Với bài toán phức tạp, có thể gặp **oracle problem**: biết đầu vào và có thể chạy hệ thống, nhưng khó biết chính xác đầu ra nào là đúng cho mọi trường hợp.

Ví dụ:

| Loại chức năng | Vì sao khó có oracle chính xác? | Quan hệ có thể kiểm tra |
|---|---|---|
| Tìm đường đi tối ưu | Có nhiều tuyến hợp lệ, dữ liệu đường thay đổi và thuật toán phức tạp | Khi mọi trọng số được nhân với cùng một số dương, tuyến tối ưu có thể giữ nguyên nếu không có thay đổi về hòa điểm |
| Mô hình phân loại ảnh | Khó gán nhãn chuẩn cho mọi ảnh và biến thể | Biến đổi hình ảnh nhỏ, không làm đổi ý nghĩa có thể giữ nhãn dự đoán trong phạm vi đã xác nhận |
| Lập lịch công việc | Nhiều lịch có thể cùng tối ưu | Thêm một công việc độc lập có thể không làm thay đổi thứ tự tương đối của các công việc cũ nếu ràng buộc không tương tác |
| Tổng hợp dữ liệu | Dữ liệu lớn khiến việc tính lại bằng tay tốn kém | Hoán vị đầu vào không làm đổi tổng; thêm một giá trị làm tổng thay đổi đúng lượng đó |
| Tìm kiếm và phân trang | Khó tự xác định toàn bộ kết quả trên kho dữ liệu lớn | Chia trang rồi ghép lại phải tương đương kết quả đầy đủ trên cùng một snapshot |
| Hệ thống chuyển đổi dữ liệu | Có nhiều định dạng và quy tắc ánh xạ | Chuyển đổi qua lại phải bảo toàn các trường được cam kết |

Không phải mọi chức năng phức tạp đều thiếu oracle. Có thể dùng dữ liệu mẫu nhỏ để tính kết quả chuẩn, hoặc dùng một oracle độc lập cho một phần đầu ra. Metamorphic testing thường bổ sung cho các cách đó thay vì thay thế hoàn toàn.

### 1.1. Khi nào nên cân nhắc metamorphic testing?

Phương pháp này đặc biệt hữu ích khi:

- Đầu ra có cấu trúc lớn hoặc phức tạp, khó tạo expected value thủ công.
- Có nhiều kết quả hợp lệ và không thể so sánh với một chuỗi cố định.
- Hệ thống có tính ngẫu nhiên hoặc dùng thuật toán gần đúng.
- Mô hình học máy tạo dự đoán khó đánh giá từng trường hợp.
- Có thể mô tả một quan hệ ổn định giữa các đầu vào hoặc đầu ra.
- Có dữ liệu lớn mà việc xây dựng kết quả chuẩn cho mọi bản ghi quá tốn kém.
- Muốn kiểm tra tính nhất quán qua nhiều lần gọi API hoặc qua các phiên bản hệ thống.

Điều kiện quan trọng là phải có một quan hệ đúng được xác định từ yêu cầu, đặc tính toán học hoặc hợp đồng hệ thống. Không thể chỉ biến đổi dữ liệu tùy ý rồi mong đầu ra giống nhau.

## 2. Các thành phần của metamorphic testing

Một phép kiểm thử metamorphic thường có bốn thành phần:

1. **Đầu vào gốc (source input):** dữ liệu ban đầu được đưa vào hệ thống.
2. **Phép biến đổi (transformation):** quy tắc tạo đầu vào mới từ đầu vào gốc.
3. **Đầu vào theo sau (follow-up input):** dữ liệu sau khi áp dụng phép biến đổi.
4. **Quan hệ metamorphic (metamorphic relation):** quan hệ phải đúng giữa đầu ra của hai lần chạy.

Giả sử hệ thống là hàm \(f\), đầu vào gốc là \(x\), và phép biến đổi là \(T\). Ta chạy:

\[
y = f(x)
\]

\[
y' = f(T(x))
\]

Metamorphic relation xác định điều kiện cần thỏa giữa \(x\), \(T(x)\), \(y\) và \(y'\):

\[
R(x, T(x), y, y') = \text{true}
\]

Trong trường hợp đơn giản, quan hệ có thể là bất biến:

\[
f(T(x)) = f(x)
\]

Nhưng không phải lúc nào đầu ra cũng phải giống nhau. Quan hệ có thể mô tả đầu ra thay đổi theo một quy tắc đã biết, chẳng hạn:

\[
f(x + c) = f(x) + c
\]

Biểu thức này chỉ đúng với một số hàm và miền dữ liệu cụ thể. Người thiết kế phải chứng minh hoặc xác nhận quan hệ trước khi dùng làm oracle.

### 2.1. Phân biệt phép biến đổi và quan hệ mong đợi

Hai thành phần này thường bị nhầm lẫn:

- Phép biến đổi nói **đã thay đổi gì ở đầu vào**.
- Quan hệ metamorphic nói **đầu ra cần thay đổi hoặc được giữ lại như thế nào**.

Ví dụ với chức năng tính tổng:

- Đầu vào gốc: danh sách [2, 5, 7].
- Phép biến đổi: hoán vị thành [7, 2, 5].
- Đầu vào theo sau: danh sách đã hoán vị.
- Quan hệ: tổng hai kết quả phải bằng nhau.

Không được viết chung “đầu ra phải đúng” vì điều đó không chỉ rõ quan hệ nào đang được kiểm tra.

### 2.2. Source test và follow-up test

Một metamorphic test thường gồm ít nhất hai lần chạy có liên hệ:

| Lần chạy | Đầu vào | Vai trò |
|---|---|---|
| Source test | \(x\) | Tạo kết quả gốc \(y\) |
| Follow-up test | \(T(x)\) | Tạo kết quả mới \(y'\) để so sánh theo quan hệ |

Có thể có nhiều follow-up input được tạo từ cùng một source input. Ví dụ, từ một danh sách ban đầu, có thể tạo nhiều hoán vị, thêm một phần tử, bỏ một phần tử hoặc thay đổi thứ tự theo các cách khác nhau.

Mỗi lần chạy cần được ghi lại cùng dữ liệu và cấu hình để có thể tái hiện. Nếu hệ thống có trạng thái thay đổi giữa các lần chạy, cần kiểm soát trạng thái hoặc dùng dữ liệu độc lập phù hợp.

## 3. Xây dựng một metamorphic relation có căn cứ

Một quan hệ metamorphic phải bắt nguồn từ đặc tính đã được xác nhận. Các nguồn có thể gồm:

- Quy tắc nghiệp vụ.
- Đặc tả API hoặc hợp đồng dữ liệu.
- Định luật toán học áp dụng cho hàm.
- Bất biến của cấu trúc dữ liệu.
- Đặc tính của thuật toán.
- Tính chất được cam kết của mô hình hoặc dịch vụ.
- Quy tắc tương thích giữa hai phiên bản.

Trước khi dùng một quan hệ, hãy ghi rõ miền đầu vào, điều kiện áp dụng và ngoại lệ.

### 3.1. Ví dụ về quan hệ bất biến

Một quan hệ bất biến yêu cầu một thuộc tính đầu ra không thay đổi sau phép biến đổi.

Ví dụ:

- Hoán vị danh sách đầu vào không đổi kết quả sắp xếp cuối cùng.
- Thay đổi thứ tự các bản ghi không đổi tổng số lượng.
- Đổi cách viết hoa/thường của truy vấn không đổi kết quả nếu tìm kiếm được quy định không phân biệt hoa thường.
- Đổi định dạng trình bày của cùng một ngày không đổi ngày nghiệp vụ sau khi phân tích đúng múi giờ và định dạng.

Cần lưu ý điều kiện. Ví dụ, nếu kết quả sắp xếp có quy tắc giữ thứ tự tương đối của phần tử bằng nhau, thứ tự đầu vào có thể ảnh hưởng thứ tự giữa các phần tử đồng hạng. Quan hệ phải phản ánh đúng hợp đồng về tính ổn định của thuật toán.

### 3.2. Ví dụ về quan hệ biến đổi có thể dự đoán

Đầu ra có thể thay đổi theo một công thức hoặc quan hệ khác đã biết.

Ví dụ với hàm tính tổng:

\[
sum(L \mathbin{+\!\!+} [a]) = sum(L) + a
\]

Trong đó \(L\) là danh sách số và \(a\) là giá trị được thêm. Quan hệ này áp dụng khi không có tràn số, làm tròn hoặc quy tắc lọc đặc biệt làm thay đổi phép tính.

Một ví dụ khác là đổi đơn vị: nếu hai chức năng biểu diễn cùng đại lượng theo km và mét, kết quả quy đổi phải nhất quán theo quy tắc đơn vị và độ chính xác được quy định.

### 3.3. Quan hệ một chiều và quan hệ có điều kiện

Một số quan hệ chỉ đúng theo một hướng. Ví dụ, nếu tập điều kiện tìm kiếm được siết chặt, tập kết quả mới có thể là tập con của kết quả cũ. Nhưng điều ngược lại không đúng.

Giả sử \(P_2\) là điều kiện chặt hơn \(P_1\), nghĩa là mọi bản ghi thỏa \(P_2\) đều thỏa \(P_1\). Khi đó:

\[
Results(P_2) \subseteq Results(P_1)
\]

Quan hệ này chỉ đúng nếu hai lần truy vấn dùng cùng dữ liệu, cùng quyền, cùng snapshot và cùng cách phân trang. Nếu dữ liệu thay đổi giữa hai lần chạy, phép so sánh có thể sai lệch.

## 4. Ví dụ 1: Kiểm thử chức năng sắp xếp

Giả sử một API nhận danh sách sản phẩm và trả về danh sách theo giá tăng dần. Với dữ liệu lớn, có thể khó kiểm tra thủ công toàn bộ thứ tự. Tuy nhiên, có một số quan hệ có thể kiểm tra.

### 4.1. Quan hệ hoán vị đầu vào

**Đặc tính:** Sắp xếp phải dựa trên giá trị và quy tắc sắp xếp, không phụ thuộc thứ tự ban đầu của các phần tử, ngoại trừ quy tắc xử lý phần tử đồng hạng nếu được quy định.

- Source input: danh sách sản phẩm A, B, C, D.
- Transformation: hoán vị thứ tự đầu vào.
- Follow-up input: danh sách D, B, A, C.
- Quan hệ: đầu ra của hai lần chạy phải có cùng thứ tự theo khóa giá, hoặc cùng nhóm giá trị theo hợp đồng.

Ví dụ:

| Lần chạy | Đầu vào | Đầu ra dự kiến theo giá |
|---|---|---|
| Source | [A: 30, B: 10, C: 20] | [B: 10, C: 20, A: 30] |
| Follow-up | [C: 20, A: 30, B: 10] | [B: 10, C: 20, A: 30] |

Ở đây có thể xác định quan hệ đầu ra giống nhau mà không cần viết một expected list riêng cho mỗi hoán vị.

### 4.2. Quan hệ bảo toàn phần tử

Một kết quả sắp xếp hợp lệ phải chứa đúng các phần tử đầu vào:

- Không mất phần tử.
- Không tạo thêm phần tử.
- Không nhân đôi phần tử.
- Mỗi phần tử đầu ra phải tương ứng với một phần tử đầu vào.

Đây là một bất biến quan trọng. Nếu API chỉ trả ID sản phẩm, có thể so sánh tập hoặc đa tập ID, tùy việc đầu vào có cho phép ID trùng hay không.

### 4.3. Test case mẫu

**TC-SORT-MR-01 — Hoán vị đầu vào không làm thay đổi thứ tự sắp xếp**

- **Mục tiêu:** Kiểm tra kết quả sắp xếp không phụ thuộc thứ tự đầu vào.
- **Tiền điều kiện:** Quy tắc sắp xếp theo giá tăng dần đã được xác nhận; dữ liệu sản phẩm không thay đổi giữa hai lần chạy.
- **Source input:** Danh sách [A:30, B:10, C:20].
- **Transformation:** Hoán vị thành [C:20, A:30, B:10].
- **Bước thực hiện:** Gửi hai request với cùng tiêu chí sắp xếp.
- **Quan hệ mong đợi:** Hai kết quả có cùng thứ tự khóa giá; cả hai kết quả bảo toàn đúng các ID đầu vào.
- **Bằng chứng:** Payload hai request, phản hồi và danh sách ID đã chuẩn hóa.

Nếu có nhiều sản phẩm cùng giá và hợp đồng không quy định tie-breaker, không nên yêu cầu thứ tự ID giống nhau. Có thể so sánh thứ tự giá và nhóm phần tử đồng hạng thay vì so sánh toàn bộ chuỗi.

## 5. Ví dụ 2: Kiểm thử chức năng tổng hợp dữ liệu

Một hệ thống báo cáo có thể tính tổng số đơn, tổng doanh thu hoặc số lượng theo nhóm. Với tập dữ liệu lớn, việc tự tính expected result cho từng bộ lọc có thể tốn kém.

Các quan hệ metamorphic có thể giúp kiểm tra tính nhất quán.

### 5.1. Hoán vị bản ghi không đổi tổng

Nếu phép tổng hợp không phụ thuộc thứ tự bản ghi:

\[
Aggregate(L) = Aggregate(permute(L))
\]

Test tạo một tập bản ghi, sau đó thay đổi thứ tự và so sánh tổng. Nếu kết quả khác, có thể có lỗi xử lý theo thứ tự, mất dữ liệu hoặc trạng thái dùng chung.

### 5.2. Thêm một bản ghi làm tổng thay đổi đúng lượng

Giả sử tổng doanh thu chỉ cộng trường amount của các đơn hợp lệ. Nếu thêm một đơn hợp lệ có giá trị \(a\), quan hệ mong đợi là:

\[
Revenue(L \cup \{r\}) = Revenue(L) + amount(r)
\]

Quan hệ này chỉ đúng nếu đơn mới thuộc cùng phạm vi lọc, không trùng ID, không bị loại bởi trạng thái hoặc quy tắc chống gian lận và không làm thay đổi điều kiện nhóm.

Nếu thêm một đơn đã hủy, doanh thu có thể không đổi. Đây cũng có thể là một quan hệ hữu ích nếu hợp đồng quy định đơn hủy không được tính.

### 5.3. Test case mẫu

**TC-REPORT-MR-02 — Thêm đơn hợp lệ làm doanh thu tăng đúng giá trị đơn**

- **Mục tiêu:** Kiểm tra phép tổng hợp doanh thu trên cùng phạm vi dữ liệu.
- **Source input:** Tập đơn hợp lệ L.
- **Transformation:** Thêm một đơn mới r có trạng thái được tính doanh thu và amount bằng 250.000 VND.
- **Follow-up input:** L cộng thêm r.
- **Bước thực hiện:** Chạy báo cáo với L, sau đó chạy với L cộng r trong cùng điều kiện lọc.
- **Quan hệ mong đợi:** Tổng doanh thu lần hai bằng tổng lần đầu cộng 250.000 VND.
- **Assertion bổ sung:** Số lượng đơn tăng một; đơn mới chỉ được tính một lần.
- **Bằng chứng:** ID tập dữ liệu, điều kiện lọc, hai kết quả báo cáo và chi tiết đơn r.

Nếu báo cáo dùng cache hoặc dữ liệu bất đồng bộ, cần xác định thời điểm dữ liệu được phản ánh và chờ theo cơ chế đồng bộ được hỗ trợ. Không so sánh hai kết quả ở các snapshot khác nhau rồi kết luận quan hệ bị vi phạm.

## 6. Ví dụ 3: Kiểm thử tìm kiếm và phân trang

Tìm kiếm trên kho dữ liệu lớn thường khó có một danh sách kết quả chuẩn cho mọi truy vấn. Tuy vậy, có thể kiểm tra các quan hệ giữa truy vấn, bộ lọc và phân trang.

### 6.1. Siết bộ lọc tạo tập kết quả con

Giả sử truy vấn Q1 trả tất cả sản phẩm đang bán. Q2 bổ sung điều kiện giá dưới 500.000 VND. Mọi kết quả của Q2 phải thuộc Q1 và thỏa điều kiện giá.

\[
Results(Q2) \subseteq Results(Q1)
\]

Test cần dùng cùng snapshot dữ liệu, cùng quyền và cùng tiêu chí sắp xếp. Nếu hệ thống dùng phân trang, phải so sánh tập kết quả đầy đủ hoặc cách phân trang có kiểm soát; so sánh riêng trang đầu có thể dẫn đến kết luận sai.

### 6.2. Ghép các trang phải tương đương kết quả đầy đủ

Nếu API hỗ trợ phân trang theo một snapshot ổn định, việc lấy tất cả trang rồi ghép lại phải tạo ra tập kết quả tương đương với truy vấn không phân trang:

\[
Concat(Page_1, Page_2, \ldots, Page_n) \equiv FullResult
\]

Quan hệ tương đương cần quy định:

- Có giữ thứ tự không?
- Có cho phép phần tử trùng giữa các trang không?
- Có bảo đảm không bỏ sót phần tử không?
- Dữ liệu có được cố định theo snapshot hoặc cursor không?

Nếu dữ liệu thay đổi trong khi lấy trang, kết quả có thể dịch chuyển. Cần dùng snapshot token hoặc cursor nếu hợp đồng hỗ trợ, hoặc ghi rõ điều kiện dữ liệu bất biến trong test.

### 6.3. Test case mẫu

**TC-SEARCH-MR-01 — Phân trang không làm mất hoặc lặp kết quả**

- **Mục tiêu:** Kiểm tra việc chia kết quả thành trang bảo toàn danh sách trong snapshot.
- **Tiền điều kiện:** Bộ dữ liệu ổn định; truy vấn có ít nhất ba trang; tiêu chí sắp xếp có khóa phụ duy nhất hoặc cursor ổn định.
- **Source input:** Truy vấn đầy đủ Q với bộ lọc xác định.
- **Transformation:** Thực hiện Q bằng page size 10 và lấy lần lượt các trang.
- **Follow-up input:** Các request dùng cursor hoặc page index theo phản hồi trước.
- **Quan hệ mong đợi:** Ghép các trang tạo ra cùng danh sách ID và thứ tự như kết quả đầy đủ; không thiếu hoặc lặp ID.
- **Bằng chứng:** Snapshot/cursor, số phần tử mỗi trang, danh sách ID ghép và kết quả chuẩn đối chiếu.

## 7. Ví dụ 4: Kiểm thử hàm toán học và độ chính xác số

Các quan hệ toán học có thể tạo oracle hữu ích, nhưng cần xem xét miền xác định, kiểu số, làm tròn và sai số dấu phẩy động.

### 7.1. Tính chất của hàm căn bậc hai

Với \(x \ge 0\) và \(k \ge 0\):

\[
\sqrt{k^2x} = k\sqrt{x}
\]

Có thể kiểm tra hàm căn bậc hai bằng cách chạy đầu vào x và đầu vào \(k^2x\), rồi kiểm tra đầu ra mới gần bằng k lần đầu ra cũ.

Ví dụ, với \(x=9\), \(k=2\):

- Source input: 9, output kỳ vọng là 3.
- Follow-up input: 36.
- Output mới kỳ vọng có quan hệ với output cũ: \(6 = 2 \times 3\).

Trong bài toán thực tế, có thể không biết chính xác output cho mọi số thực nhưng vẫn kiểm tra quan hệ với một sai số cho phép.

### 7.2. So sánh số thực với tolerance

Không nên so sánh số thực bằng phép bằng tuyệt đối nếu thuật toán có sai số dấu phẩy động.

Có thể dùng điều kiện:

\[
|y' - k y| \le \epsilon
\]

Trong đó \(\epsilon\) là tolerance được xác định từ độ chính xác yêu cầu, độ lớn giá trị và đặc tính thuật toán. Không chọn epsilon tùy ý chỉ để test Pass.

Với các đại lượng có quy mô rất khác nhau, có thể cần tolerance tuyệt đối kết hợp tương đối:

\[
|a-b| \le \epsilon_{abs} + \epsilon_{rel}\cdot \max(|a|,|b|)
\]

Cách so sánh và tolerance phải nhất quán với hợp đồng số học của hệ thống.

### 7.3. Kiểm tra miền áp dụng

Quan hệ căn bậc hai không áp dụng như trên nếu x âm trong miền số thực; cũng cần xem xét NaN, vô cực, overflow và giới hạn kiểu dữ liệu. Mỗi phép biến đổi phải giữ đầu vào trong miền hợp lệ nếu mục tiêu là kiểm tra quan hệ của hàm.

## 8. Ví dụ 5: Kiểm thử mô hình học máy

Mô hình học máy thường không có đáp án dễ tính cho từng đầu vào. Metamorphic testing có thể kiểm tra tính ổn định hoặc tính nhất quán khi đầu vào được biến đổi theo cách mà ý nghĩa được kỳ vọng không đổi hoặc thay đổi có quy luật.

Ví dụ với phân loại ảnh:

- Source input: ảnh một chiếc xe ở điều kiện ánh sáng bình thường.
- Transformation: thay đổi độ sáng nhẹ trong phạm vi đã xác nhận không làm mất thông tin.
- Follow-up input: ảnh đã điều chỉnh độ sáng.
- Relation: nhãn dự đoán cần giữ nguyên hoặc độ tin cậy không giảm quá ngưỡng được xác định.

Tuy nhiên, không thể mặc định mọi thay đổi nhỏ đều bảo toàn ngữ nghĩa. Cắt ảnh có thể loại bỏ vật thể; xoay ảnh có thể làm thay đổi ý nghĩa trong một số bài toán; làm mờ có thể xóa chi tiết quyết định. Phải xác nhận phép biến đổi là hợp lệ cho miền dữ liệu và mục tiêu mô hình.

### 8.1. Quan hệ bất biến cho mô hình

Một số ví dụ:

| Miền | Phép biến đổi | Quan hệ có thể kiểm tra | Điều kiện |
|---|---|---|---|
| Phân loại ảnh | Điều chỉnh sáng nhẹ | Nhãn dự đoán không đổi | Nội dung nhận diện vẫn rõ và biến đổi nằm trong phạm vi cho phép |
| Nhận dạng văn bản | Thay đổi khoảng trắng không mang nghĩa | Nội dung chuẩn hóa giữ nguyên | Đặc tả chuẩn hóa xác định rõ |
| Phân loại văn bản | Thay đổi dấu câu không ảnh hưởng ý nghĩa theo miền | Nhãn không đổi hoặc phân phối dự đoán nằm trong tolerance | Chỉ dùng khi quy tắc dữ liệu xác nhận |
| Nhận dạng giọng nói | Thay đổi âm lượng trong phạm vi hợp lệ | Văn bản nhận dạng tương đương | Không gây clipping hoặc mất tín hiệu |
| Phân loại dữ liệu | Hoán vị thứ tự các trường đầu vào | Dự đoán không đổi | Mô hình và pipeline xử lý trường không phụ thuộc thứ tự |

Không nên biến các kỳ vọng này thành quy tắc phổ quát cho mọi mô hình. Một hệ thống có thể được thiết kế để nhạy với vị trí, dấu câu hoặc thứ tự. Hãy lấy quan hệ từ yêu cầu, tài liệu mô hình hoặc nghiên cứu xác nhận miền biến đổi.

### 8.2. Quan hệ đơn điệu

Một số mô hình hoặc chức năng có quy tắc đơn điệu: khi một đầu vào tăng, đầu ra không được giảm hoặc ngược lại. Ví dụ, nếu phí được tính tuyến tính theo số lượng và không có chiết khấu bậc thang, tăng số lượng không nên làm tổng giá giảm.

Quan hệ đơn điệu thường là dạng:

\[
x_1 \le x_2 \Rightarrow f(x_1) \le f(x_2)
\]

Quan hệ chỉ đúng khi hàm và quy tắc nghiệp vụ cam kết tính đơn điệu. Nếu có chiết khấu theo số lượng, trần phí hoặc chương trình khuyến mãi, cần điều chỉnh hoặc không áp dụng.

### 8.3. Kiểm tra nhiều đầu ra của mô hình

Với mô hình phân loại, chỉ so sánh nhãn có thể quá yếu. Hai đầu ra có cùng nhãn nhưng phân phối xác suất thay đổi rất lớn. Tùy mục tiêu, có thể kiểm tra:

- Nhãn dự đoán.
- Xác suất của lớp mục tiêu.
- Thứ hạng top-k.
- Khoảng cách giữa các vector embedding.
- Mức thay đổi dưới ngưỡng.
- Tính nhất quán của các lớp liên quan.

Chỉ số và tolerance phải được xác định trước. Không chọn sau khi xem kết quả chỉ để hợp thức hóa một khác biệt.

## 9. Ví dụ 6: Kiểm thử chuyển đổi và di trú dữ liệu

Một dịch vụ chuyển đổi dữ liệu có thể nhận bản ghi ở định dạng cũ và trả ra định dạng mới. Việc tự tạo expected output cho mọi bản ghi có thể tốn thời gian, nhưng có thể kiểm tra một số quan hệ bảo toàn.

### 9.1. Quan hệ round-trip

Nếu có hai phép chuyển đổi ngược nhau, encode và decode, có thể yêu cầu:

\[
decode(encode(x)) = x
\]

Quan hệ chỉ áp dụng với dữ liệu nằm trong miền được hỗ trợ và không bị mất thông tin theo thiết kế. Nếu định dạng đích không lưu trường tùy chọn hoặc làm tròn số, phải xác định phần nào được phép thay đổi.

Ví dụ:

- Source input: bản ghi người học có ID, tên, ngày sinh và trạng thái.
- Transformation: mã hóa sang định dạng truyền tải.
- Follow-up input: giải mã dữ liệu đã mã hóa.
- Relation: các trường được cam kết bảo toàn phải giống bản ghi gốc.

### 9.2. Tính tương đương giữa phiên bản

Khi thay đổi phiên bản dịch vụ, có thể chạy cùng đầu vào trên phiên bản cũ và mới, rồi so sánh hành vi theo hợp đồng:

\[
Contract(f_{old}(x)) \equiv Contract(f_{new}(x))
\]

Không nhất thiết phải so sánh toàn bộ đầu ra byte-for-byte. Có thể so sánh các trường nghiệp vụ, trạng thái, mã lỗi và tác động dữ liệu được cam kết giữ tương thích.

Nếu phiên bản mới cố ý thay đổi hành vi, quan hệ phải phản ánh thay đổi được phê duyệt. Không dùng metamorphic relation để buộc phiên bản mới giữ một hành vi đã bị thay thế.

## 10. Ví dụ 7: Kiểm tra tính idempotent của API

Idempotency là tính chất mà việc thực hiện lặp lại một thao tác trong điều kiện được định nghĩa không làm phát sinh thêm tác động ngoài dự kiến. Đây là một quan hệ hữu ích với API tạo giao dịch, đăng ký hoặc yêu cầu xử lý.

Giả sử API tạo đăng ký hỗ trợ khóa idempotency. Khi gửi cùng một request với cùng khóa trong thời hạn hỗ trợ, hệ thống phải trả kết quả nhất quán và chỉ tạo một đăng ký.

Có thể kiểm tra:

- Source input: request tạo đăng ký với khóa K.
- Transformation: gửi lại cùng request với cùng khóa K.
- Follow-up input: request lặp.
- Relation: số đăng ký được tạo không tăng thêm; kết quả tham chiếu tới cùng thao tác theo hợp đồng.

Không nên giả định mọi API POST đều idempotent. Chỉ áp dụng quan hệ khi API hoặc yêu cầu đã cam kết. Nếu dùng khóa khác, request thay đổi payload hoặc đã hết thời hạn idempotency, quan hệ có thể khác.

## 11. Thiết kế test case metamorphic đầy đủ

Một test case metamorphic cần mô tả cả hai lần chạy và cách kiểm tra quan hệ. Mẫu trường thông tin:

| Trường | Nội dung |
|---|---|
| Test ID | Mã test duy nhất |
| Requirement / Rule ID | Yêu cầu hoặc quy tắc nguồn |
| Mục tiêu | Hành vi hoặc bất biến cần xác minh |
| Source input | Dữ liệu đầu vào gốc |
| Transformation | Phép biến đổi và điều kiện áp dụng |
| Follow-up input | Dữ liệu sau biến đổi |
| Source output | Kết quả lần chạy gốc |
| Follow-up output | Kết quả lần chạy sau biến đổi |
| Metamorphic relation | Quan hệ giữa hai kết quả |
| Preconditions | Trạng thái, snapshot, cấu hình và miền dữ liệu |
| Tolerance | Sai số cho phép nếu có |
| Assertions | Các điều kiện cụ thể để đánh giá quan hệ |
| Evidence | Payload, phản hồi, log và dữ liệu so sánh |
| Cleanup | Cách khôi phục dữ liệu hoặc trạng thái |

Không phải mọi trường đều cần lưu trực tiếp trong một file test. Nhưng nhóm cần đủ thông tin để tái hiện phép biến đổi và xác minh quan hệ.

### 11.1. Ví dụ test case hoàn chỉnh

**TC-SUM-MR-01 — Hoán vị danh sách không làm thay đổi tổng**

- **Requirement ID:** REQ-REPORT-AGG-01.
- **Mục tiêu:** Xác minh phép tổng hợp tổng tiền không phụ thuộc thứ tự bản ghi.
- **Tiền điều kiện:** Hàm chỉ cộng các bản ghi hợp lệ; dữ liệu không thay đổi giữa hai lần chạy; không có tràn số.
- **Source input:** Danh sách các giá trị [120, 80, 50, 250].
- **Transformation:** Hoán vị danh sách thành [50, 250, 120, 80].
- **Source output:** Tổng trả về từ lần chạy đầu.
- **Follow-up output:** Tổng trả về từ lần chạy sau biến đổi.
- **Metamorphic relation:** Hai tổng bằng nhau.
- **Assertion:** Tổng source bằng tổng follow-up theo kiểu dữ liệu và độ chính xác được quy định.
- **Lỗi có thể phát hiện:** Bỏ sót phần tử do xử lý thứ tự, phụ thuộc trạng thái giữa các phần tử hoặc lỗi tổng hợp.
- **Bằng chứng:** Hai payload, hai kết quả và mã phiên bản hàm.

Ví dụ này không yêu cầu người kiểm thử tự ghi trước tổng đúng. Tuy nhiên, có thể bổ sung một tập nhỏ với expected value đã tính để kiểm tra oracle độc lập.

### 11.2. Ví dụ test với quan hệ không bất biến

**TC-REPORT-MR-02 — Thêm bản ghi hợp lệ làm tổng tăng đúng giá trị**

- **Mục tiêu:** Kiểm tra quan hệ giữa dữ liệu đầu vào và tổng doanh thu.
- **Source input:** Tập đơn L.
- **Transformation:** Thêm đơn r có giá trị 250.000 VND và trạng thái được tính doanh thu.
- **Follow-up input:** L cộng thêm r.
- **Metamorphic relation:** Doanh thu của L cộng r bằng doanh thu của L cộng 250.000 VND.
- **Tiền điều kiện:** Không trùng ID; hai lần chạy cùng bộ lọc, cùng snapshot cơ sở và cùng chính sách tính doanh thu.
- **Assertion:** Chênh lệch giữa hai tổng đúng bằng giá trị đơn r.
- **Bằng chứng:** Dữ liệu đơn r, điều kiện lọc và kết quả báo cáo hai lần chạy.

Nếu thêm đơn r làm thay đổi phân nhóm, thuế, chiết khấu hoặc điều kiện đủ ngưỡng, cần tính đến các tác động đó trong quan hệ. Không sử dụng công thức đơn giản nếu nghiệp vụ không bảo đảm tính cộng tuyến.

## 12. Quy trình tìm và xác nhận metamorphic relation

Có thể áp dụng quy trình sau:

1. **Xác định oracle khó:** chỉ ra phần đầu ra nào khó tính trước hoặc khó có dữ liệu chuẩn.
2. **Hiểu hợp đồng:** đọc yêu cầu, schema, quy tắc nghiệp vụ và miền dữ liệu.
3. **Tìm đặc tính ổn định:** xác định bất biến, tính đơn điệu, quan hệ cộng, quan hệ tương đương hoặc tính idempotent có căn cứ.
4. **Chọn phép biến đổi:** tạo thay đổi có kiểm soát và giữ đầu vào trong miền hợp lệ.
5. **Viết quan hệ:** mô tả rõ điều gì phải giống nhau, khác nhau hoặc nằm trong tolerance.
6. **Xác nhận giả định:** kiểm tra quan hệ với chủ sở hữu yêu cầu hoặc chuyên gia miền.
7. **Tạo source input:** chọn dữ liệu có thể tái hiện, đủ đại diện và có bằng chứng.
8. **Sinh follow-up input:** áp dụng transformation theo cách xác định.
9. **Chạy hệ thống:** giữ môi trường, cấu hình, phiên bản và trạng thái có thể so sánh.
10. **Đối chiếu:** đánh giá quan hệ giữa các đầu ra.
11. **Phân tích vi phạm:** xác định lỗi hệ thống, dữ liệu thay đổi, nhiễu ngẫu nhiên hoặc quan hệ sai.
12. **Lưu truy vết:** liên kết test với yêu cầu, quan hệ, phép biến đổi và rủi ro.

### 12.1. Xác nhận quan hệ trước khi đưa vào suite

Một quan hệ nghe có vẻ hợp lý vẫn có thể sai trong miền thực tế. Hãy kiểm tra:

- Quan hệ có được yêu cầu hoặc đặc tính toán học hỗ trợ không?
- Miền đầu vào có được xác định rõ không?
- Có trường hợp ngoại lệ nào làm quan hệ không còn đúng?
- Phép biến đổi có giữ dữ liệu hợp lệ không?
- Có thay đổi trạng thái hoặc thời gian giữa hai lần chạy không?
- Quan hệ có đủ mạnh để phát hiện lỗi liên quan không?
- Có thể tạo test nhỏ để kiểm tra quan hệ trước khi áp dụng trên dữ liệu lớn không?

Nếu không chứng minh được quan hệ, hãy ghi nó là giả thuyết khám phá thay vì dùng làm expected result chính thức.

## 13. Chọn source input và phép biến đổi

Source input cần đủ tốt để phép biến đổi tạo ra một trường hợp có ý nghĩa. Nếu đầu vào quá đơn giản, quan hệ có thể luôn đúng một cách tầm thường và không phát hiện lỗi.

Ví dụ, kiểm tra sắp xếp với danh sách chỉ có một phần tử không giúp phát hiện nhiều lỗi về thứ tự. Một danh sách có phần tử đảo thứ tự, giá trị trùng, giá trị biên và khóa phụ sẽ có giá trị cao hơn.

### 13.1. Đặc điểm của source input hữu ích

- Có đủ dữ liệu để kích hoạt hành vi mục tiêu.
- Đại diện cho lớp dữ liệu cần kiểm tra.
- Chứa các giá trị biên hoặc trường hợp đặc biệt khi cần.
- Có thể tái tạo và lưu lại.
- Không vi phạm tiền điều kiện của quan hệ.
- Không quá lớn đến mức khó phân tích nếu đang điều tra lỗi.

Có thể bắt đầu từ một seed input đã biết hợp lệ, sau đó tạo nhiều follow-up input bằng các transformation khác nhau.

### 13.2. Các nhóm phép biến đổi thường gặp

| Nhóm transformation | Ví dụ | Quan hệ có thể kiểm tra |
|---|---|---|
| Hoán vị | Đổi thứ tự phần tử trong danh sách | Kết quả bất biến theo thứ tự |
| Thêm hoặc bỏ dữ liệu | Thêm một bản ghi hợp lệ | Tổng hoặc số lượng thay đổi theo lượng đã thêm |
| Tỷ lệ hoặc đơn vị | Nhân các trọng số với hằng số dương | Kết quả tối ưu giữ thứ tự hoặc tỷ lệ theo đặc tính |
| Chuẩn hóa biểu diễn | Đổi chữ hoa/thường, khoảng trắng hoặc định dạng | Kết quả chuẩn hóa tương đương |
| Chia hoặc gộp | Chia tập dữ liệu thành các phần rồi tổng hợp | Kết quả gộp tương đương xử lý toàn bộ |
| Lặp thao tác | Gửi lại cùng request với cùng khóa | Tác động không tăng ngoài dự kiến |
| Chuyển đổi qua lại | Encode rồi decode | Bảo toàn thông tin được cam kết |
| Biến đổi ngữ nghĩa bảo toàn | Thay đổi ảnh hoặc văn bản nhỏ | Nhãn hoặc thuộc tính được cam kết giữ ổn định |

Mỗi transformation cần nêu rõ trường nào được phép thay đổi, trường nào phải giữ nguyên và cách tạo dữ liệu follow-up.

## 14. Kết hợp nhiều metamorphic relation

Một source input có thể hỗ trợ nhiều quan hệ. Ví dụ, với chức năng tổng hợp:

- Hoán vị bản ghi không đổi tổng.
- Chia dữ liệu thành hai nhóm rồi cộng tổng hai nhóm cho kết quả bằng tổng toàn bộ.
- Thêm bản ghi hợp lệ làm tổng tăng đúng giá trị.
- Thêm bản ghi bị loại theo trạng thái không làm tổng thay đổi.

Có thể tổ chức thành một nhóm test có chung fixture. Tuy nhiên, mỗi quan hệ cần assertion riêng và điều kiện áp dụng rõ.

### 14.1. Quan hệ kết hợp và quan hệ dây chuyền

Có thể áp dụng các transformation liên tiếp:

\[
x \rightarrow T_1(x) \rightarrow T_2(T_1(x))
\]

Nếu quan hệ cho phép, có thể kiểm tra đầu ra sau mỗi bước hoặc so sánh trực tiếp đầu ra cuối với đầu ra gốc. Ví dụ, hoán vị danh sách rồi đổi định dạng hiển thị có thể vẫn bảo toàn tập ID sau khi chuẩn hóa.

Không suy ra quan hệ dây chuyền một cách tự động. Nếu \(T_1\) hoặc \(T_2\) làm thay đổi điều kiện áp dụng của quan hệ, cần xác nhận lại.

### 14.2. Không để các phép biến đổi che lấp lỗi nhau

Nếu một follow-up input đồng thời đổi thứ tự, bỏ phần tử và thay đổi định dạng, khi quan hệ thất bại sẽ khó biết phép biến đổi nào gây lỗi. Trong giai đoạn thiết kế và điều tra ban đầu, nên thay đổi từng yếu tố. Chỉ kết hợp khi có mục tiêu kiểm tra tương tác và có thể giải thích kết quả.

## 15. Kiểm soát tính ngẫu nhiên và sai số

Một số hệ thống cho kết quả khác nhau giữa các lần chạy dù đầu vào giống nhau. Ví dụ:

- Mô hình học máy dùng sampling.
- Thuật toán tìm kiếm hoặc tối ưu có bước ngẫu nhiên.
- Hệ thống phân tán xử lý sự kiện theo lịch khác nhau.
- Dữ liệu thời gian thực thay đổi giữa hai lần truy vấn.

Nếu không kiểm soát các yếu tố này, một quan hệ đúng có thể bị đánh giá sai.

### 15.1. Cố định seed và cấu hình khi có thể

Với thuật toán có random seed, hãy cố định seed nếu mục tiêu là kiểm tra quan hệ xác định. Ghi lại:

- Seed.
- Phiên bản mô hình hoặc thuật toán.
- Cấu hình chạy.
- Dữ liệu phụ thuộc.
- Môi trường và thời điểm.
- Tham số sampling hoặc threshold.

Nếu sản phẩm được thiết kế để ngẫu nhiên, không nên ép đầu ra giống hệt nhau. Hãy xác định quan hệ thống kê phù hợp, chẳng hạn phân phối kết quả nằm trong giới hạn hoặc tỷ lệ thay đổi không vượt ngưỡng đã thống nhất.

### 15.2. Quan hệ thống kê

Với hệ thống ngẫu nhiên, có thể cần chạy lặp nhiều lần và so sánh phân phối thay vì một cặp đầu ra. Ví dụ, hai nhóm đầu vào tương đương về ngữ nghĩa có thể cần có tỷ lệ phân loại hoặc phân phối điểm tương tự trong một khoảng tin cậy được xác định.

Khi dùng cách này, cần nêu:

- Số lần chạy.
- Cách lấy mẫu.
- Chỉ số so sánh.
- Mức tin cậy hoặc ngưỡng chấp nhận.
- Cách xử lý outlier.
- Điều kiện môi trường và seed.

Không đặt ngưỡng thống kê tùy ý sau khi đã nhìn thấy kết quả. Ngưỡng phải xuất phát từ yêu cầu chất lượng hoặc được thống nhất trước.

### 15.3. Snapshot và trạng thái dùng chung

Hai lần chạy cần được so sánh trong điều kiện phù hợp. Nếu dữ liệu thay đổi giữa source và follow-up, quan hệ có thể bị vi phạm dù hệ thống hoạt động đúng.

Các cách kiểm soát:

- Dùng snapshot dữ liệu cố định.
- Tạo fixture riêng và reset giữa các lần chạy.
- Dùng cùng phiên bản cấu hình.
- Kiểm soát cache hoặc làm rõ thời điểm cache được cập nhật.
- Ghi nhận thời điểm và trạng thái hệ thống.
- Tránh chạy đồng thời test khác có thể sửa cùng dữ liệu.

## 16. Đánh giá kết quả khi quan hệ bị vi phạm

Khi metamorphic relation không được thỏa mãn, không nên lập tức kết luận lỗi nằm ở thuật toán. Có thể có nhiều nguyên nhân:

- Phần mềm xử lý sai.
- Phép biến đổi không hợp lệ hoặc vượt miền áp dụng.
- Quan hệ được định nghĩa sai.
- Dữ liệu hoặc trạng thái thay đổi giữa hai lần chạy.
- Nhiễu ngẫu nhiên vượt tolerance.
- Môi trường hoặc cấu hình khác nhau.
- Cache, eventual consistency hoặc thứ tự sự kiện ảnh hưởng.
- Assertion so sánh sai thuộc tính.

### 16.1. Quy trình điều tra

1. Lưu source input và follow-up input.
2. Lưu hai đầu ra nguyên gốc trước khi chuẩn hóa.
3. Xác minh transformation đã được áp dụng đúng.
4. Xác minh tiền điều kiện và miền dữ liệu.
5. Kiểm tra phiên bản, cấu hình, snapshot và trạng thái.
6. Tính lại quan hệ độc lập bằng script hoặc phép tính nhỏ nếu phù hợp.
7. Tái chạy trong điều kiện kiểm soát.
8. Xác định vi phạm có thể tái hiện và ảnh hưởng thực tế.
9. Ghi bug hoặc cập nhật giả thuyết.
10. Nếu quan hệ sai, sửa đặc tả test và lưu căn cứ.

### 16.2. Phân biệt lỗi quan hệ và sai khác hợp lệ

Ví dụ, hai lần chạy bộ tìm kiếm trả về các phần tử cùng mức liên quan nhưng thứ tự khác nhau. Nếu hợp đồng không cam kết thứ tự ổn định, đây có thể là sai khác hợp lệ. Nếu hợp đồng cam kết sắp xếp theo điểm và ID phụ, thứ tự khác nhau có thể là lỗi.

Test oracle phải xác định rõ thuộc tính nào cần so sánh: tập phần tử, thứ tự, số lượng, điểm số hay nội dung. Không so sánh toàn bộ phản hồi nếu chỉ một phần đầu ra được cam kết giữ nguyên.

## 17. Giới hạn của metamorphic testing

Metamorphic testing giúp giảm phụ thuộc vào expected output tuyệt đối, nhưng không chứng minh chương trình đúng trong mọi trường hợp.

Các giới hạn quan trọng:

- Một chương trình sai vẫn có thể thỏa mãn quan hệ được chọn.
- Quan hệ quá yếu có thể bỏ qua lỗi thực tế.
- Quan hệ sai hoặc thiếu điều kiện có thể tạo false positive.
- Phép biến đổi có thể đưa dữ liệu ra ngoài miền hợp lệ.
- Nhiều lần chạy làm tăng chi phí và thời gian.
- Hệ thống ngẫu nhiên hoặc phân tán cần kiểm soát nhiễu.
- Một quan hệ không bao phủ mọi yêu cầu hoặc mọi loại lỗi.
- Khó xác định tolerance hoặc ngưỡng thống kê nếu đặc tả chưa rõ.

### 17.1. Chương trình sai vẫn có thể thỏa quan hệ

Giả sử hàm tổng luôn trả về 0. Khi hoán vị đầu vào, kết quả vẫn không đổi. Test bất biến theo hoán vị sẽ Pass dù hàm tổng hoàn toàn sai.

Đây là lý do metamorphic testing cần được kết hợp với:

- Một số test có expected output được tính chính xác.
- Nhiều quan hệ độc lập có sức phát hiện khác nhau.
- Kiểm tra bất biến dữ liệu và hợp đồng.
- Test hồi quy cho lỗi đã biết.
- Phân lớp tương đương và giá trị biên.
- Đánh giá rủi ro và kết quả thực tế.

Không nên kết luận hệ thống đúng chỉ vì một metamorphic relation được thỏa mãn.

### 17.2. Quan hệ quá mạnh hoặc quá yếu

- **Quá mạnh:** yêu cầu đầu ra giống hệt trong khi hệ thống cho phép thứ tự hoặc điểm số khác nhau.
- **Quá yếu:** chỉ kiểm tra đầu ra không rỗng, không phát hiện mất dữ liệu hoặc sai nội dung.
- **Thiếu điều kiện:** không ghi snapshot, trạng thái hoặc miền giá trị nên quan hệ chỉ đúng trong một số trường hợp.
- **Không có oracle:** biến đổi được chọn nhưng không có căn cứ xác định quan hệ.

Hãy điều chỉnh quan hệ để so sánh đúng thuộc tính được cam kết và đủ mạnh để phát hiện loại lỗi cần tìm.

## 18. Truy vết metamorphic test với yêu cầu và rủi ro

Một metamorphic test cần liên kết được với yêu cầu hoặc đặc tính mà nó bảo vệ. Ma trận truy vết có thể ghi:

| Requirement / Rule ID | Metamorphic relation | Transformation | Test ID | Rủi ro |
|---|---|---|---|---|
| REQ-SORT-01 | Hoán vị đầu vào không đổi thứ tự kết quả theo khóa | Permute list | TC-SORT-MR-01 | Sắp xếp không ổn định |
| REQ-REPORT-01 | Hoán vị bản ghi không đổi tổng | Permute records | TC-SUM-MR-01 | Bỏ sót hoặc phụ thuộc thứ tự |
| REQ-REPORT-02 | Thêm đơn hợp lệ làm tổng tăng đúng amount | Add valid record | TC-REPORT-MR-02 | Tính sai tổng hoặc đếm trùng |
| REQ-SEARCH-03 | Trang ghép lại tương đương kết quả đầy đủ | Paginate snapshot | TC-SEARCH-MR-01 | Mất hoặc lặp bản ghi |
| REQ-API-04 | Request lặp cùng khóa không tạo tác động thêm | Repeat request | TC-IDEMP-MR-01 | Tạo giao dịch trùng |

Các ID trong bảng là ví dụ. Dự án thực tế phải dùng ID yêu cầu và quy tắc đã tồn tại. Nếu quan hệ xuất phát từ một đặc tính kỹ thuật thay vì yêu cầu sản phẩm, hãy liên kết tới hợp đồng thành phần, tiêu chuẩn hoặc quyết định thiết kế tương ứng.

### 18.1. Lưu phiên bản quan hệ và phép biến đổi

Khi thay đổi quy tắc, một quan hệ có thể không còn đúng. Vì vậy, cần lưu:

- Phiên bản yêu cầu hoặc hợp đồng.
- Mô tả metamorphic relation.
- Phiên bản transformation hoặc mã tạo dữ liệu.
- Miền áp dụng và ngoại lệ.
- Tolerance hoặc ngưỡng thống kê.
- Phiên bản hệ thống được kiểm tra.
- Kết quả source và follow-up.
- Lý do cập nhật hoặc loại bỏ quan hệ.

Điều này giúp người khác hiểu vì sao test được tạo và có thể tái hiện kết quả trong tương lai.

## 19. Checklist thiết kế metamorphic test

Trước khi đưa test vào suite, hãy kiểm tra:

- Có xác định được vấn đề oracle của chức năng không?
- Quan hệ được lấy từ yêu cầu, hợp đồng hoặc đặc tính có căn cứ không?
- Miền đầu vào và tiền điều kiện đã rõ chưa?
- Phép biến đổi có giữ dữ liệu hợp lệ không?
- Source input và follow-up input có thể tái hiện không?
- Quan hệ mô tả rõ đầu ra cần giống, khác hoặc nằm trong tolerance nào không?
- Có kiểm soát snapshot, trạng thái, seed và cấu hình không?
- Assertion có đủ mạnh để phát hiện lỗi mục tiêu không?
- Có xem xét ngoại lệ như tie-breaker, làm tròn, cache và dữ liệu đồng thời không?
- Có test oracle thông thường để kiểm tra một số trường hợp không?
- Test có liên kết tới yêu cầu, quy tắc hoặc rủi ro không?
- Bằng chứng của cả hai lần chạy có được lưu không?

Nếu chưa trả lời được các câu hỏi quan trọng, hãy giữ quan hệ ở trạng thái giả thuyết và làm rõ trước khi coi nó là tiêu chí Pass/Fail.

## 20. Những sai sót thường gặp

**Cho rằng metamorphic testing không cần oracle:** Phương pháp này vẫn cần oracle, nhưng oracle là quan hệ giữa nhiều lần chạy. Hãy xác định quan hệ có căn cứ.

**Nhầm transformation với expected relation:** Biến đổi đầu vào không tự xác định kết quả. Hãy ghi riêng phép biến đổi và quan hệ đầu ra.

**Yêu cầu đầu ra luôn giống nhau:** Một số chức năng chỉ bảo đảm tập kết quả, thứ tự một phần hoặc giá trị trong tolerance. Hãy so sánh đúng thuộc tính được cam kết.

**Dùng phép biến đổi ngoài miền hợp lệ:** Quan hệ có thể không còn đúng khi dữ liệu vượt miền. Hãy xác định điều kiện áp dụng.

**Không kiểm soát dữ liệu thay đổi giữa hai lần chạy:** Snapshot khác nhau có thể làm quan hệ thất bại giả. Hãy dùng fixture hoặc snapshot ổn định.

**Đặt tolerance tùy ý:** Ngưỡng quá rộng che lỗi; ngưỡng quá hẹp tạo false positive. Hãy căn cứ vào yêu cầu độ chính xác và đặc tính hệ thống.

**Chỉ dùng một quan hệ:** Chương trình sai vẫn có thể thỏa một bất biến yếu. Hãy kết hợp nhiều quan hệ và test có expected value cụ thể.

**Không kiểm tra phần tử trùng hoặc bị mất:** Hai tổng có thể bằng nhau dù danh sách sai. Hãy bổ sung quan hệ bảo toàn số lượng và định danh khi phù hợp.

**Bỏ qua ngẫu nhiên và bất đồng bộ:** Kết quả có thể thay đổi hợp lệ giữa các lần chạy. Hãy cố định seed, snapshot hoặc dùng tiêu chí thống kê đã thống nhất.

**Không ghi lại source và follow-up input:** Không thể tái hiện quan hệ thất bại nếu thiếu một trong hai đầu vào. Hãy lưu cả hai cùng cấu hình và đầu ra.

**Đồng nhất Pass của quan hệ với tính đúng toàn hệ thống:** Một quan hệ chỉ bảo vệ một đặc tính. Hãy báo cáo phạm vi và rủi ro còn lại.

## Kết luận

Metamorphic testing giúp kiểm tra những hệ thống khó có expected output chính xác cho từng đầu vào bằng cách xác định quan hệ giữa kết quả của nhiều lần chạy. Người thiết kế cần chọn source input, phép biến đổi và follow-up input có kiểm soát; xác định quan hệ đầu ra từ yêu cầu hoặc đặc tính có căn cứ; rồi kiểm tra điều kiện áp dụng, tolerance, trạng thái và bằng chứng. Khi kết hợp với test oracle truyền thống, phân lớp tương đương, giá trị biên, kiểm thử theo rủi ro và truy vết yêu cầu, phương pháp này mở rộng khả năng phát hiện lỗi mà không phải tự tính trước mọi kết quả phức tạp.
