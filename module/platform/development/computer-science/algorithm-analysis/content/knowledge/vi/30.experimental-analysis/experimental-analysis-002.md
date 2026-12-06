# Chọn kích thước dữ liệu và phân bố đầu vào đại diện

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô tả workload bằng kích thước, cấu trúc và phân bố đầu vào thay vì chỉ ghi một con số \(n\).
- Chọn nhiều mức kích thước để quan sát xu hướng tăng trưởng và điểm chuyển chế độ của thuật toán.
- Phân biệt dữ liệu đại diện cho sử dụng thực tế với dữ liệu kiểm tra trường hợp xấu nhất.
- Thiết kế bộ dữ liệu theo các phân bố đều, lệch, có cụm, có thứ tự, gần thứ tự và đối kháng.
- Chọn các tham số phụ phù hợp với từng miền như đồ thị, chuỗi, bảng băm, ma trận và dữ liệu giao dịch.
- Dùng lấy mẫu phân tầng để tránh bỏ sót nhóm đầu vào quan trọng.
- Kết hợp trace thực tế với dữ liệu tổng hợp có kiểm soát.
- Cố định seed, phiên bản bộ sinh và mô tả dữ liệu để thí nghiệm có thể tái lập.
- Tránh thiên lệch do chọn kích thước quá nhỏ, phân bố quá thuận lợi hoặc chỉ báo cáo một kết quả trung bình.
- Xây dựng ma trận kích thước và phân bố đầu vào phục vụ đo thời gian, bộ nhớ, I/O và chất lượng nghiệm.

## 1. Vì sao phải chọn dữ liệu đại diện?

Phân tích thực nghiệm đo hành vi của thuật toán trên những đầu vào cụ thể. Kết quả chỉ có ý nghĩa khi các đầu vào phản ánh được tình huống mà thuật toán sẽ gặp hoặc giúp kiểm tra giả thuyết đang nghiên cứu.

Một benchmark chỉ dùng mảng số nguyên ngẫu nhiên có thể đánh giá được một phần thuật toán sắp xếp, nhưng chưa đủ để kết luận thuật toán tốt trên dữ liệu gần sắp xếp, dữ liệu có nhiều khóa trùng hoặc dữ liệu có phân bố lệch.

Tương tự, đo thuật toán đồ thị trên một đồ thị ngẫu nhiên thưa không đại diện cho đồ thị mạng xã hội có phân bố bậc lệch mạnh, đồ thị lưới có cấu trúc hoặc đồ thị gần đầy đủ.

Hai yếu tố cần lựa chọn độc lập:

1. **Kích thước:** có bao nhiêu phần tử, đỉnh, cạnh, truy vấn hoặc byte dữ liệu?
2. **Phân bố và cấu trúc:** các phần tử được tổ chức, phân bố hoặc tương quan với nhau như thế nào?

Một bộ thí nghiệm tốt phải thay đổi cả hai yếu tố có chủ đích. Nếu chỉ tăng kích thước mà luôn giữ một kiểu dữ liệu thuận lợi, ta có thể bỏ lỡ nút thắt xuất hiện ở phân bố khác.

## 2. Mô hình hóa workload

Có thể mô tả một workload bằng bộ tham số:

\[
W=(n,\theta,D,M),
\]

trong đó:

- \(n\): kích thước chính của đầu vào.
- \(\theta\): các tham số cấu trúc bổ sung.
- \(D\): quy tắc hoặc phân bố sinh dữ liệu.
- \(M\): hỗn hợp thao tác hoặc chuỗi yêu cầu mà thuật toán phải xử lý.

Ví dụ với bảng băm:

- \(n\): số khóa được chèn.
- \(\theta\): độ dài khóa, hệ số tải, số khóa trùng.
- \(D\): khóa phân bố đều, phân bố Zipf hoặc nhiều khóa tập trung vào một vùng.
- \(M\): tỷ lệ thao tác insert, lookup và delete.

Với đồ thị:

- \(n=|V|\): số đỉnh.
- \(\theta\): số cạnh, bậc trung bình, số thành phần liên thông.
- \(D\): đồ thị lưới, ngẫu nhiên thưa, ngẫu nhiên dày hoặc phân bố bậc lệch.
- \(M\): BFS, shortest path, truy vấn kết nối hoặc cập nhật cạnh.

Mô hình này nhắc ta rằng chỉ ghi \(n=10^6\) là chưa đủ để mô tả đầu vào. Hai thể hiện cùng một kích thước có thể tạo ra chi phí rất khác nhau.

## 3. Kích thước đầu vào phải gắn với công việc thực tế

Ký hiệu \(n\) thường đại diện số phần tử, nhưng mỗi miền có một đơn vị kích thước phù hợp:

| Miền bài toán | Kích thước chính thường dùng | Tham số phụ nên ghi |
|---|---|---|
| Mảng và sắp xếp | Số phần tử \(n\) | Kiểu khóa, số khóa phân biệt, mức có thứ tự |
| Đồ thị | Số đỉnh \(V\), số cạnh \(E\) | Mật độ, phân bố bậc, thành phần liên thông |
| Chuỗi | Tổng số ký tự hoặc byte | Độ dài chuỗi, bảng chữ cái, mức lặp |
| Bảng băm | Số khóa \(n\) | Hệ số tải, độ dài khóa, tỷ lệ trùng |
| Ma trận | Số hàng, cột và số phần tử | Mật độ khác 0, bố trí bộ nhớ |
| Cơ sở dữ liệu | Số bản ghi và kích thước byte | Số cột, độ dài trường, chỉ mục |
| Hệ thống truy vấn | Số truy vấn | Tỷ lệ đọc/ghi, độ lệch khóa, locality |

Nếu dữ liệu số có giá trị rất lớn, cần phân biệt số lượng phần tử với độ dài bit của giá trị. Một mảng có một triệu số 32-bit và một triệu số nguyên có hàng nghìn bit không có cùng chi phí lưu trữ và số học.

