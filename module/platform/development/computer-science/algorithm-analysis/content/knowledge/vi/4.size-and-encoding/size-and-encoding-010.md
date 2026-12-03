# Phân biệt tham số cố định, tham số thay đổi và dữ liệu nghiệp vụ

Khi phân tích một thuật toán, cần xác định rõ đại lượng nào được giữ cố định, đại lượng nào thay đổi theo quy mô đầu vào và phần nào là dữ liệu thực tế mà thuật toán xử lý. Ba nhóm này có liên quan nhưng không đồng nhất. Nếu nhầm lẫn, ta có thể chọn sai biến đầu vào, bỏ qua chi phí quan trọng hoặc đưa ra kết luận tiệm cận không phản ánh workload thật.

Ví dụ, một chương trình xử lý đơn hàng có thể nhận một danh sách gồm \(n\) đơn. Số đơn \(n\) là tham số quy mô. Số lõi CPU hoặc kích thước khối I/O có thể được xem là cố định trong một mô hình phần cứng cụ thể. Mã sản phẩm, giá bán, thời điểm đặt hàng và địa chỉ giao hàng là dữ liệu nghiệp vụ. Giá trị của các trường này có thể ảnh hưởng đến nhánh xử lý, thứ tự sắp xếp hoặc kích thước dữ liệu, nhưng bản thân từng giá trị không tự động trở thành tham số quy mô.

## 1. Ba nhóm đại lượng cần phân biệt

### Tham số cố định

**Tham số cố định** là đại lượng được giữ nguyên trong phạm vi một phép phân tích hoặc một nhóm lần chạy đang xét. Nó có thể là hằng số do thuật toán quy định, cấu hình do hệ thống chọn hoặc đặc điểm của môi trường thực thi.

Ví dụ:

- Một thuật toán dùng ngưỡng \(c=32\) để chuyển từ sắp xếp chèn sang sắp xếp trộn.
- Một hệ thống chạy trên máy có kích thước từ máy là \(w=64\) bit.
- Mô hình bộ nhớ ngoài giả định mỗi khối có \(B\) phần tử và RAM chứa được \(M\) phần tử.
- Chương trình xử lý mỗi bản ghi có một số trường cố định theo schema hiện tại.
- Một benchmark cố định số luồng \(p=8\) để so sánh các lần chạy.

Trong phân tích tiệm cận, các đại lượng này thường được giữ cố định khi kích thước đầu vào tăng. Hệ số không đổi có thể bị lược bỏ khi dùng ký pháp \(O\), \(\Theta\) hoặc \(\Omega\). Chẳng hạn, \(5n+20\) thuộc \(\Theta(n)\) nếu 5 và 20 không thay đổi theo \(n\).

Tuy nhiên, “cố định” luôn phụ thuộc phạm vi. Số lõi CPU có thể được giữ cố định khi phân tích thuật toán trên một máy, nhưng trở thành tham số thay đổi \(p\) khi so sánh các cấu hình song song. Kích thước khối \(B\) có thể cố định trong một thiết bị, nhưng cần được đưa vào mô hình khi so sánh nhiều tầng lưu trữ hoặc nhiều thiết bị.

### Tham số thay đổi

**Tham số thay đổi** là đại lượng có thể thay đổi giữa các đầu vào, workload hoặc cấu hình được so sánh. Nó thường mô tả kích thước, cấu trúc hoặc khối lượng công việc.

Một số tham số thường gặp:

| Ký hiệu | Ý nghĩa | Ví dụ |
|---|---|---|
| \(n\) | Số phần tử hoặc bản ghi | Số đơn hàng cần xử lý |
| \(m\) | Kích thước của đầu vào hoặc tập dữ liệu thứ hai trong bài toán có nhiều đầu vào | Số phần tử của mảng thứ hai khi so sánh hoặc ghép hai mảng |
| \(V\) | Số đỉnh của đồ thị | Số nút trong mạng |
| \(E\) | Số cạnh của đồ thị | Số liên kết giữa các nút |
| \(k\) | Số truy vấn hoặc số thao tác | Số lần tìm kiếm trên cùng dữ liệu |
| \(u\) | Số lần cập nhật | Số đơn hàng được sửa trong một phiên |
| \(L\) | Độ dài chuỗi hoặc bản ghi | Số ký tự trong tên sản phẩm |
| \(b\) | Số bit cần để biểu diễn một số nguyên | Độ dài bit của số đầu vào |
| \(p\) | Số bộ xử lý hoặc luồng tham gia | Số lõi dùng để chạy song song |