Khi mục tiêu là đánh giá độ phức tạp theo kích thước mã hóa, phải ghi tổng số byte hoặc tổng số bit đầu vào, không chỉ ghi số bản ghi.

## 4. Chọn dãy kích thước để thấy xu hướng tăng trưởng

Một kích thước duy nhất chỉ cho biết thời gian tại một điểm. Muốn quan sát xu hướng tăng trưởng, cần nhiều kích thước.

Một lựa chọn hữu ích là dãy tăng theo cấp số nhân:

\[
n_i=n_0r^i,\qquad r>1.
\]

Ví dụ với \(r=2\):

\[
1\,000,\ 2\,000,\ 4\,000,\ 8\,000,\ 16\,000,\ 32\,000.
\]

Dãy hình học giúp quan sát khi đầu vào tăng gấp đôi thì thời gian, bộ nhớ hoặc số phép toán tăng bao nhiêu lần.

Nếu thuật toán có thời gian gần \(O(n)\), tăng \(n\) gấp đôi thường làm thời gian tăng gần 2 lần. Với \(O(n^2)\), tỷ lệ có thể gần 4 lần. Đây chỉ là kỳ vọng của mô hình trong điều kiện các yếu tố khác không đổi; cache, I/O và hằng số có thể làm kết quả lệch.

Dãy kích thước không cần bắt đầu từ một giá trị cố định. Hãy chọn \(n_0\) dựa trên chi phí chạy, kích thước dữ liệu và ngân sách thí nghiệm.

## 5. Kết hợp bước tăng hình học và bước tăng nhỏ

Dãy hình học phù hợp để quan sát xu hướng tổng thể, nhưng có thể bỏ qua điểm chuyển quan trọng.

Ví dụ, thuật toán có thể vừa đủ nằm trong cache ở kích thước 24.000 phần tử và vượt cache ở 28.000 phần tử. Nếu chỉ đo 16.000 và 32.000, ta biết có thay đổi nhưng không thấy rõ điểm chuyển.

Một thiết kế thực tế kết hợp:

- Dãy hình học để bao phủ nhiều bậc kích thước.
- Dãy bước nhỏ quanh ngưỡng nghi ngờ có thay đổi.
- Một vài kích thước rất nhỏ để kiểm tra chi phí khởi tạo.
- Kích thước lớn nhất có thể chạy trong ngân sách để quan sát giới hạn tài nguyên.

Ví dụ:

| Vùng | Kích thước mẫu | Mục đích |
|---|---|---|
| Nhỏ | 100, 250, 500 | Chi phí khởi tạo và hằng số |
| Trung bình | 1k, 2k, 4k, 8k | Xu hướng tăng trưởng |
| Quanh ngưỡng | 12k, 16k, 20k, 24k | Tìm điểm chuyển cache hoặc bộ nhớ |
| Lớn | 32k, 64k, 128k | Khả năng mở rộng và giới hạn tài nguyên |

Các con số cần điều chỉnh theo ứng dụng và phần cứng. Điều quan trọng là ghi lý do chọn mỗi vùng.

## 6. Ngưỡng tài nguyên và điểm chuyển chế độ

Một thuật toán có thể hoạt động trong nhiều chế độ:

- Dữ liệu nằm hoàn toàn trong cache L1, L2 hoặc LLC.
- Working set vượt cache nhưng vẫn nằm trong RAM.
- Dữ liệu vượt RAM và phải dùng lưu trữ ngoài.
- Bảng băm đổi từ hệ số tải thấp sang cao.
- Cấu trúc dữ liệu phải mở rộng hoặc rehash.
- Số tác vụ vượt số worker và phát sinh chi phí lập lịch.
- Đồ thị chuyển từ thưa sang dày.

Kích thước benchmark nên có mẫu ở hai phía của ngưỡng và gần ngưỡng. Nếu không, kết quả trung bình có thể che mất một thay đổi lớn về hành vi.

Khi có thể, hãy ước lượng ngưỡng từ cấu hình hệ thống hoặc mô hình bộ nhớ, sau đó đo xác nhận. Không suy đoán rằng một điểm chuyển đã xảy ra chỉ từ một lần thời gian tăng.

## 7. Kích thước nhỏ, vừa, lớn và cực lớn

Bốn nhóm kích thước có thể phục vụ các câu hỏi khác nhau:

- **Nhỏ:** thuật toán có chi phí khởi tạo hoặc cấp phát đáng kể không?
- **Vừa:** hiệu năng trong workload phổ biến có ổn định không?
- **Lớn:** xu hướng tăng trưởng và khả năng mở rộng ra sao?
- **Cực lớn:** thuật toán chạm giới hạn RAM, cache, I/O hoặc thời gian ở đâu?

Không phải mọi thí nghiệm đều cần chạy kích thước cực lớn. Nếu thuật toán bậc ba đã mất nhiều giờ ở mức trung bình, việc cố chạy kích thước cực lớn có thể không cung cấp thêm thông tin hữu ích.

Nên xác định ngân sách trước: thời gian tối đa mỗi lần chạy, bộ nhớ tối đa, số lần lặp và số cấu hình cần so sánh.

## 8. Phân bố đều và phân bố lệch

Phân bố đều (uniform) thường được dùng làm baseline. Mỗi giá trị trong miền được chọn với xác suất gần bằng nhau.

Tuy nhiên, nhiều workload thật có phân bố lệch:

- Một số khóa được truy cập thường xuyên hơn phần lớn khóa còn lại.
- Một số đỉnh có bậc rất cao, còn đa số đỉnh có bậc thấp.
- Một số khách hàng tạo nhiều giao dịch hơn những khách hàng khác.
- Một số chuỗi con xuất hiện lặp lại rất nhiều lần.

Một phân bố lệch có thể được mô hình hóa bằng Zipf:

\[
P(X=i)=\frac{1/i^s}{\sum_{j=1}^{N}1/j^s},
\]

trong đó \(s\geq0\) điều khiển mức độ lệch.

- \(s=0\): phân bố đều.
- \(s\) lớn hơn: xác suất tập trung nhiều hơn vào các giá trị có hạng nhỏ.
- \(s\) càng lớn: một nhóm nhỏ giá trị càng chiếm tỷ lệ truy cập cao.

Phân bố lệch có thể làm cache tốt hơn nhờ tái sử dụng khóa nóng, nhưng cũng có thể tạo tranh chấp nếu nhiều worker cùng truy cập một khóa.

## 9. Dữ liệu có cụm và locality

Dữ liệu có cụm (clustered) xuất hiện khi các phần tử liên quan nằm gần nhau hoặc được truy cập trong cùng khoảng thời gian.

Ví dụ:

- Các bản ghi cùng khách hàng được truy cập liên tiếp.
- Các đỉnh trong cùng cộng đồng được duyệt thường xuyên.
- Các phần tử gần nhau trong mảng được xử lý theo block.
- Các truy vấn tập trung vào một nhóm khóa trong một giai đoạn.

Locality gồm hai dạng thường gặp:

- **Locality theo thời gian:** dữ liệu vừa được dùng có khả năng được dùng lại sớm.
- **Locality theo không gian:** dữ liệu gần vị trí vừa truy cập có khả năng được dùng tiếp.

Nếu benchmark chỉ tạo truy cập ngẫu nhiên độc lập, nó có thể không phản ánh locality của workload thật. Ngược lại, nếu dữ liệu được sắp xếp quá thuận lợi, thuật toán có thể hưởng lợi không đại diện.

Nên thiết kế cả trace có locality và trace ít locality để biết thuật toán phụ thuộc vào đặc tính nào.

## 10. Dữ liệu đã có thứ tự, đảo ngược và gần thứ tự

Với thuật toán sắp xếp hoặc xử lý dãy, phân bố thứ tự là tham số quan trọng.

Các nhóm nên xem xét:

1. **Ngẫu nhiên:** thứ tự phần tử được xáo trộn.
2. **Đã tăng dần:** dữ liệu có thứ tự theo chiều thuật toán mong muốn.
3. **Giảm dần:** thứ tự ngược với chiều mong muốn.
4. **Gần sắp xếp:** chỉ một tỷ lệ nhỏ phần tử bị dịch chuyển.
5. **Nhiều run:** dữ liệu gồm các đoạn đã sắp xếp riêng.
6. **Hoán vị có cấu trúc:** các phần tử được tráo đổi theo một quy tắc xác định.

Với dữ liệu gần sắp xếp, có thể điều khiển số phép đảo (inversion) hoặc tỷ lệ phần tử bị thay đổi vị trí. Không nên chỉ gọi dữ liệu là “gần sắp xếp” mà không mô tả cách tạo.

Một thuật toán sắp xếp thích nghi có thể chạy rất nhanh trên dãy đã sắp xếp nhưng chậm hơn trên dãy ngẫu nhiên. Cả hai kết quả đều có giá trị nếu được ghi rõ phân bố.

## 11. Dữ liệu có khóa trùng và cardinality

Cardinality là số giá trị phân biệt trong dữ liệu.

Một mảng có \(n\) phần tử có thể có:

- \(n\) giá trị phân biệt.
- \(n/10\) giá trị phân biệt.
- Chỉ vài giá trị lặp lại nhiều lần.

Tỷ lệ trùng ảnh hưởng đến:

- Số phép so sánh bằng nhau trong sắp xếp.
- Kích thước tập khóa trong bảng băm.
- Khả năng nén.
- Kích thước kết quả của phép nhóm hoặc phép join.
- Độ cân bằng của cây tìm kiếm.
- Số nhánh thực tế trong thuật toán xử lý tập hợp.

Khi benchmark, nên ghi cả \(n\) và cardinality \(d\), hoặc tỷ lệ:

\[
\rho=\frac dn.
\]

Ví dụ \(\rho=1\) nghĩa mọi phần tử phân biệt; \(\rho=0.01\) nghĩa số giá trị phân biệt bằng khoảng 1% số phần tử.

## 12. Phân bố đối kháng và trường hợp xấu nhất

Dữ liệu đại diện và dữ liệu đối kháng phục vụ hai mục tiêu khác nhau.

- **Dữ liệu đại diện:** mô phỏng workload thường gặp để ước lượng hiệu năng trong sử dụng.
- **Dữ liệu đối kháng:** được tạo có chủ đích để kích hoạt trường hợp xấu, làm lộ giới hạn hoặc kiểm tra bảo đảm.

Ví dụ:

- Bảng băm nhận các khóa gây nhiều va chạm.
- Quicksort nhận đầu vào khiến pivot được chọn liên tục rất lệch.
- Cây tìm kiếm nhận thứ tự chèn làm cây lệch thành danh sách.
- Thuật toán tham lam nhận dữ liệu khiến lựa chọn cục bộ dẫn đến nghiệm kém.
- Bộ lập lịch nhận task có thời gian xử lý rất không đồng đều.

Không nên trộn dữ liệu đối kháng vào tỷ lệ workload thực tế mà không ghi nhãn. Cũng không nên bỏ qua dữ liệu đối kháng chỉ vì chúng hiếm trong sản xuất; chúng hữu ích để kiểm tra giới hạn và độ bền.

## 13. Phân bố theo miền bài toán

Mỗi miền cần một bộ tham số đại diện riêng.

### Đồ thị

Có thể chọn:

- Đồ thị đường, cây, lưới và đồ thị hai phía.
- Đồ thị ngẫu nhiên thưa hoặc dày.
- Đồ thị có phân bố bậc gần đều.
- Đồ thị có một số đỉnh hub và đuôi bậc dài.
- Đồ thị có nhiều thành phần liên thông.
- Đồ thị có cộng đồng hoặc cụm.