Không phải bài toán nào cũng cần tất cả tham số. Ta chọn những đại lượng thực sự làm chi phí thay đổi.

### Dữ liệu nghiệp vụ

**Dữ liệu nghiệp vụ** là nội dung thực tế được thuật toán xử lý theo ý nghĩa của ứng dụng. Ví dụ trong hệ thống bán hàng:

- Mã đơn hàng, mã khách hàng và mã sản phẩm.
- Giá, số lượng, thuế và chiết khấu.
- Thời điểm đặt hàng và trạng thái giao hàng.
- Địa chỉ, khu vực và phương thức vận chuyển.

Các giá trị này quyết định kết quả nghiệp vụ. Chẳng hạn, giá và số lượng quyết định tổng tiền; trạng thái đơn hàng quyết định bước xử lý tiếp theo. Nhưng khi phân tích độ phức tạp, ta thường cần chuyển chúng thành những đại lượng đo được như số bản ghi \(n\), tổng số byte \(S\), số mã sản phẩm phân biệt \(d\), số truy vấn \(k\), hoặc độ dài tối đa \(L_{\max}\).

Một giá trị nghiệp vụ cụ thể không phải lúc nào cũng là tham số phân tích. Ví dụ, mã đơn hàng “DH-2026-001” là dữ liệu; độ dài chuỗi mã hoặc số lượng mã cần tra cứu mới có thể là tham số ảnh hưởng đến chi phí.

## 2. “Cố định” và “thay đổi” phụ thuộc phạm vi phân tích

Một đại lượng không có bản chất cố định trong mọi tình huống. Nó chỉ cố định khi ta nêu rõ phạm vi đang giữ nó không đổi.

Xét một thuật toán tìm kiếm:

- Nếu phân tích trên một máy cụ thể, số lõi CPU \(p\), kích thước cache và tốc độ bộ nhớ có thể được giữ cố định.
- Nếu phân tích khả năng mở rộng song song, \(p\) phải được xem là tham số thay đổi.
- Nếu chỉ xét mảng có phần tử 64 bit, độ rộng phần tử có thể được giữ cố định.
- Nếu xử lý số nguyên độ dài tùy ý, số bit \(b\) phải được đưa vào mô hình.
- Nếu mọi tên sản phẩm có độ dài tối đa 40 ký tự theo schema, độ dài đó có thể được xem là bị chặn bởi hằng số.
- Nếu dữ liệu văn bản không có giới hạn độ dài, cần xét độ dài chuỗi hoặc số byte.

Do đó, trước khi viết hàm chi phí, hãy nói rõ điều kiện thí nghiệm hoặc mô hình: phần cứng nào, kiểu dữ liệu nào, giới hạn nào và loại workload nào.

Một tham số có thể được giữ cố định trong một phép so sánh nhưng cần trở thành biến trong phép so sánh khác. Điều quan trọng là không âm thầm thay đổi phạm vi giữa chừng.

## 3. Chọn tham số quy mô phù hợp với cấu trúc đầu vào

Không phải lúc nào \(n\), số lượng phần tử, cũng mô tả đủ kích thước đầu vào. Cần chọn tham số phù hợp với cấu trúc dữ liệu và thao tác thuật toán.

**Mảng hoặc danh sách.** \(n\) thường là số phần tử. Nếu mỗi phần tử có kích thước thay đổi, cần thêm tổng số byte \(S\), độ dài chuỗi lớn nhất hoặc tổng độ dài các trường.

**Đồ thị.** Thường cần cả \(V\) và \(E\). Một đồ thị có nhiều đỉnh nhưng ít cạnh có thể có chi phí khác đồ thị có cùng số đỉnh nhưng rất nhiều cạnh. Ví dụ, duyệt đồ thị bằng danh sách kề thường có thời gian \(O(V+E)\).