Ghi \(V\), \(E\), mật độ:

\[
d=\frac{2E}{V(V-1)}
\]

với đồ thị vô hướng đơn, cùng bậc trung bình và các thống kê bậc phù hợp.

### Chuỗi và văn bản

Có thể thay đổi:

- Tổng số ký tự hoặc byte.
- Độ dài chuỗi trung bình và phân vị.
- Kích thước bảng chữ cái.
- Tỷ lệ ký tự lặp.
- Mức lặp của chuỗi con.
- Văn bản tự nhiên, mã nguồn, log hoặc dữ liệu ngẫu nhiên.

### Bảng băm

Ghi:

- Số khóa.
- Hệ số tải.
- Độ dài khóa.
- Tỷ lệ trùng.
- Phân bố tần suất truy cập.
- Tỷ lệ insert, lookup và delete.
- Chất lượng phân bố hash hoặc kịch bản va chạm.

### Ma trận

Ghi số hàng, số cột, mật độ phần tử khác 0, bố trí row-major hoặc column-major và phân bố vị trí phần tử khác 0. Ma trận đặc và ma trận thưa có thể có chi phí rất khác nhau.

## 14. Hỗn hợp thao tác cũng là một phần của phân bố

Một cấu trúc dữ liệu hoặc hệ thống online thường xử lý chuỗi thao tác, không chỉ một tập dữ liệu tĩnh.

Ví dụ, workload cơ sở dữ liệu có thể gồm:

- 90% đọc, 10% ghi.
- 50% đọc, 50% ghi.
- 10% đọc, 90% ghi.

Ba hỗn hợp có thể tạo hành vi rất khác nhau dù tổng số thao tác bằng nhau.

Cũng cần xem thứ tự thao tác:

- Chèn toàn bộ rồi mới truy vấn.
- Xen kẽ chèn và truy vấn.
- Truy vấn lặp lại một nhóm khóa nóng.
- Xóa và chèn làm cấu trúc thường xuyên thay đổi.
- Truy cập theo batch hoặc theo từng yêu cầu.

Với thuật toán trực tuyến, chuỗi yêu cầu và trạng thái trước mỗi yêu cầu có thể quan trọng hơn histogram tần suất đơn thuần.

## 15. Lấy mẫu phân tầng

Nếu workload thật có nhiều nhóm, lấy mẫu ngẫu nhiên đơn giản có thể bỏ sót nhóm hiếm nhưng quan trọng.

Lấy mẫu phân tầng chia dữ liệu thành các nhóm trước khi chọn mẫu.

Ví dụ với yêu cầu tìm kiếm:

- Nhóm truy vấn phổ biến.
- Nhóm truy vấn ít gặp.
- Nhóm khóa nóng.
- Nhóm khóa hiếm.
- Nhóm truy vấn có kết quả rỗng.
- Nhóm truy vấn trả về rất nhiều kết quả.

Ta có thể lấy mẫu trong từng nhóm rồi đo riêng. Khi cần một con số tổng hợp, dùng trọng số phản ánh tỷ lệ xuất hiện thực tế:

\[
\bar T=\sum_{i=1}^{g}w_i\bar T_i,
\qquad
\sum_{i=1}^{g}w_i=1,
\]

trong đó \(w_i\) là tỷ trọng workload của nhóm \(i\), còn \(\bar T_i\) là thời gian trung bình hoặc đại lượng cần tổng hợp trong nhóm.

Cần báo cáo cả kết quả từng nhóm. Một trung bình có trọng số có thể che khuất một nhóm nhỏ nhưng có độ trễ rất cao.

## 16. Dùng trace thực tế và dữ liệu tổng hợp

Hai nguồn dữ liệu có ưu điểm khác nhau.

**Trace thực tế** phản ánh cấu trúc, locality và tương quan thật. Tuy nhiên:

- Có thể khó chia sẻ hoặc tái lập.
- Có thể chứa thông tin nhạy cảm.
- Phạm vi thời gian thu thập có thể không đại diện cho tương lai.
- Có thể bị ảnh hưởng bởi phiên bản phần mềm hoặc thay đổi người dùng.

**Dữ liệu tổng hợp** cho phép kiểm soát từng tham số:

- Dễ tạo lại bằng seed.
- Dễ tạo trường hợp hiếm hoặc đối kháng.
- Dễ tăng kích thước theo quy tắc.
- Dễ thay đổi riêng một yếu tố để quan sát tác động.

Nhược điểm là bộ sinh có thể tạo dữ liệu quá đơn giản hoặc không phản ánh tương quan trong workload thật.

Một thiết kế đáng tin cậy thường dùng trace thực tế đã xử lý phù hợp làm mốc, sau đó bổ sung dữ liệu tổng hợp để kiểm soát các yếu tố và mở rộng phạm vi.

## 17. Tránh thiên lệch khi chọn dữ liệu

Một benchmark có thể vô tình thiên lệch theo hướng làm thuật toán trông tốt hơn.

Các tình huống thường gặp:

- Chỉ chọn đầu vào mà thuật toán được tối ưu riêng.
- Chọn kích thước quá nhỏ để dữ liệu luôn nằm trong cache.
- Chỉ dùng phân bố đều trong khi sản xuất có độ lệch mạnh.
- Bỏ các trường hợp có nhiều khóa trùng.
- Loại các truy vấn chậm mà không nêu lý do.
- Chọn seed ngẫu nhiên sau khi đã xem kết quả và chỉ giữ seed thuận lợi.
- Chỉ báo cáo lần chạy nhanh nhất.
- So sánh thuật toán trên các bộ dữ liệu có kích thước hoặc cấu trúc khác nhau.

Cách giảm thiên lệch:

1. Viết kế hoạch chọn dữ liệu trước khi xem kết quả.
2. Ghi rõ tiêu chí đưa mẫu vào hoặc loại mẫu ra.
3. Dùng nhiều seed độc lập.
4. Báo cáo mọi nhóm workload đã định trước.
5. Giữ một tập kiểm tra riêng nếu có điều chỉnh tham số theo dữ liệu.
6. Ghi rõ dữ liệu nào đại diện, dữ liệu nào đối kháng.

## 18. Tái lập dữ liệu bằng seed và bộ sinh

Với dữ liệu ngẫu nhiên, seed cho phép tạo lại cùng một chuỗi giả ngẫu nhiên nếu bộ sinh và thuật toán sinh không thay đổi.

Một hồ sơ dữ liệu nên ghi:

- Tên và phiên bản bộ sinh.
- Seed.
- Kích thước.
- Phân bố.
- Các tham số của phân bố.
- Thứ tự các bước sinh.
- Phiên bản định dạng dữ liệu.
- Mã băm của file dữ liệu nếu có lưu file.

Ví dụ:

~~~text
dataset: array-skewed-01
generator: workload-gen 2.1
seed: 481516
n: 1000000
key_range: 10000
distribution: zipf
zipf_s: 1.2
duplicate_ratio: 0.75
order: shuffled
~~~

Seed cố định không bảo đảm tái lập nếu phiên bản bộ sinh hoặc thứ tự gọi bộ sinh thay đổi. Khi cần tái lập chặt chẽ, lưu cả file dữ liệu hoặc mã băm cùng thông tin sinh.

## 19. Sinh dữ liệu ngoài vùng đo thời gian

Nếu mục tiêu là đo thuật toán, thường nên tạo dữ liệu trước khi bắt đầu đồng hồ đo.

Ví dụ, khi đo sắp xếp:

1. Sinh mảng.
2. Tạo bản sao giống nhau cho mỗi thuật toán.
3. Bắt đầu đồng hồ.
4. Chạy thuật toán sắp xếp.
5. Dừng đồng hồ.
6. Kiểm tra kết quả sau khi đo.

Nếu tính cả thời gian sinh mảng, benchmark sẽ đo cả bộ sinh dữ liệu chứ không chỉ thuật toán sắp xếp.

Tuy nhiên, nếu ứng dụng thực tế phải nhận và giải mã dữ liệu trước khi xử lý, có thể cần một thí nghiệm riêng đo toàn bộ pipeline. Hãy tách rõ:

- Thời gian tạo dữ liệu benchmark.
- Thời gian nạp hoặc giải mã đầu vào.
- Thời gian thuật toán.
- Thời gian kiểm tra hoặc ghi kết quả.

Không loại một bước khỏi vùng đo nếu bước đó là một phần bắt buộc của workload sản xuất.

## 20. Tránh hiệu ứng làm nóng cache không chủ ý

Chạy nhiều lần trên cùng một dữ liệu có thể khiến dữ liệu còn trong cache hoặc page cache. Lần sau có thể nhanh hơn dù thuật toán không thay đổi.

Tùy mục tiêu, có thể cần đo riêng:

- **Warm-cache:** dữ liệu đã được truy cập gần đây.
- **Cold-cache:** dữ liệu chưa nằm trong tầng cache mục tiêu, trong phạm vi có thể kiểm soát.
- **Steady-state:** hệ thống đã qua giai đoạn khởi tạo và hoạt động ổn định.

Không nên gọi một lần chạy là cold-cache chỉ vì chương trình vừa khởi động. Hệ điều hành có thể vẫn giữ file trong page cache, hoặc dữ liệu đã được bộ sinh truy cập.

Ghi rõ cách chuẩn bị trạng thái cache. Nếu không thể kiểm soát hoàn toàn, nêu giới hạn đó thay vì khẳng định trạng thái chưa được xác minh.

## 21. Chọn phân bố theo giả thuyết cần kiểm tra

Mỗi nhóm dữ liệu nên trả lời một câu hỏi cụ thể.

Ví dụ:

| Giả thuyết | Phân bố hoặc cấu trúc cần thử |
|---|---|
| Thuật toán tận dụng dữ liệu gần sắp xếp | Dãy đã sắp xếp và gần sắp xếp |
| Hash map nhạy với khóa nóng | Truy cập Zipf và truy cập đều |
| BFS nhạy với mật độ đồ thị | Đồ thị thưa, trung bình và dày |
| Cache hưởng lợi từ locality | Trace có cụm và trace ngẫu nhiên |
| Thuật toán chịu ảnh hưởng khóa trùng | Cardinality cao và thấp |
| External sort bị giới hạn I/O | Dữ liệu nằm trong RAM và vượt RAM |
| Scheduler nhạy với độ lệch thời gian task | Task đồng đều và task có đuôi dài |

Không cần thử mọi phân bố có thể tưởng tượng. Hãy chọn phân bố dựa trên cơ chế mà thuật toán sử dụng và đặc tính của workload mục tiêu.

## 22. Ví dụ thiết kế benchmark cho thuật toán sắp xếp

Giả sử muốn so sánh hai thuật toán sắp xếp trên mảng số nguyên.

Chọn kích thước:

\[
n\in\{10^3,2\cdot10^3,4\cdot10^3,\ldots,10^6\}.
\]

Với mỗi kích thước, tạo các nhóm:

1. Số nguyên ngẫu nhiên đều trong miền rộng.
2. Dãy tăng dần.
3. Dãy giảm dần.
4. Dãy gần sắp xếp với tỷ lệ phần tử bị xáo trộn được kiểm soát.
5. Dãy có nhiều giá trị trùng.
6. Dãy gồm nhiều run đã sắp xếp.
7. Dữ liệu đối kháng với quy tắc pivot nếu thuật toán dùng quicksort.