**Ma trận.** Với ma trận có \(r\) hàng và \(c\) cột, số phần tử là \(rc\). Nếu ma trận vuông thì \(r=c=n\), có thể viết \(O(n^2)\). Với ma trận chữ nhật, giữ riêng \(r\) và \(c\) thường chính xác hơn.

**Chuỗi.** Độ dài có thể được đo bằng số ký tự, số code point hoặc số byte sau mã hóa. Các đơn vị này không luôn bằng nhau. Nếu phép so sánh chuỗi có thể phải đọc đến cuối chuỗi, độ dài chuỗi cũng ảnh hưởng chi phí.

**Số nguyên lớn.** Giá trị số học và độ dài biểu diễn là hai đại lượng khác nhau. Trong mô hình tính theo bit, cần dùng số bit \(b\), không thể mặc định mọi phép toán trên số nguyên lớn đều có chi phí hằng số.

**Chuỗi truy vấn.** Nếu một tập dữ liệu được truy vấn nhiều lần, cần thêm số truy vấn \(k\), số cập nhật \(u\), hoặc số truy vấn theo từng loại. Chi phí tiền xử lý và chi phí của một truy vấn phải được tính riêng.

Ví dụ, với bài toán xử lý \(n\) đơn hàng, mỗi đơn có một mô tả văn bản, có thể cần các tham số:

- \(n\): số đơn hàng.
- \(S\): tổng số byte của tất cả trường văn bản.
- \(L_{\max}\): độ dài byte lớn nhất của một trường.
- \(d\): số mã sản phẩm phân biệt.
- \(k\): số truy vấn tra cứu.
- \(u\): số cập nhật trong khoảng thời gian phục vụ.

Không nhất thiết đưa tất cả vào mọi công thức. Ta chỉ giữ những đại lượng có ảnh hưởng đến thuật toán đang xét.

## 4. Dữ liệu nghiệp vụ ảnh hưởng chi phí thông qua đặc điểm nào?

Dữ liệu nghiệp vụ có thể làm thay đổi đường đi thực thi hoặc lượng công việc ngay cả khi số lượng bản ghi \(n\) giữ nguyên.

Ví dụ, hai danh sách đơn hàng có cùng 10.000 bản ghi nhưng có thể khác nhau ở:

- Tỷ lệ đơn bị hủy.
- Số lượng khách hàng phân biệt.
- Mức độ trùng lặp mã sản phẩm.
- Độ dài trung bình của địa chỉ.
- Tỷ lệ đơn có khuyến mãi.
- Mức độ tập trung của đơn hàng theo khu vực.

Nếu thuật toán có nhánh xử lý riêng cho đơn bị hủy, tỷ lệ đơn hủy có thể ảnh hưởng thời gian thực tế. Nếu chương trình gom đơn theo mã sản phẩm, số mã phân biệt \(d\) và mức độ trùng lặp có thể ảnh hưởng kích thước cấu trúc nhóm. Nếu phải chuẩn hóa địa chỉ, tổng số byte văn bản \(S\) và phân bố độ dài chuỗi ảnh hưởng lượng dữ liệu cần đọc.

Ta có thể mô tả workload bằng một vector tham số:

\[
\mathbf{x} = (n, S, d, k, u)
\]

Một mô hình chi phí có thể có dạng:

\[
T(\mathbf{x}) =
T(n,S,d,k,u)
\]

Đây là cách thể hiện rằng chi phí phụ thuộc nhiều chiều. Khi cần đơn giản hóa, có thể cố định một số thành phần và phân tích theo các thành phần còn lại. Nhưng phải ghi rõ giả định đó.

Không nên dùng một con số như \(n\) để đại diện cho mọi đặc điểm dữ liệu nếu các trường có kích thước rất khác nhau hoặc thuật toán phải xử lý nội dung của chúng.

## 5. Ví dụ: xử lý danh sách đơn hàng

Giả sử hệ thống nhận danh sách đơn hàng và cần tính tổng tiền, nhóm theo khách hàng rồi trả lời các truy vấn tra cứu.

Một mô hình dữ liệu minh họa:

~~~python
def process_orders(orders, tax_rate):
    totals = {}
    for order in orders:
        customer_id = order["customer_id"]
        amount = order["unit_price"] * order["quantity"]
        amount *= (1 + tax_rate)
        totals[customer_id] = totals.get(customer_id, 0) + amount
    return totals
~~~

Trong phạm vi phân tích một phiên chạy:

- \(n = len(orders)\) là tham số thay đổi theo số đơn hàng.
- **tax_rate** là tham số cấu hình hoặc dữ liệu nghiệp vụ tùy cách hệ thống sử dụng. Nếu cùng một mức thuế áp dụng cho toàn bộ phiên, ta có thể giữ nó cố định trong phân tích.
- **customer_id**, **unit_price** và **quantity** là các giá trị nghiệp vụ của từng đơn.
- \(d\) là số khách hàng phân biệt xuất hiện trong danh sách; nó quyết định số khóa khác nhau trong bảng tổng hợp.
- Kích thước chuỗi của mã khách hàng có thể ảnh hưởng chi phí băm và so sánh nếu mã có độ dài thay đổi.

Nếu phép băm và các phép toán số học được xem có chi phí hằng số trong mô hình đơn giản, vòng lặp có chi phí kỳ vọng \(O(n)\), còn bảng **totals** cần \(O(d)\) bộ nhớ. Vì \(d\leq n\), bộ nhớ phụ tối đa là \(O(n)\).

Nếu mã khách hàng là chuỗi có độ dài thay đổi, mô hình chi tiết hơn cần tính tổng độ dài các mã được băm hoặc so sánh. Nếu số tiền là số nguyên lớn với độ dài bit thay đổi, phép nhân và phép cộng cũng có thể không còn là thao tác hằng số.

Ví dụ này cho thấy cùng một đoạn mã có thể được phân tích bằng mô hình đơn giản hoặc mô hình chi tiết hơn. Việc lựa chọn phụ thuộc kiểu dữ liệu, giới hạn nghiệp vụ và câu hỏi hiệu năng cần trả lời.

## 6. Giá trị số và kích thước biểu diễn không giống nhau

Một lỗi thường gặp là dùng độ lớn của số làm kích thước đầu vào mà quên rằng máy tính lưu số dưới dạng bit.

Với số nguyên không âm \(x\), số bit cần thiết để biểu diễn là:

\[
b = \lfloor \log_2 x \rfloor + 1
\]

với \(x>0\). Số 1.000.000 có giá trị lớn hơn 100, nhưng cả hai có thể được lưu trong cùng một kiểu số nguyên 32 bit. Trong mô hình word-RAM với từ máy đủ chứa chúng, phép cộng có thể được xem là \(O(1)\). Với số nguyên độ dài tùy ý, số bit \(b\) tăng theo giá trị và phép toán phải xử lý nhiều bit hơn.

Ví dụ:

- Cộng hai số nguyên có \(b\) bit thường cần \(O(b)\) thời gian trong mô hình bit cơ bản.
- Nhân hai số nguyên lớn có chi phí phụ thuộc thuật toán nhân và độ dài bit.
- So sánh hai số nguyên lớn có thể cần xem nhiều bit nếu các bit cao giống nhau.

Do đó, khi thuật toán xử lý số tiền, số định danh lớn, số đếm tích lũy hoặc số nguyên mật mã, cần xem xét giới hạn biểu diễn và mô hình số học.

Nếu miền nghiệp vụ đảm bảo giá trị luôn nằm trong kiểu 64 bit, ta có thể nêu rõ giả định và dùng mô hình phù hợp. Nếu giá trị không có giới hạn độ dài, nên đưa \(b\) vào phân tích.

## 7. Chuỗi và bản ghi có kích thước thay đổi

Một bản ghi nghiệp vụ thường gồm nhiều trường có độ dài khác nhau. Đếm số bản ghi \(n\) chưa chắc phản ánh lượng dữ liệu cần xử lý.

Giả sử có \(n\) chuỗi với độ dài byte lần lượt là \(L_1,L_2,\ldots,L_n\). Tổng lượng dữ liệu văn bản là:

\[
S = \sum_{i=1}^{n} L_i
\]