Giữ cùng một mảng đầu vào cho hai thuật toán ở mỗi cặp so sánh. Dùng nhiều seed để tránh kết luận dựa vào một hoán vị duy nhất.

Báo cáo thời gian theo từng nhóm. Nếu gộp thành một trung bình, trọng số của mỗi nhóm phải phản ánh workload dự kiến và được nêu rõ.

## 23. Ví dụ thiết kế benchmark cho đồ thị

Giả sử đánh giá BFS và thuật toán đường đi ngắn nhất.

Không chỉ chọn số đỉnh \(V\). Cần kiểm soát số cạnh \(E\), mật độ và cấu trúc:

- Đường thẳng: đường kính lớn, bậc thấp.
- Cây cân bằng: chiều sâu và phân nhánh có cấu trúc.
- Lưới hai chiều: locality hình học.
- Đồ thị ngẫu nhiên thưa: bậc trung bình thấp.
- Đồ thị dày: nhiều cạnh trên mỗi đỉnh.
- Đồ thị có hub: một số đỉnh có bậc rất cao.
- Đồ thị nhiều thành phần: nhiều vùng không liên thông.

Với đồ thị vô hướng đơn, mật độ:

\[
d=\frac{2E}{V(V-1)}.
\]

Hai đồ thị có cùng \(V\) nhưng một đồ thị có \(E=O(V)\), đồ thị còn lại có \(E=\Theta(V^2)\), sẽ có chi phí lưu trữ và duyệt cạnh rất khác nhau.

Khi so sánh, ghi cả cách biểu diễn adjacency list hay adjacency matrix vì biểu diễn dữ liệu cũng ảnh hưởng thời gian và bộ nhớ.

## 24. Ví dụ thiết kế benchmark cho bảng băm

Một benchmark bảng băm nên thay đổi:

- Số khóa \(n\).
- Hệ số tải \(\alpha=n/C\), với \(C\) là số bucket hoặc sức chứa tương ứng.
- Tỷ lệ khóa trùng.
- Độ dài khóa.
- Phân bố khóa.
- Tỷ lệ lookup thành công và thất bại.
- Tỷ lệ insert, lookup và delete.
- Phân bố tần suất truy cập.

Ví dụ, so sánh hai workload:

- Uniform: mọi khóa có xác suất truy cập gần như nhau.
- Zipf: một nhóm nhỏ khóa được truy cập rất thường xuyên.

Nếu bảng băm dùng cache hoặc cơ chế tối ưu khóa nóng, hai workload có thể tạo kết quả rất khác. Nếu bộ hash phân bố kém, một tập khóa đặc biệt còn có thể tạo nhiều va chạm.

Cần phân biệt va chạm do cấu trúc hash với độ lệch tần suất truy cập. Một khóa nóng không nhất thiết có hash collision.

## 25. Ma trận thiết kế thí nghiệm

Không nên nhân tất cả kích thước với mọi phân bố nếu số cấu hình trở nên quá lớn.

Có thể xây dựng ma trận theo ba tầng:

- Bộ dữ liệu cốt lõi đại diện workload phổ biến.
- Bộ dữ liệu mở rộng kiểm tra các yếu tố phụ.
- Bộ dữ liệu đối kháng kiểm tra giới hạn.

Ví dụ:

| Nhóm | Kích thước | Phân bố | Số seed | Mục tiêu |
|---|---|---|---:|---|
| Core | Nhỏ, vừa, lớn | Phân bố phổ biến | 5 | So sánh chính |
| Locality | Vừa, lớn | Có cụm, gần thứ tự | 5 | Đánh giá tái sử dụng |
| Skew | Vừa, lớn | Zipf hoặc hub | 5 | Đánh giá lệch |
| Edge | Nhỏ, vừa | Nhiều trùng, rỗng, biên | 3 | Kiểm tra trường hợp đặc biệt |
| Adversarial | Vừa | Mẫu xấu có chủ đích | 3 | Kiểm tra giới hạn |

Số seed ở bảng chỉ là ví dụ. Cần chọn số lần lặp dựa trên mức biến động và độ chính xác thống kê mong muốn.

## 26. Chọn số lần lặp và thứ tự chạy

Dữ liệu đầu vào đại diện không tự động làm phép đo đáng tin cậy. Thời gian chạy còn biến động do hệ điều hành, CPU, nhiệt độ, bộ nhớ và tiến trình khác.

Một kế hoạch đo nên:

1. Chạy warm-up nếu runtime hoặc JIT cần khởi tạo.
2. Lặp lại mỗi cấu hình nhiều lần.
3. Xáo trộn thứ tự chạy các thuật toán hoặc cấu hình để giảm thiên lệch theo thời gian.
4. Dùng cùng bộ dữ liệu cho các thuật toán cần so sánh.
5. Ghi median, trung bình và độ phân tán phù hợp.
6. Báo cáo p90 hoặc p95 nếu độ trễ đuôi quan trọng.
7. Ghi rõ các lần chạy bị loại và lý do.

Nếu mỗi lần lặp dùng một seed mới, đó là các bộ dữ liệu độc lập. Nếu dùng cùng một dữ liệu nhiều lần, các lần chạy chủ yếu đo biến động hệ thống trên cùng đầu vào. Hai kiểu lặp trả lời câu hỏi khác nhau và nên được phân biệt.

## 27. Trung bình có thể che giấu nhóm chậm

Giả sử workload có hai nhóm:

- 95% yêu cầu mất 1 ms.
- 5% yêu cầu mất 100 ms.

Thời gian trung bình là:

\[
0.95(1)+0.05(100)=5.95\text{ ms}.
\]

Trung bình 5,95 ms không cho thấy rõ 5% yêu cầu chậm đến 100 ms.

Vì vậy, ngoài trung bình, có thể báo cáo:

- Median (p50).
- p90.
- p95.
- p99.
- Giá trị lớn nhất trong tập đo, kèm số mẫu.

Với workload có các nhóm khác nhau, nên báo cáo phân vị theo từng nhóm. Không nên chỉ gộp mọi yêu cầu nếu nhóm nhỏ có ý nghĩa vận hành lớn.

## 28. Tách dữ liệu điều chỉnh và dữ liệu đánh giá

Nếu thuật toán có tham số cần tinh chỉnh, chẳng hạn kích thước block, ngưỡng chuyển thuật toán hoặc hệ số tải, không nên dùng cùng một tập dữ liệu để vừa chọn tham số vừa tuyên bố hiệu năng tổng quát.

Có thể chia:

- **Tập điều chỉnh:** dùng chọn tham số hoặc cấu hình.
- **Tập đánh giá:** dùng đo kết quả cuối cùng.
- **Tập đối kháng:** dùng kiểm tra độ bền và giới hạn.

Nếu workload thay đổi theo thời gian, nên giữ một giai đoạn dữ liệu sau thời điểm điều chỉnh làm tập đánh giá. Điều này giúp phát hiện việc cấu hình chỉ phù hợp với dữ liệu lịch sử.

Không cần chia tập theo tỷ lệ cố định cho mọi dự án. Cách chia phụ thuộc lượng dữ liệu, mục tiêu và mức thay đổi của workload.

## 29. Kiểm soát tính hợp lệ của dữ liệu

Trước khi chạy benchmark, cần xác minh:

- Số phần tử đúng với kích thước dự kiến.
- Phân bố thực tế gần với tham số đã yêu cầu.
- Không có lỗi tràn số hoặc chuyển kiểu khi sinh dữ liệu.
- Dữ liệu không bị rỗng ngoài chủ đích.
- Tỷ lệ trùng, mức thứ tự hoặc mật độ đúng như thiết kế.
- Các thuật toán nhận cùng một dữ liệu logic.
- Đầu ra được kiểm tra bằng bộ xác minh độc lập nếu có thể.

Ví dụ, yêu cầu sinh dữ liệu Zipf không có nghĩa phân bố thực tế tự động đúng Zipf. Hãy tính histogram hoặc một số thống kê để xác nhận.

Với đồ thị, cần kiểm tra số đỉnh, số cạnh, bậc và số thành phần. Với mảng gần sắp xếp, cần đo tỷ lệ inversion hoặc chỉ số disorder đã chọn.

## 30. Ghi hồ sơ cho từng bộ dữ liệu

Một manifest giúp người khác hiểu và tái tạo benchmark.

Ví dụ:

~~~yaml
dataset_id: sort-nearly-ordered-1m-seed-17
domain: integer-array
size:
  elements: 1000000
  bytes: 8000000
distribution:
  type: nearly-sorted
  disorder_fraction: 0.02
  duplicate_ratio: 0.10
generator:
  name: benchmark-generator
  version: 1.4.0
  seed: 17
purpose:
  group: representative
  hypothesis: adaptive-sort-benefits-from-existing-order
validation:
  sortedness_measure: inversion-sample
  checksum: "..."
~~~

Manifest có thể được lưu cùng dữ liệu benchmark trong hệ thống thí nghiệm. Bài học này chỉ minh họa cấu trúc thông tin cần ghi; định dạng cụ thể tùy công cụ của dự án.

Nếu dữ liệu được lấy từ trace thật, manifest nên ghi khoảng thời gian, bộ lọc, cách ẩn danh hoặc loại bỏ trường nhạy cảm, và mã băm của bản dữ liệu đã chuẩn hóa.

## 31. Kích thước và phân bố ảnh hưởng đến kết luận độ phức tạp

Độ phức tạp tiệm cận mô tả xu hướng khi kích thước tăng, nhưng thời gian đo còn phụ thuộc hằng số, cấu trúc dữ liệu và phân bố đầu vào.

Ví dụ, hai thuật toán cùng có cận \(O(n\log n)\) có thể khác nhau đáng kể:

- Một thuật toán thích nghi với dữ liệu gần sắp xếp.
- Một thuật toán có chi phí cấp phát lớn.
- Một thuật toán truy cập bộ nhớ tuần tự.
- Một thuật toán truy cập bộ nhớ gián đoạn.

Nếu chỉ đo một kích thước hoặc một phân bố, ta có thể nhầm lợi thế do dữ liệu với lợi thế do thuật toán.

Nên phân biệt:

- Phân tích worst-case: bảo đảm cho mọi đầu vào trong miền.
- Phân tích average-case: kỳ vọng theo một phân bố đã xác định.
- Phân tích amortized: chi phí trung bình trên một chuỗi thao tác, không cần giả định xác suất.
- Đo thực nghiệm: quan sát trên tập dữ liệu và môi trường cụ thể.

Các kết quả này bổ sung cho nhau nhưng không thay thế nhau.

## 32. Quy trình chọn dữ liệu đại diện

Có thể dùng quy trình sau:

1. Xác định câu hỏi benchmark: đo xu hướng tăng trưởng, so sánh thuật toán hay kiểm tra giới hạn.
2. Xác định workload thực tế và đơn vị kích thước chính.
3. Liệt kê các tham số cấu trúc ảnh hưởng đến thuật toán.
4. Chọn các nhóm phân bố phổ biến trong sử dụng.
5. Bổ sung phân bố có locality, lệch và dữ liệu có cấu trúc.
6. Bổ sung trường hợp biên và đối kháng riêng biệt.
7. Chọn dãy kích thước hình học để quan sát xu hướng.
8. Thêm các điểm gần ngưỡng cache, RAM, I/O hoặc chuyển cấu trúc.
9. Chọn số seed và số lần lặp phù hợp.
10. Tạo manifest ghi đầy đủ bộ sinh và tham số.
11. Xác minh dữ liệu thực tế đúng kích thước và phân bố.
12. Tách thời gian sinh dữ liệu khỏi vùng đo thuật toán nếu phù hợp mục tiêu.
13. Dùng cùng bộ dữ liệu cho các thuật toán cần so sánh.
14. Báo cáo kết quả theo từng nhóm và trọng số workload nếu tổng hợp.
15. Giữ dữ liệu điều chỉnh tách biệt với dữ liệu đánh giá.