Nếu thuật toán đọc toàn bộ nội dung một lần, chi phí đọc tối thiểu thường tăng theo \(S\), tức \(O(S)\). Nếu chỉ đếm số chuỗi, hai bộ dữ liệu có cùng \(n\) nhưng độ dài khác nhau có thể bị xem như tương đương dù lượng công việc rất khác.

Cũng cần phân biệt:

- Số byte sau mã hóa, chẳng hạn UTF-8.
- Số code point Unicode.
- Số ký tự mà người dùng nhìn thấy, có thể gồm nhiều code point kết hợp.

Một chuỗi tiếng Việt có dấu có thể dùng nhiều byte cho một ký tự hiển thị. Vì vậy, nếu chi phí liên quan đến đọc, ghi, truyền hoặc cấp phát bộ nhớ, số byte thường là đại lượng hữu ích. Nếu thuật toán xử lý theo code point, số code point lại phù hợp hơn.

Với bản ghi có các trường cố định, kích thước bản ghi có thể được xem là hằng số. Với bản ghi có trường văn bản hoặc mảng con tùy độ dài, cần mô hình hóa kích thước biến thiên.

## 8. Khi tham số cố định trở thành tham số thay đổi

Một số cấu hình thường được coi là hằng số trong phân tích cơ bản, nhưng có thể cần đưa vào mô hình khi câu hỏi thay đổi.

| Đại lượng | Có thể xem là cố định khi... | Nên xem là tham số thay đổi khi... |
|---|---|---|
| Số lõi \(p\) | Đo trên cùng một máy | So sánh khả năng mở rộng song song |
| Kích thước khối \(B\) | Phân tích trên cùng thiết bị lưu trữ | So sánh thiết bị hoặc mô hình I/O |
| Kích thước từ \(w\) | Giả định một kiến trúc cố định | So sánh kiến trúc hoặc số học độ rộng khác nhau |
| Ngưỡng \(c\) | Thuật toán dùng một ngưỡng cấu hình cố định | Tối ưu hoặc thử nhiều ngưỡng |
| Số trường bản ghi | Schema không đổi | Schema có số trường thay đổi |
| Độ dài chuỗi tối đa | Bị giới hạn bởi hợp đồng dữ liệu | Dữ liệu văn bản không có giới hạn cố định |

Ví dụ, trong thuật toán song song có thời gian phụ thuộc \(p\), nếu \(p\) cố định thì ta có thể chỉ phân tích theo \(n\). Nhưng nếu mục tiêu là tìm cách tăng tốc khi thêm lõi, cần giữ cả \(n\) và \(p\) trong công thức.

Tương tự, mô hình I/O thường dùng \(B\) và \(M\) để biểu diễn số phần tử trong một khối và sức chứa bộ nhớ trong. Nếu bỏ qua chúng, ta có thể không giải thích được vì sao hai máy với cùng \(n\) nhưng số lần đọc ghi khối rất khác nhau.

## 9. Biểu diễn hàm chi phí với nhiều tham số

Khi có nhiều tham số thay đổi, nên viết hàm chi phí theo đúng các chiều liên quan thay vì ép tất cả thành một biến \(n\).

Một số ví dụ:

- Duyệt đồ thị: \(T(V,E)=O(V+E)\).
- Nhân ma trận \(r\times c\) với ma trận \(c\times q\) theo cách cơ bản: \(O(rcq)\).
- Tiền xử lý dữ liệu \(n\) phần tử rồi trả lời \(k\) truy vấn: \(T(n,k)=P(n)+kQ(n)\).
- Đọc toàn bộ \(n\) bản ghi có tổng kích thước \(S\) byte: chi phí I/O tối thiểu phụ thuộc \(S\), ngoài chi phí xử lý từng bản ghi.
- Xử lý số nguyên lớn: chi phí có thể phụ thuộc số bit \(b\), không chỉ giá trị số học.

Nếu các tham số có quan hệ, cần nêu quan hệ đó. Chẳng hạn, đồ thị đơn vô hướng có \(E=O(V^2)\), nhưng đồ thị thưa có thể có \(E=O(V)\). Không nên tự động thay \(E\) bằng \(V^2\) nếu bài toán không giả định đồ thị dày.

Tương tự, nếu mỗi bản ghi có kích thước tối đa \(L_{\max}\), tổng kích thước \(S\) thỏa:

\[
S \leq nL_{\max}
\]

Nếu \(L_{\max}\) là hằng số trong mô hình, \(S=O(n)\). Nếu \(L_{\max}\) cũng tăng theo đầu vào, cần giữ nó như một tham số riêng.

## 10. Cách chọn tham số cho một bài phân tích

Có thể thực hiện theo các bước sau:

1. **Xác định đầu vào mà thuật toán nhận.** Đó là mảng, đồ thị, ma trận, chuỗi, số nguyên lớn, bản ghi nghiệp vụ hay một chuỗi truy vấn?
2. **Đếm cấu trúc chính.** Ghi số phần tử, số đỉnh/cạnh, số trường, số byte, số truy vấn hoặc số cập nhật.
3. **Tìm các đặc điểm dữ liệu làm thay đổi đường đi.** Ví dụ, số giá trị phân biệt, tỷ lệ trùng lặp, dữ liệu đã sắp xếp hay độ dài chuỗi.
4. **Xác định cấu hình được giữ cố định.** Nêu rõ kiểu số, word size, kích thước khối, số lõi, ngưỡng và giới hạn schema.
5. **Chọn mô hình chi phí.** Dùng RAM, bit, I/O, truyền thông hoặc mô hình song song tùy câu hỏi.
6. **Viết hàm chi phí theo các tham số liên quan.** Không loại bỏ một biến chỉ vì công thức nhiều chiều khó đọc.
7. **Nêu giả định khi rút gọn.** Nếu giữ \(B\), \(p\) hoặc \(L_{\max}\) cố định, hãy ghi rõ để người đọc hiểu phạm vi kết luận.

Ví dụ, thay vì chỉ viết “thuật toán xử lý đơn hàng có độ phức tạp \(O(n)\)”, có thể nói rõ: “Với \(n\) đơn hàng, số trường cố định, mã khách hàng có độ dài bị chặn và phép băm có chi phí kỳ vọng hằng số, thời gian tổng hợp là \(O(n)\); bảng kết quả dùng \(O(d)\) bộ nhớ với \(d\) là số khách hàng phân biệt.”

Câu thứ hai dài hơn nhưng cho biết chính xác kết luận dựa trên giả định nào.

## 11. Những nhầm lẫn thường gặp

**Coi mọi đối số của hàm là tham số quy mô.** Một hàm có thể nhận danh sách đơn hàng, mức thuế và loại tiền. Không phải mọi đối số đều tăng cùng kích thước đầu vào. Số đơn có thể là tham số quy mô; thuế suất và loại tiền có thể được giữ cố định trong một workload.

**Coi mọi giá trị nghiệp vụ là hằng số.** Giá bán, mã khách hàng và trạng thái đơn thay đổi giữa các bản ghi. Chúng có thể ảnh hưởng kết quả, nhánh xử lý, độ dài biểu diễn hoặc phân bố dữ liệu.

**Chỉ dùng số lượng phần tử.** Với chuỗi và bản ghi có độ dài thay đổi, số phần tử không mô tả hết lượng byte cần đọc, so sánh hoặc truyền.

**Giữ một tham số cố định mà không nói rõ.** Kết luận theo \(n\) có thể đúng trên cùng một máy nhưng không giải thích được thay đổi khi tăng số lõi hoặc đổi kích thước khối.

**Nhầm giá trị số với độ dài bit.** Một số có giá trị lớn không nhất thiết làm phép toán tăng chi phí nếu kiểu máy có độ rộng cố định; ngược lại, số nguyên độ dài tùy ý cần mô hình theo số bit.

**Gộp nhiều tham số không có quan hệ thành một biến.** Nếu \(V\) và \(E\) có thể thay đổi độc lập trong miền đang xét, biểu thức \(O(V+E)\) có ý nghĩa rõ hơn việc thay cả hai bằng \(O(n^2)\) mà không nêu giả định.

**Bỏ qua phân bố dữ liệu.** Hai tập dữ liệu có cùng kích thước có thể tạo ra thời gian thực tế khác nhau nếu thuật toán dừng sớm, xử lý nhánh khác nhau hoặc tận dụng cấu trúc đã có.

## 12. Đo thực nghiệm để kiểm tra giả định về tham số