## 33. Những lỗi thường gặp

- **Chỉ ghi một con số \(n\).** Cùng kích thước nhưng cấu trúc và phân bố có thể khác rất xa.
- **Chỉ dùng dữ liệu đều ngẫu nhiên.** Workload thật thường có skew, locality, khóa trùng hoặc cấu trúc.
- **Chọn kích thước quá nhỏ.** Dữ liệu luôn nằm trong cache và không bộc lộ chi phí bộ nhớ hoặc I/O.
- **Chỉ tăng kích thước theo bước cộng nhỏ.** Có thể bỏ lỡ xu hướng tăng trưởng qua nhiều bậc.
- **Chỉ dùng cấp số nhân.** Có thể bỏ qua điểm chuyển chế độ; cần thêm mẫu quanh ngưỡng.
- **Trộn dữ liệu đối kháng với workload đại diện.** Hai nhóm trả lời câu hỏi khác nhau và cần được báo cáo riêng.
- **Không ghi seed và phiên bản bộ sinh.** Người khác không thể tái tạo đúng dữ liệu.
- **Chỉ giữ seed cho kết quả thuận lợi.** Đây là thiên lệch chọn mẫu.
- **Đo cả thời gian sinh dữ liệu nhưng gọi đó là thời gian thuật toán.** Cần tách các pha đo.
- **Không xác minh phân bố sau khi sinh.** Tên phân bố trong cấu hình không chứng minh dữ liệu thực tế tuân theo nó.
- **Chỉ báo cáo trung bình.** Một nhóm nhỏ có độ trễ cao có thể bị che khuất.
- **Dùng cùng dữ liệu để tinh chỉnh và đánh giá.** Kết quả có thể quá khớp với tập benchmark.
- **Không ghi tham số phụ.** Với đồ thị, số đỉnh mà thiếu số cạnh là mô tả không đủ.
- **Coi kết quả thực nghiệm là chứng minh worst-case.** Một tập mẫu hữu hạn không chứng minh cận cho mọi đầu vào.

## 34. Tự kiểm tra

### Câu 1

Vì sao \(n=1.000.000\) chưa đủ để mô tả workload của bảng băm?

**Đáp án:** Còn cần biết hệ số tải, độ dài khóa, tỷ lệ trùng, phân bố tần suất truy cập và hỗn hợp thao tác. Các yếu tố đó ảnh hưởng va chạm, locality và chi phí lookup.

### Câu 2

Vì sao nên dùng dãy kích thước tăng theo cấp số nhân?

**Đáp án:** Dãy hình học bao phủ nhiều bậc kích thước và giúp quan sát tỷ lệ thay đổi thời gian khi đầu vào tăng theo một hệ số cố định.

### Câu 3

Khi nào cần thêm kích thước gần ngưỡng cache hoặc RAM?

**Đáp án:** Khi nghi ngờ thuật toán chuyển chế độ do working set vượt một tầng bộ nhớ hoặc dữ liệu bắt đầu phải dùng I/O ngoài. Các điểm gần ngưỡng giúp xác định vị trí và mức độ thay đổi.

### Câu 4

Phân bố Zipf khác phân bố đều như thế nào?

**Đáp án:** Phân bố đều cho xác suất gần bằng nhau; Zipf tập trung xác suất vào một số giá trị có hạng cao, tạo một nhóm khóa nóng và nhiều khóa hiếm.

### Câu 5

Vì sao cần tách dữ liệu đại diện và dữ liệu đối kháng?

**Đáp án:** Dữ liệu đại diện ước lượng hiệu năng trong sử dụng; dữ liệu đối kháng kiểm tra giới hạn hoặc trường hợp xấu. Trộn hai nhóm mà không ghi nhãn làm sai ý nghĩa kết quả.

### Câu 6

Một seed cố định đã đủ để bảo đảm tái lập dữ liệu chưa?

**Đáp án:** Chưa. Cần cố định cả bộ sinh, phiên bản, tham số và thứ tự gọi; có thể lưu file hoặc checksum để xác nhận dữ liệu chính xác.

### Câu 7

Vì sao chỉ báo cáo thời gian trung bình có thể gây hiểu nhầm?

**Đáp án:** Một nhóm nhỏ yêu cầu rất chậm có thể bị che bởi số lượng lớn yêu cầu nhanh. Cần xem median, p90, p95, p99 và kết quả theo từng nhóm workload.

## Kết luận

Chọn dữ liệu đại diện là một phần của thiết kế thí nghiệm, không phải bước chuẩn bị tùy ý. Một workload cần được mô tả bằng kích thước, cấu trúc, phân bố và hỗn hợp thao tác. Dãy kích thước hình học giúp quan sát xu hướng tăng trưởng, còn các điểm quanh ngưỡng cache, RAM và I/O giúp phát hiện thay đổi chế độ. Phân bố đều, lệch, có cụm, gần sắp xếp, nhiều khóa trùng và đối kháng kiểm tra các cơ chế khác nhau của thuật toán. Trace thực tế phản ánh sử dụng, dữ liệu tổng hợp cho phép kiểm soát tham số; kết hợp cả hai thường tạo đánh giá có sức giải thích tốt hơn. Seed, phiên bản bộ sinh, manifest, xác minh dữ liệu và báo cáo theo từng nhóm giúp kết quả tái lập và hạn chế thiên lệch. Chỉ khi biết rõ dữ liệu nào đã được đo, ta mới có thể diễn giải đúng thời gian, bộ nhớ, I/O và xu hướng tăng trưởng quan sát được.