Phân tích lý thuyết chỉ hữu ích khi các tham số và giả định phản ánh workload. Khi benchmark, nên thay đổi từng tham số có chủ đích:

- Tăng \(n\) trong khi giữ nguyên độ dài bản ghi và cấu hình máy.
- Giữ \(n\) cố định nhưng tăng tổng số byte \(S\) bằng cách dùng chuỗi dài hơn.
- Giữ số bản ghi không đổi nhưng thay đổi số giá trị phân biệt \(d\) hoặc tỷ lệ trùng lặp.
- Tăng số truy vấn \(k\) để xem chi phí tiền xử lý được phân bổ ra sao.
- Thay đổi số cập nhật \(u\) để đo chi phí duy trì chỉ mục.
- Giữ dữ liệu và \(n\) cố định nhưng thay đổi số lõi \(p\) nếu đang đánh giá song song.

Không nên thay đổi tất cả các đại lượng cùng lúc rồi quy nguyên nhân cho một tham số. Một thiết kế benchmark tốt giúp tách ảnh hưởng của từng yếu tố.

Khi báo cáo, ghi rõ:

- Tham số nào được thay đổi và tham số nào được giữ cố định.
- Đơn vị đo của mỗi tham số: phần tử, byte, bit, truy vấn, đỉnh/cạnh hoặc lõi.
- Phân bố dữ liệu nghiệp vụ và cách tạo dữ liệu.
- Mô hình chi phí được dùng để diễn giải kết quả.
- Thời gian, bộ nhớ, I/O hoặc lượng truyền dữ liệu được đo.

Nếu dữ liệu sản xuất có phân bố khác dữ liệu thử nghiệm, kết quả benchmark có thể không đại diện cho hành vi thực tế. Vì vậy, nên chọn dữ liệu kiểm thử phản ánh các trường hợp thường gặp và các trường hợp biên có ý nghĩa.

## 13. Tự kiểm tra

**Câu 1.** Một hàm xử lý danh sách \(n\) đơn hàng với mức thuế cố định. Đại lượng nào là tham số quy mô và đại lượng nào có thể được giữ cố định trong một phiên chạy?

**Gợi ý:** \(n\) là tham số quy mô. Mức thuế có thể giữ cố định nếu áp dụng đồng nhất trong phiên và không được tối ưu như một chiều workload.

**Câu 2.** Hai tập dữ liệu đều có 10.000 bản ghi, nhưng một tập có tên sản phẩm ngắn và tập kia có mô tả rất dài. Vì sao \(n\) có thể chưa đủ để mô tả chi phí?

**Gợi ý:** Tổng số byte \(S\), độ dài chuỗi và chi phí đọc, so sánh hoặc truyền văn bản có thể khác nhau đáng kể.

**Câu 3.** Khi phân tích duyệt đồ thị, vì sao thường phải giữ cả \(V\) và \(E\)?

**Gợi ý:** Số đỉnh và số cạnh có thể thay đổi độc lập trong nhiều loại đồ thị; duyệt bằng danh sách kề thường cần \(O(V+E)\).

**Câu 4.** Kích thước khối \(B\) là hằng số hay tham số thay đổi?

**Gợi ý:** Nó có thể là hằng số khi phân tích trên một thiết bị cố định, nhưng là tham số thay đổi khi so sánh nhiều thiết bị hoặc cấu hình I/O.

**Câu 5.** Một số nguyên có giá trị rất lớn có nhất thiết làm phép cộng tốn thời gian tăng theo giá trị đó không?

**Gợi ý:** Không nhất thiết. Với kiểu số nguyên độ rộng cố định, phép cộng thường được mô hình hóa là \(O(1)\). Với số nguyên độ dài tùy ý, chi phí phụ thuộc số bit \(b\).

**Câu 6.** Một benchmark thay đổi đồng thời \(n\), độ dài chuỗi và số lõi CPU. Vì sao khó kết luận yếu tố nào làm thời gian thay đổi?

**Gợi ý:** Nhiều tham số thay đổi cùng lúc nên không thể tách ảnh hưởng của từng yếu tố. Cần thiết kế thí nghiệm kiểm soát các biến còn lại.

