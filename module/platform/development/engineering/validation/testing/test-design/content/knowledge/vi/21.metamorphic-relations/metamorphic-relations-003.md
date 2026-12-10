# Bất biến theo hoán vị, mở rộng hoặc thay đổi biểu diễn có điều kiện

## Mục tiêu và phạm vi

Kiểm thử dựa trên quan hệ biến đổi (Metamorphic Testing) giúp kiểm tra hệ thống khi khó xác định chính xác kết quả đúng cho từng đầu vào riêng lẻ. Thay vì cần biết trước output của một lần chạy, người kiểm thử xác định một quan hệ phải giữ giữa kết quả của đầu vào ban đầu và kết quả của đầu vào đã được biến đổi theo một quy tắc có kiểm soát.

Một số quan hệ biến đổi thường gặp:

- **Hoán vị:** thay đổi thứ tự phần tử đầu vào nhưng kết quả về mặt ngữ nghĩa phải giữ nguyên.
- **Mở rộng hoặc thu hẹp:** thêm hoặc bỏ dữ liệu và kiểm tra kết quả thay đổi theo một quan hệ đã xác định.
- **Thay đổi biểu diễn:** biểu diễn cùng một giá trị theo định dạng khác nhưng kết quả nghiệp vụ phải tương đương sau chuẩn hóa.
- **Biến đổi bảo toàn:** thay đổi một phần đầu vào theo phép biến đổi được chứng minh không ảnh hưởng đến thuộc tính cần kiểm tra.
- **Biến đổi có điều kiện:** quan hệ chỉ đúng khi các tiền điều kiện, giả định và phạm vi dữ liệu được đáp ứng.

Các quan hệ này không đúng vô điều kiện. Hoán vị danh sách có thể không bảo toàn kết quả nếu thứ tự thể hiện mức ưu tiên. Thêm một phần tử có thể làm thay đổi thứ hạng, phân trang, thuế lũy tiến hoặc chính sách chiết khấu. Hai chuỗi biểu diễn cùng một nội dung có thể khác nhau về ngữ nghĩa nếu hệ thống phân biệt chữ hoa/thường, Unicode normalization hoặc khoảng trắng.

Trong phạm vi **VALIDATION_TESTING_TEST_DESIGN**, bài học tập trung vào cách phát biểu bất biến và quan hệ biến đổi có điều kiện, xác định tiền điều kiện để quan hệ hợp lệ, thiết kế cặp test gốc–biến đổi và đánh giá các trường hợp ngoại lệ. Mỗi quan hệ cần có nguồn từ requirement, quy tắc nghiệp vụ, hợp đồng dữ liệu hoặc quyết định đã được xác nhận. Không tự giả định một thao tác là giao hoán, một phép mở rộng là đơn điệu hay hai biểu diễn là tương đương chỉ vì chúng trông giống nhau.

Sau bài học, người học có thể:

- Giải thích vai trò của metamorphic testing khi oracle trực tiếp khó xác định.
- Phân biệt metamorphic relation, invariant, precondition và expected result.
- Xác định đầu vào gốc, phép biến đổi và quan hệ giữa các kết quả.
- Phát biểu điều kiện để hoán vị đầu vào bảo toàn kết quả.
- Phân tích khi nào mở rộng dữ liệu làm kết quả giữ nguyên, tăng, giảm hoặc thay đổi có quy tắc.
- Kiểm tra tính tương đương giữa các cách biểu diễn sau chuẩn hóa.
- Nhận diện thứ tự ưu tiên, phép tính không giao hoán, làm tròn và side effect có thể phá vỡ quan hệ.
- Thiết kế test cho danh sách, tìm kiếm, tổng hợp, phân trang, dữ liệu ngày giờ và API.
- Tránh dùng một quan hệ biến đổi không có căn cứ làm oracle sai.
- Kiểm tra tính độc lập của generator và phép biến đổi.
- Ghi test case, điều kiện áp dụng và truy vết đến yêu cầu.
- Phân tích phản ví dụ để xác định lỗi ở hệ thống, quan hệ hay giả định kiểm thử.

## 1. Metamorphic testing và quan hệ biến đổi

### 1.1. Vấn đề oracle trong kiểm thử

Trong kiểm thử thông thường, test cung cấp đầu vào và so sánh kết quả thực tế với kết quả mong đợi. Cách này hiệu quả khi có thể tính hoặc biết trước kết quả đúng. Nhưng với một số hệ thống, expected output khó xác định:

- Mô hình học máy có thể tạo ra kết quả phức tạp.
- Phép tính mô phỏng có nhiều biến và trạng thái.
- Truy vấn dữ liệu lớn có kết quả khó tính độc lập.
- Hệ thống tìm kiếm hoặc xếp hạng có nhiều yếu tố.
- Kết quả phụ thuộc dịch vụ ngoài hoặc dữ liệu biến động.
- Thuật toán tối ưu có nhiều nghiệm hợp lệ.

Metamorphic testing giải quyết một phần vấn đề bằng cách kiểm tra quan hệ giữa nhiều lần chạy. Ta có thể không biết output chính xác của từng lần chạy nhưng vẫn biết kết quả phải thay đổi như thế nào khi đầu vào được biến đổi theo một phép có căn cứ.

### 1.2. Thành phần của một quan hệ biến đổi

Một metamorphic relation (MR) thường gồm:

1. **Input gốc (x):** dữ liệu đầu vào ban đầu.
2. **Phép biến đổi (T):** quy tắc tạo đầu vào mới từ x.
3. **Input biến đổi (T(x)):** dữ liệu sau khi áp dụng phép biến đổi.
4. **Hàm hoặc hệ thống cần kiểm tra (F):** thành phần được chạy trên cả hai đầu vào.
5. **Quan hệ kết quả (R):** điều phải đúng giữa F(x) và F(T(x)).
6. **Tiền điều kiện (P):** phạm vi và điều kiện để quan hệ R có hiệu lực.

Có thể biểu diễn tổng quát:

\[
P(x) \Rightarrow R(F(x), F(T(x)))
\]

Trong đó P(x) phải đúng trước khi kết luận quan hệ kết quả. Nếu tiền điều kiện không được thỏa, test không thể dùng MR đó để kết luận hệ thống sai.

Ví dụ với một hàm sắp xếp tăng dần:

- x là danh sách các số.
- T đảo thứ tự các phần tử.
- F là hàm sắp xếp.
- R yêu cầu hai kết quả giống nhau.
- P yêu cầu hàm sắp xếp không phụ thuộc thứ tự đầu vào và không có side effect phụ thuộc thứ tự.

Nếu hàm có tie-break theo vị trí ban đầu, quan hệ này có thể cần so sánh theo khóa chính thay vì so sánh toàn bộ chuỗi kết quả.

### 1.3. Metamorphic relation không phải một expected output cố định

Ví dụ, ta không cần tính trước danh sách đã sắp xếp của 10.000 phần tử. Có thể chạy F(x), chạy F(T(x)), rồi so sánh hai kết quả theo quan hệ đã xác định. Nếu kết quả khác nhau trong khi tiền điều kiện được thỏa, đó là phản ví dụ cần điều tra.

Tuy nhiên, quan hệ đầu ra cũng phải đủ chính xác. “Hai kết quả tương đương” cần được định nghĩa: giống từng phần tử, cùng tập phần tử, cùng tổng, cùng thứ tự theo khóa hay cùng nội dung sau chuẩn hóa.

### 1.4. Một lần chạy không đủ để kiểm tra MR

Một MR thường cần ít nhất hai lần chạy có liên hệ:

- Chạy với đầu vào gốc.
- Chạy với đầu vào đã biến đổi.
- Lưu cả hai kết quả.
- Kiểm tra quan hệ R.
- Lưu phép biến đổi và tiền điều kiện đã áp dụng.

Với một số quan hệ, cần nhiều hơn hai đầu vào. Ví dụ tính chất cộng tính có thể so sánh F(A ∪ B) với F(A) + F(B), trong đó cần chạy trên A, B và A ∪ B.

## 2. Phân biệt invariant và metamorphic relation

Hai khái niệm thường đi cùng nhau nhưng không đồng nhất.

- **Invariant (bất biến):** thuộc tính phải giữ đúng trong một trạng thái, một lần chạy hoặc qua các thao tác thuộc phạm vi xác định.
- **Metamorphic relation:** quan hệ giữa kết quả của nhiều lần chạy hoặc nhiều đầu vào có liên hệ bởi một phép biến đổi.

Ví dụ:

- Invariant: tổng số dư của tài khoản không được thay đổi sau một thao tác đọc.
- Metamorphic relation: đổi thứ tự các giao dịch độc lập không làm thay đổi số dư cuối.
- Invariant: số lượng bản ghi không âm.
- Metamorphic relation: thêm một bản ghi mới thỏa bộ lọc làm số kết quả tăng đúng một nếu không có giới hạn, phân trang hay loại trùng.

Một MR có thể được phát biểu như một invariant trên một phép biến đổi: sau khi biến đổi đầu vào theo điều kiện P, quan hệ kết quả R phải được giữ.

### 2.1. Ví dụ so sánh

| Khía cạnh | Invariant | Metamorphic relation |
|---|---|---|
| Phạm vi | Một trạng thái hoặc chuỗi thao tác | Nhiều lần chạy hoặc nhiều đầu vào liên hệ |
| Câu hỏi | Điều gì luôn phải đúng? | Kết quả thay đổi thế nào khi đầu vào được biến đổi? |
| Ví dụ | Tổng debit và credit cân bằng | Hoán vị các giao dịch độc lập giữ tổng cuối |
| Oracle | Kiểm tra một thuộc tính | So sánh các kết quả có quan hệ |
| Tiền điều kiện | Điều kiện trạng thái hoặc dữ liệu | Điều kiện để phép biến đổi bảo toàn quan hệ |

### 2.2. Không nhầm MR với kiểm thử lặp lại

Chạy cùng một đầu vào nhiều lần để kiểm tra tính ổn định là một dạng kiểm tra tính xác định hoặc độ ổn định. Metamorphic testing cần một phép biến đổi có ý nghĩa và một quan hệ kết quả được xác định trước.

Ví dụ, chạy tìm kiếm cùng một truy vấn hai lần chỉ kiểm tra khả năng lặp lại. Đổi thứ tự các bộ lọc tương đương rồi kiểm tra tập kết quả có giống nhau hay không mới là một MR, nếu hợp đồng xác nhận thứ tự bộ lọc không ảnh hưởng ngữ nghĩa.

## 3. Xác định tiền điều kiện của quan hệ biến đổi

Điểm dễ sai nhất là áp dụng một quan hệ đúng trong một số trường hợp thành quy tắc đúng cho mọi trường hợp.

### 3.1. Tiền điều kiện cần ghi rõ

Với mỗi MR, xác định:

- Loại dữ liệu áp dụng.
- Trạng thái hệ thống.
- Các trường có thể thay đổi.
- Các trường phải giữ nguyên.
- Quy tắc nghiệp vụ liên quan.
- Cấu hình và phiên bản.
- Các side effect có nằm trong phạm vi so sánh không.
- Những trường hợp ngoại lệ.
- Nguồn phê duyệt quan hệ.

Ví dụ hoán vị danh sách có thể yêu cầu:

- Hàm xử lý tập phần tử không phụ thuộc vị trí.
- Không có quy tắc ưu tiên theo thứ tự.
- Các phần tử không có side effect khi xử lý.
- Không dùng vị trí đầu vào làm tie-break.
- Không có giới hạn khiến phần tử bị bỏ qua theo thứ tự.

Nếu một điều kiện không đúng, MR có thể không áp dụng.

### 3.2. Phân loại quan hệ

Có thể dùng các nhãn:

- **Unconditional:** đúng trên toàn bộ miền đã xác định.
- **Conditional:** chỉ đúng khi tiền điều kiện được thỏa.
- **Approximate:** kết quả tương đương trong sai số hoặc dung sai đã xác định.
- **Partial:** chỉ so sánh một phần kết quả hoặc một thuộc tính.
- **State-dependent:** phụ thuộc trạng thái ban đầu hoặc lịch sử.
- **Environment-dependent:** phụ thuộc cấu hình, phiên bản, locale hoặc dịch vụ ngoài.

Không dùng nhãn unconditional nếu chưa chứng minh phạm vi.

### 3.3. Khi tiền điều kiện không thỏa

Nếu phép biến đổi tạo ra đầu vào ngoài phạm vi P:

- Không áp dụng MR để kết luận pass/fail.
- Ghi lý do không áp dụng.
- Nếu đầu vào đó thuộc một lớp nghiệp vụ cần kiểm thử, chuyển sang test riêng.
- Không âm thầm loại trường hợp mà không lưu lý do.

Ví dụ, hoán vị các giao dịch có thứ tự thời gian bắt buộc có thể tạo ra chuỗi không hợp lệ. Trường hợp này không kiểm tra được MR “thứ tự không ảnh hưởng”; nó có thể là test âm cho quy tắc thứ tự.

## 4. Bất biến theo hoán vị

Hoán vị (permutation) thay đổi thứ tự phần tử nhưng giữ nguyên các phần tử. Quan hệ hoán vị thường hữu ích với các phép xử lý tập hợp, tổng hợp hoặc thuật toán mà thứ tự không mang ý nghĩa.

### 4.1. Quan hệ cơ bản

Với danh sách x và một hoán vị π(x):

\[
F(x) = F(\pi(x))
\]

Quan hệ này chỉ đúng khi F không phụ thuộc thứ tự đầu vào hoặc kết quả được so sánh theo cách bỏ qua thứ tự.

Ví dụ các phép có thể bất biến theo hoán vị:

- Tính tổng các số, nếu không xét sai số số thực hoặc thứ tự cộng.
- Đếm số phần tử thỏa điều kiện.
- Tìm tập các mã duy nhất.
- Kiểm tra một tập quyền, nếu quyền không có ưu tiên.
- Tính histogram.
- Kiểm tra tất cả phần tử có thỏa một predicate.

### 4.2. Ví dụ với tổng hợp

Đầu vào:

~~~json
{
  "items": [
    {"id": "A", "amount": 100},
    {"id": "B", "amount": 250},
    {"id": "C", "amount": 150}
  ]
}
~~~

Đầu vào biến đổi bằng cách đảo thứ tự:

~~~json
{
  "items": [
    {"id": "C", "amount": 150},
    {"id": "A", "amount": 100},
    {"id": "B", "amount": 250}
  ]
}
~~~

Nếu hệ thống tính tổng tiền hàng mà không có quy tắc phụ thuộc thứ tự, tổng phải bằng nhau.

Test có thể kiểm tra:

- Tổng trước và sau bằng nhau.
- Số lượng item được xử lý bằng nhau.
- Không mất hoặc nhân đôi ID.
- Side effect không bị lặp thêm do thứ tự.

### 4.3. Hoán vị với phần tử trùng

Nếu danh sách có phần tử trùng, phải xác định ngữ nghĩa:

- Danh sách (sequence) giữ số lần xuất hiện.
- Tập hợp (set) loại trùng.
- Multiset giữ số lần xuất hiện nhưng không giữ thứ tự.

Ví dụ [A, A, B] và [B, A, A] là hai hoán vị của cùng một multiset. Nhưng [A, B] không tương đương nếu multiplicity có ý nghĩa.

Không dùng so sánh tập hợp nếu yêu cầu phải bảo toàn số lần xuất hiện. Việc chuyển danh sách thành set trong oracle có thể che giấu lỗi hệ thống làm mất bản ghi trùng.

### 4.4. Khi hoán vị không bảo toàn kết quả

Không áp dụng quan hệ hoán vị nếu:

- Thứ tự là mức ưu tiên.
- Hệ thống xử lý FIFO hoặc LIFO.
- Phần tử đầu tiên được chọn.
- Có tie-break theo vị trí.
- Có giao dịch hoặc side effect phụ thuộc thứ tự.
- Các thao tác không giao hoán.
- Dữ liệu chứa thời gian và thứ tự thời gian là quy tắc nghiệp vụ.
- Thuật toán giới hạn số phần tử xử lý theo thứ tự.

Ví dụ, hệ thống phân bổ ngân sách theo thứ tự yêu cầu. Đổi thứ tự request có thể làm thay đổi người nhận được phân bổ. Đây không phải lỗi nếu quy tắc FIFO đã được phê duyệt.

### 4.5. Phép cộng số thực và thứ tự

Về mặt toán học, phép cộng số thực là giao hoán và kết hợp. Nhưng máy tính dùng biểu diễn hữu hạn, nên thứ tự cộng có thể tạo sai khác do làm tròn.

Ví dụ:

~~~text
(large + small) + small
large + (small + small)
~~~

Hai biểu thức có thể cho kết quả khác nhau ở kiểu floating-point. Vì vậy, MR cần quy định:

- Dùng số nguyên theo đơn vị nhỏ nhất nếu nghiệp vụ tiền tệ yêu cầu.
- Hoặc so sánh trong dung sai đã phê duyệt.
- Hoặc xác định thứ tự tổng hợp chính thức.
- Không tự chọn epsilon tùy ý để làm test pass.

## 5. Bất biến theo mở rộng hoặc thu hẹp dữ liệu

Mở rộng (extension) tạo đầu vào mới bằng cách thêm dữ liệu. Thu hẹp (reduction) bỏ một phần dữ liệu. Kết quả có thể giữ nguyên, tăng, giảm hoặc thay đổi theo công thức.

Không có quy tắc chung rằng “thêm dữ liệu thì kết quả phải tăng”. Cần xác định rõ loại hàm và điều kiện.

### 5.1. Quan hệ bảo toàn khi thêm dữ liệu không liên quan

Một số hệ thống có thể bảo toàn kết quả nếu thêm dữ liệu không liên quan đến truy vấn.

Ví dụ tìm kiếm với query Q, thêm một bản ghi không thỏa điều kiện lọc. Nếu không có giới hạn top-N hoặc ảnh hưởng xếp hạng, tập kết quả phải giữ nguyên.

\[
F(D, Q) = F(D \cup \{r\}, Q)
\]

với điều kiện bản ghi r không thỏa Q và không ảnh hưởng đến metadata hoặc ranking.

### 5.2. Quan hệ tăng đơn điệu (Monotonicity)

Một hàm F là đơn điệu tăng theo tập dữ liệu nếu:

\[
A \subseteq B \Rightarrow F(A) \leq F(B)
\]

Định nghĩa này cần một thứ tự phù hợp trên kết quả. Với phép đếm, F(A) <= F(B) có thể đúng khi thêm phần tử và không có bộ lọc bị ảnh hưởng. Với tổng số tiền không âm, thêm item có amount >= 0 làm tổng không giảm.

Nếu thêm phần tử âm, tổng có thể giảm. Nếu thêm bản ghi làm thay đổi phân nhóm hoặc deduplication, quan hệ có thể khác.

### 5.3. Quan hệ cộng tính

Với một phép tổng hợp độc lập trên các phần tử:

\[
F(A \cup B) = F(A) + F(B)
\]

Quan hệ này yêu cầu A và B rời nhau hoặc quy tắc xử lý trùng được xác định. Nó cũng yêu cầu không có giới hạn, ngưỡng, chiết khấu theo tổng, thuế lũy tiến hoặc tương tác giữa các phần tử làm thay đổi kết quả.

Ví dụ, tính tổng số lượng các mặt hàng có thể cộng tính. Nhưng tính phí vận chuyển theo tổng trọng lượng có thể không cộng tính nếu có mức phí theo bậc.

### 5.4. Quan hệ theo số lượng phần tử

Với một hàm đếm:

\[
count(A \cup \{x\}) = count(A) + 1
\]

Điều kiện:

- x được thêm đúng một lần.
- x thỏa điều kiện lọc.
- x chưa có trong tập nếu logic loại trùng.
- Không có phân trang hoặc giới hạn làm số kết quả hiển thị bị cắt.
- Không có quyền hoặc phạm vi tenant loại x.

Nếu x không thỏa filter, kết quả có thể giữ nguyên. Nếu x trùng bản ghi đã tồn tại và hệ thống deduplicate, kết quả cũng có thể giữ nguyên.

### 5.5. Khi mở rộng làm kết quả thay đổi không đơn điệu

Các trường hợp thường gặp:

- Top-N ranking: thêm một ứng viên tốt hơn có thể đẩy phần tử khác khỏi danh sách.
- Median: thêm một giá trị có thể làm median tăng hoặc giảm.
- Chiết khấu theo ngưỡng: thêm item có thể làm tỷ lệ giảm giá thay đổi trên toàn đơn.
- Phân trang: thêm bản ghi có thể làm phần tử dịch sang trang khác.
- Phân bổ tài nguyên: thêm yêu cầu có thể làm giảm phần cấp cho từng người.
- Deduplication: thêm bản ghi trùng không làm tăng số kết quả.
- Giới hạn dung lượng: thêm dữ liệu có thể khiến hệ thống từ chối toàn bộ request.

Trong các trường hợp này, MR phải mô tả quan hệ chính xác hoặc chọn một phép biến đổi khác.

## 6. Bất biến theo thay đổi biểu diễn

Thay đổi biểu diễn (representation transformation) tạo một đầu vào khác về hình thức nhưng được xem là cùng giá trị hoặc cùng ý nghĩa theo hợp đồng.

### 6.1. Chuẩn hóa khoảng trắng

Ví dụ hệ thống tìm kiếm có quy tắc bỏ khoảng trắng ở đầu/cuối truy vấn. Khi đó chuỗi có khoảng trắng ở hai đầu và chuỗi đã trim có thể cho cùng kết quả sau chuẩn hóa.

Nhưng không được tự giả định hệ thống loại khoảng trắng bên trong chuỗi, vì "New York" và "NewYork" có thể khác nghĩa.

### 6.2. Chữ hoa và chữ thường

Nếu định danh được quy định không phân biệt hoa/thường, các biểu diễn như:

- user@example.com
- USER@example.com

có thể tương đương sau chuẩn hóa.

Tuy nhiên, một số hệ thống phân biệt chữ hoa/thường ở tên người dùng, mã định danh hoặc trường dữ liệu. Cần kiểm tra hợp đồng từng trường.

Không áp dụng chuẩn hóa case cho mật khẩu nếu hệ thống quy định mật khẩu phân biệt chữ hoa/thường.

### 6.3. Unicode normalization

Hai chuỗi Unicode có thể hiển thị giống nhau nhưng có cách mã hóa khác nhau, ví dụ ký tự có dấu được biểu diễn bằng:

- Một code point dựng sẵn.
- Một ký tự cơ sở kết hợp dấu.

Nếu hợp đồng yêu cầu chuẩn hóa Unicode, các dạng tương đương phải được xử lý nhất quán. Cần xác định chuẩn NFC, NFD, NFKC hoặc quy tắc cụ thể. Không tự dùng NFKC nếu điều đó làm mất khác biệt có ý nghĩa trong dữ liệu định danh hoặc bảo mật.

### 6.4. Định dạng ngày giờ

Cùng một thời điểm có thể được biểu diễn bằng offset khác nhau:

- 2026-04-01T10:00:00+07:00
- 2026-04-01T03:00:00Z

Nếu hệ thống xử lý thời điểm theo instant, hai biểu diễn có thể tương đương. Nếu hệ thống xử lý giờ địa phương, lịch làm việc hoặc ngày lịch, chúng có thể không tương đương.

Phải xác định:

- Instant hay local datetime?
- Timezone nào là nguồn có thẩm quyền?
- Có chuẩn hóa sang UTC không?
- Có giữ nguyên offset đầu vào không?
- Giờ mùa hè (DST) có liên quan không?
- Độ chính xác là giây, mili giây hay microsecond?

### 6.5. Định dạng số và tiền tệ

Các biểu diễn "1,000", "1000" hoặc "1.000" có thể được hiểu khác nhau theo locale. Không thể coi chúng tương đương nếu parser dùng quy tắc locale khác nhau.

Với số tiền:

- 1000 VND và 10.00 USD không cùng giá trị chỉ vì chuỗi số gần nhau.
- Số thập phân có thể được làm tròn theo currency scale.
- Dấu phẩy có thể là dấu thập phân hoặc phân cách hàng nghìn.
- Chuỗi số và numeric value có thể có quy tắc parse khác nhau.

MR cần xác định currency, locale, scale và rounding rule.

### 6.6. Mã hóa hoặc serialization

Một payload JSON có thể có thứ tự key khác nhau mà vẫn mang cùng cấu trúc dữ liệu. Nếu API xử lý JSON theo ngữ nghĩa object, thứ tự key thường không ảnh hưởng. Nhưng chữ ký số trên byte sequence có thể phụ thuộc chính xác thứ tự hoặc canonicalization.

Cần phân biệt:

- Tương đương về cấu trúc dữ liệu.
- Tương đương về byte sequence.
- Tương đương sau canonicalization.
- Tương đương về hành vi nghiệp vụ.

Không dùng MR “đổi thứ tự JSON key vẫn cho cùng kết quả” với hệ thống xác thực chữ ký nếu chưa xác định quy trình canonicalization.

## 7. Xây dựng metamorphic relation có điều kiện

Một MR tốt cần có phát biểu đủ rõ để người khác có thể thực hiện và đánh giá.

### 7.1. Mẫu phát biểu

Có thể dùng cấu trúc:

- **MR ID:** mã quan hệ.
- **Mục tiêu:** thuộc tính hoặc quy tắc cần kiểm tra.
- **Input domain:** miền đầu vào.
- **Precondition:** điều kiện bắt buộc.
- **Transformation:** phép biến đổi.
- **Expected relation:** quan hệ giữa các kết quả.
- **Excluded cases:** trường hợp không áp dụng.
- **Requirement source:** nguồn phê duyệt.
- **Comparison rule:** cách so sánh kết quả.
- **Side effects:** các tác động phụ cần so sánh hoặc bỏ qua có lý do.

### 7.2. Ví dụ MR hoán vị

| Field | Đặc tả |
|---|---|
| MR ID | MR-ORDER-01 |
| Mục tiêu | Kiểm tra phép tính tổng tiền hàng |
| Input domain | Danh sách item có amount không âm |
| Precondition | Không có ưu tiên theo vị trí; không có ngưỡng theo thứ tự |
| Transformation | Đảo thứ tự item |
| Expected relation | Tổng tiền và số lượng item không đổi |
| Excluded cases | Quy tắc FIFO hoặc tie-break theo vị trí |
| Source | REQ-PRICE-01 |
| Comparison | So sánh total và multiset item ID |

### 7.3. Ví dụ MR mở rộng

| Field | Đặc tả |
|---|---|
| MR ID | MR-SEARCH-02 |
| Mục tiêu | Kiểm tra tìm kiếm theo điều kiện |
| Input domain | Dataset và query có filter xác định |
| Precondition | Bản ghi thêm vào không thỏa filter; không top-N |
| Transformation | Thêm một bản ghi không thỏa filter |
| Expected relation | Tập kết quả không đổi |
| Excluded cases | Có ranking dựa trên toàn bộ dataset hoặc facet count |
| Source | REQ-SEARCH-03 |
| Comparison | So sánh tập ID kết quả |

### 7.4. Ví dụ MR biểu diễn

| Field | Đặc tả |
|---|---|
| MR ID | MR-DATE-01 |
| Mục tiêu | Kiểm tra parser thời điểm |
| Input domain | Timestamp có offset hợp lệ |
| Precondition | Hợp đồng so sánh theo instant |
| Transformation | Chuyển cùng instant sang UTC |
| Expected relation | Instant được lưu và kết quả xử lý không đổi |
| Excluded cases | Luồng dựa trên local calendar date |
| Source | API-DATE-02 |
| Comparison | So sánh epoch instant và trạng thái xử lý |

## 8. Thiết kế test cho hoán vị

### 8.1. Chọn đối tượng có ngữ nghĩa không thứ tự

Các ứng viên thường gặp:

- Tập quyền.
- Danh sách điều kiện độc lập.
- Các dòng dữ liệu dùng để tổng hợp.
- Các bản ghi không có quan hệ ưu tiên.
- Bộ lọc kết hợp theo AND nếu hợp đồng coi thứ tự filter không quan trọng.
- Các phần tử đầu vào cho phép xử lý song song.

Không chọn dữ liệu có thứ tự nghiệp vụ như hàng đợi, lịch sử giao dịch, chuỗi sự kiện hoặc quy trình phê duyệt nhiều cấp.

### 8.2. Tạo nhiều hoán vị

Với một danh sách nhỏ, có thể thử:

- Danh sách ban đầu.
- Đảo ngược.
- Dịch vòng trái/phải.
- Hoán đổi hai vị trí.
- Một hoán vị ngẫu nhiên có seed.
- Các hoán vị có phần tử trùng.

Không cần thử mọi hoán vị nếu số phần tử lớn. Có thể chọn các phép biến đổi đại diện nhưng phải lưu seed và cách sinh để tái hiện.

### 8.3. Kiểm tra đúng loại kết quả

Tùy hợp đồng:

- Kết quả là tập hợp: so sánh tập ID.
- Kết quả là multiset: so sánh số lần xuất hiện từng ID.
- Kết quả là danh sách có thứ tự chuẩn: so sánh cả nội dung lẫn thứ tự chuẩn.
- Kết quả là số: so sánh chính xác hoặc theo tolerance.
- Kết quả là trạng thái: so sánh trạng thái và side effect.

Không sắp xếp cả hai output trước khi so sánh nếu thứ tự output chính là hành vi cần kiểm tra. Việc chuẩn hóa oracle quá mạnh có thể che giấu lỗi.

### 8.4. Ví dụ test case

| Test ID | Input gốc | Biến đổi | Kết quả cần giữ |
|---|---|---|---|
| TC-PERM-01 | Items A, B, C | C, B, A | Total và multiset ID |
| TC-PERM-02 | Quyền READ, WRITE | WRITE, READ | Tập quyền hiệu lực |
| TC-PERM-03 | Filter status, region | Đảo thứ tự filter | Tập bản ghi kết quả |
| TC-PERM-04 | Các số nguyên không âm | Hoán vị nhiều lần | Tổng chính xác |
| TC-PERM-05 | Item A, A, B | B, A, A | Multiset giữ số lần xuất hiện |

Mỗi test cần ghi tiền điều kiện. Ví dụ TC-PERM-03 chỉ hợp lệ nếu API định nghĩa các filter kết hợp độc lập và không có thứ tự ưu tiên.

## 9. Thiết kế test cho mở rộng và thu hẹp

### 9.1. Thêm một phần tử không ảnh hưởng kết quả

Một phép biến đổi hữu ích là thêm dữ liệu không thỏa điều kiện truy vấn. Kết quả tìm kiếm cần giữ nguyên nếu hệ thống không có ranking hoặc thống kê phụ thuộc toàn bộ dataset.

Ví dụ:

- Dataset D có 100 bản ghi.
- Query Q lọc trạng thái ACTIVE.
- Tạo r mới với status = ARCHIVED.
- Chạy tìm kiếm trên D và D ∪ {r}.
- So sánh tập ID kết quả.

Nếu API trả cả total count, facet hoặc metadata, cần xác định phần nào phải giữ nguyên và phần nào được phép thay đổi.

### 9.2. Thêm một phần tử phù hợp

Nếu thêm đúng một phần tử mới thỏa điều kiện, số lượng kết quả có thể tăng một khi:

- Không có deduplication.
- Không có top-N.
- Không có giới hạn.
- Bản ghi không thay thế hoặc cập nhật bản ghi cũ.
- Quyền truy cập không loại bản ghi.
- Dataset và query được cố định.

Nếu kết quả được sắp xếp và phân trang, trang đầu có thể thay đổi dù tổng số kết quả tăng một. So sánh tập ID toàn bộ phù hợp hơn so sánh một trang cụ thể.

### 9.3. Xóa một phần tử

Nếu xóa một bản ghi thỏa filter khỏi dataset, số lượng kết quả toàn cục có thể giảm một. Nhưng nếu bản ghi không tồn tại hoặc không thỏa filter, kết quả phải giữ nguyên theo điều kiện.

Cần phân biệt xóa vật lý, xóa mềm, vô hiệu hóa và ẩn theo quyền. Chúng có thể có hành vi khác nhau.

### 9.4. Mở rộng kích thước và phân trang

Thêm dữ liệu có thể làm thay đổi vị trí trang. MR nên kiểm tra các quan hệ như:

- Tổng số kết quả tăng theo số bản ghi mới thỏa điều kiện.
- Không có ID bị mất hoặc lặp giữa các trang.
- Hợp của các trang bao phủ tập kết quả theo snapshot.
- Thứ tự sắp xếp vẫn đúng theo khóa đã định.
- Cursor tiếp tục từ vị trí nhất quán.

Nếu API không bảo đảm snapshot consistency giữa các trang, việc thêm dữ liệu trong lúc phân trang có thể làm kết quả thay đổi. Test phải kiểm soát snapshot hoặc ghi rõ giả định.

### 9.5. Ví dụ tính tổng

Với phép tổng các số không âm:

\[
sum(A \cup \{x\}) = sum(A) + x
\]

Điều kiện:

- x >= 0 nếu muốn tính chất đơn điệu không giảm.
- Không có giới hạn số phần tử hoặc overflow.
- Không có discount, cap hoặc threshold làm thay đổi công thức.
- Phép tính dùng cùng đơn vị và quy tắc làm tròn.

Với dữ liệu tiền, nên dùng đơn vị nhỏ nhất hoặc decimal theo quy tắc đã xác nhận, không dùng floating-point tùy tiện.

## 10. Thiết kế test cho thay đổi biểu diễn

### 10.1. Chọn biểu diễn tương đương theo hợp đồng

Ví dụ:

- Chữ hoa/thường cho email nếu không phân biệt case theo chính sách.
- Khoảng trắng đầu/cuối nếu được trim.
- Unicode NFC/NFD nếu chuẩn hóa.
- Timestamp có offset khác nhau nhưng cùng instant.
- Thứ tự key JSON nếu xử lý theo cấu trúc object.
- Dạng số thập phân tương đương theo locale đã xác định.

Mỗi cặp biểu diễn cần có nguồn xác nhận. Không dùng “người đọc nhìn giống nhau” làm căn cứ duy nhất.

### 10.2. So sánh sau chuẩn hóa

Một số hệ thống không lưu biểu diễn gốc mà chuẩn hóa trước. Khi đó cần xác định điểm so sánh:

- Giá trị parse được.
- Giá trị chuẩn hóa.
- Giá trị lưu trữ.
- Kết quả nghiệp vụ.
- Phản hồi API.

Ví dụ, email đầu vào có thể được trim và lowercase trước khi lưu. MR có thể yêu cầu cùng tài khoản được nhận diện sau chuẩn hóa. Nhưng nếu hệ thống giữ nguyên display name, không nên yêu cầu toàn bộ response giống hệt.

### 10.3. Tách trường được chuẩn hóa và trường giữ nguyên

Trong một đối tượng có thể có nhiều trường với quy tắc khác nhau:

| Trường | Quy tắc |
|---|---|
| Email đăng nhập | Có thể lowercase theo policy |
| Mật khẩu | Giữ phân biệt hoa/thường |
| Display name | Có thể giữ nguyên cách viết |
| Search query | Có thể trim hoặc normalize theo contract |
| Signed payload | Có thể yêu cầu canonicalization chính xác |
| Local date | Không tự chuyển timezone nếu là ngày lịch |

MR nên chỉ biến đổi trường được phép, giữ nguyên các trường còn lại và so sánh đúng phần kết quả chịu ảnh hưởng.

### 10.4. Ví dụ timestamp

Đầu vào A:

~~~text
2026-04-01T10:00:00+07:00
~~~

Đầu vào B:

~~~text
2026-04-01T03:00:00Z
~~~

Nếu API định nghĩa trường là instant, hai đầu vào biểu diễn cùng thời điểm. Test có thể kiểm tra:

- Epoch timestamp bằng nhau.
- Thời điểm lưu trữ bằng nhau.
- Kết quả lọc theo khoảng instant không đổi.
- Không phát sinh sai lệch một ngày do timezone.
- Các trường hiển thị local time vẫn theo timezone được yêu cầu.

Nếu API định nghĩa ngày giao hàng là ngày lịch của địa phương, không áp dụng quan hệ này mà chưa xác định timezone nghiệp vụ.

### 10.5. Biên cần bổ sung

- Ngay trước nửa đêm địa phương.
- Đúng nửa đêm.
- Ngay sau nửa đêm.
- Offset dương và âm.
- Timestamp có/không có phần mili giây.
- Ngày chuyển DST nếu khu vực áp dụng.
- Giá trị không có timezone nếu hợp đồng quy định xử lý.

## 11. Các nhóm metamorphic relation phổ biến

Ngoài hoán vị, mở rộng và thay đổi biểu diễn, có thể dùng các nhóm quan hệ sau.

### 11.1. Tính bất biến theo phép biến đổi

Một phép biến đổi T không làm thay đổi thuộc tính quan sát:

\[
F(T(x)) = F(x)
\]

Ví dụ: hoán vị các điều kiện độc lập, thêm khoảng trắng ở nơi được chuẩn hóa, chuyển timestamp sang offset tương đương hoặc đổi thứ tự key JSON.

### 11.2. Tính cộng tính (Additivity)

\[
F(A \cup B) = F(A) + F(B)
\]

Ví dụ tổng số lượng hoặc tổng giá trị trên các tập rời nhau, khi không có quy tắc tương tác.

### 11.3. Tính đơn điệu (Monotonicity)

\[
A \subseteq B \Rightarrow F(A) \preceq F(B)
\]

Ký hiệu \preceq phải được định nghĩa theo loại kết quả. Ví dụ số lượng bản ghi không giảm khi thêm bản ghi phù hợp; tập quyền không tự mất quyền khi thêm quyền nếu chính sách hợp nhất là phép hợp.

### 11.4. Tính đối xứng (Symmetry)

Một phép đổi tên hoặc hoán đổi vai trò có thể làm kết quả đổi theo cùng phép biến đổi.

Ví dụ nếu hệ thống tính khoảng cách giữa hai điểm theo metric đối xứng:

\[
distance(a,b) = distance(b,a)
\]

Điều kiện: metric được định nghĩa đối xứng; không phải mọi hàm định tuyến hoặc chi phí di chuyển đều có tính chất này.

### 11.5. Tính nghịch đảo (Inverse relation)

Nếu T2 đảo ngược T1, có thể kỳ vọng:

\[
F(T_2(T_1(x))) \equiv F(x)
\]

Ví dụ mã hóa rồi giải mã theo cùng thuật toán và khóa phải khôi phục dữ liệu ban đầu theo hợp đồng. Với nén có mất dữ liệu, quan hệ nghịch đảo chính xác không áp dụng.

### 11.6. Quan hệ phân rã và kết hợp

Một dữ liệu có thể được chia thành các phần, xử lý riêng rồi kết hợp:

\[
F(A \cup B) = combine(F(A), F(B))
\]

Điều kiện phụ thuộc tính chất của combine, ranh giới phân đoạn, trạng thái và các quy tắc tương tác. Ví dụ tổng hợp số lượng có thể phân rã; xếp hạng toàn cục thường không thể chỉ ghép kết quả từng phần.

### 11.7. Quan hệ tăng/giảm có tỷ lệ

Một phép biến đổi có thể làm output đổi theo hệ số đã biết:

\[
F(kx) = kF(x)
\]

Ví dụ phép tính tuyến tính không có phí cố định hoặc ngưỡng. Nếu có phí cố định, rounding, cap hoặc thuế lũy tiến, quan hệ không còn đúng.

## 12. Các trường hợp phá vỡ quan hệ và cách xử lý

### 12.1. Side effect và trạng thái tích lũy

Hai lần chạy có thể không độc lập nếu lần đầu làm thay đổi database, cache, quota hoặc trạng thái tài khoản.

Ví dụ, chạy tạo đơn với x rồi chạy với π(x) có thể tạo hai đơn khác nhau và tiêu thụ tồn kho. So sánh output mà không reset hoặc cô lập trạng thái có thể dẫn đến kết luận sai.

Cách xử lý:

- Dùng fixture độc lập hoặc reset trạng thái.
- Dùng transaction rollback nếu phù hợp.
- Chạy trên snapshot dữ liệu cố định.
- So sánh cả side effect cần thiết.
- Ghi rõ phần side effect không nằm trong MR.

### 12.2. Không xác định (Nondeterminism)

Kết quả có thể phụ thuộc thời gian, random seed, thứ tự xử lý song song hoặc dữ liệu ngoài. Khi đó hai lần chạy có thể khác nhau dù MR đúng về mặt nghiệp vụ.

Cách xử lý:

- Cố định clock nếu thời gian không phải biến cần kiểm tra.
- Cố định seed hoặc cấu hình ngẫu nhiên khi phù hợp.
- Dùng stub cho dịch vụ ngoài.
- So sánh theo quan hệ thống kê hoặc tolerance nếu yêu cầu cho phép.
- Tách biến ngẫu nhiên có chủ đích khỏi biến gây nhiễu.

Không dùng tolerance rộng để che giấu sai lệch.

### 12.3. Cache và chỉ mục bất đồng bộ

Thêm dữ liệu vào database có thể chưa làm kết quả tìm kiếm thay đổi ngay do index cập nhật trễ. MR về mở rộng dữ liệu cần xác định:

- Read-after-write có được bảo đảm không?
- Có thời gian eventual consistency không?
- Phải đợi điều kiện nào trước khi so sánh?
- Cache có cần invalidation không?
- Kết quả có gắn version hoặc snapshot không?

Nếu không xác định trạng thái đồng bộ, test có thể báo lỗi giả.

### 12.4. Giới hạn và ngưỡng

Các giới hạn làm quan hệ thay đổi:

- Top-N.
- Max page size.
- Quota.
- Giới hạn dung lượng.
- Ngưỡng chiết khấu.
- Ngưỡng phân loại.
- Rate limit.

Phép mở rộng chỉ có thể áp dụng trước khi chạm giới hạn hoặc phải mô tả riêng hành vi khi chạm giới hạn.

### 12.5. Phép biến đổi làm mất thông tin

Một phép chuẩn hóa có thể không đảo ngược:

- Lowercase làm mất phân biệt case.
- Trim làm mất khoảng trắng có ý nghĩa.
- NFKC có thể gộp một số ký tự tương thích.
- Làm tròn số làm mất phần lẻ.
- Chuyển timezone có thể làm mất thông tin local representation nếu không lưu offset.

Chỉ dùng phép biến đổi đó khi hợp đồng quy định rõ sự tương đương.

## 13. Kiểm tra chính quan hệ biến đổi

Một MR cũng có thể sai hoặc quá rộng. Cần review MR như một yêu cầu kiểm thử.

### 13.1. Nguồn của MR

MR có thể được suy ra từ:

- Requirement.
- Acceptance criteria.
- API contract.
- Quy tắc toán học đã xác nhận.
- Invariant dữ liệu.
- Chính sách chuẩn hóa.
- Tính chất thuật toán được công bố.
- Quyết định nghiệp vụ.

Ghi nguồn và phiên bản. Nếu quan hệ chỉ dựa trên giả định của người kiểm thử, đánh dấu cần xác nhận.

### 13.2. Kiểm tra phản ví dụ cho MR

Trước khi dùng rộng, thử các trường hợp có khả năng phá vỡ quan hệ:

- Danh sách rỗng.
- Một phần tử.
- Phần tử trùng.
- Giá trị biên.
- Dữ liệu âm hoặc null.
- Trạng thái đặc biệt.
- Tổ hợp chạm ngưỡng.
- Side effect.
- Thứ tự có ý nghĩa.
- Dữ liệu thay đổi giữa hai lần chạy.

Nếu tìm được phản ví dụ, cần xác định:

- MR sai.
- Tiền điều kiện thiếu.
- Phép biến đổi tạo đầu vào ngoài miền.
- Kết quả cần so sánh chưa đúng.
- Hệ thống vi phạm requirement.

Không tự động sửa MR để loại phản ví dụ nếu chưa hiểu nguyên nhân.

### 13.3. Tránh MR vòng tròn

Nếu phép biến đổi và phép so sánh đều dùng cùng logic implementation, test có thể tự xác nhận.

Ví dụ hệ thống chuẩn hóa email sai theo cùng một hàm được gọi cả trong generator lẫn oracle. Cả hai đầu vào bị biến đổi theo cùng lỗi nên MR vẫn pass.

Nên:

- Dùng phép biến đổi đơn giản và độc lập.
- Dùng oracle hoặc chuẩn hóa tham chiếu có nguồn.
- Có ví dụ cố định để kiểm tra transformer.
- Review độc lập các điều kiện tương đương.
- Lưu input gốc, input biến đổi và kết quả đầy đủ.

## 14. Ví dụ thực hành: tìm kiếm với hoán vị và mở rộng

Giả sử API tìm kiếm nhận tập dữ liệu, bộ lọc trạng thái và khu vực. Requirement giả định quy định:

- Bộ lọc trạng thái và khu vực được kết hợp bằng AND.
- Thứ tự truyền các bộ lọc không ảnh hưởng kết quả.
- API trả tất cả ID phù hợp trong phạm vi truy vấn.
- Không có top-N hoặc ranking.
- Dataset được đọc từ cùng snapshot.

### 14.1. MR hoán vị bộ lọc

Đầu vào gốc:

~~~json
{
  "filters": [
    {"field": "status", "value": "ACTIVE"},
    {"field": "region", "value": "NORTH"}
  ]
}
~~~

Đầu vào biến đổi:

~~~json
{
  "filters": [
    {"field": "region", "value": "NORTH"},
    {"field": "status", "value": "ACTIVE"}
  ]
}
~~~

Quan hệ:

- Tập ID kết quả phải giống nhau.
- Total count phải giống nhau.
- Các metadata không phụ thuộc thứ tự phải giống nhau.
- Log hoặc trace có thể khác thứ tự xử lý nội bộ, nhưng hành vi quan sát theo contract phải tương đương.

Tiền điều kiện:
- Không có priority filter.
- Không có duplicate filter gây semantics đặc biệt.
- Cùng snapshot và quyền truy cập.

### 14.2. MR mở rộng với bản ghi không phù hợp

Dataset gốc có các bản ghi:

| ID | Status | Region |
|---|---|---|
| A | ACTIVE | NORTH |
| B | ACTIVE | SOUTH |
| C | ARCHIVED | NORTH |

Query: status = ACTIVE AND region = NORTH.

Thêm bản ghi D với status = ARCHIVED, region = NORTH. D không thỏa filter status. Theo điều kiện đã nêu, tập kết quả phải giữ nguyên.

### 14.3. MR mở rộng với bản ghi phù hợp

Thêm bản ghi E với status = ACTIVE, region = NORTH. Nếu ID E mới, không bị deduplicate và API không có giới hạn, tập kết quả mới phải bằng tập cũ cộng E; total count tăng một.

### 14.4. Test case

| Test ID | Phép biến đổi | Tiền điều kiện | Quan hệ mong đợi |
|---|---|---|---|
| TC-MR-01 | Đảo thứ tự filter | Filter độc lập, cùng snapshot | Tập ID và count không đổi |
| TC-MR-02 | Thêm bản ghi không phù hợp | Không ranking/top-N | Tập ID không đổi |
| TC-MR-03 | Thêm bản ghi phù hợp mới | Không dedup, không limit | Tập ID thêm đúng một ID, count +1 |
| TC-MR-04 | Thêm bản ghi trùng ID | Quy tắc uniqueness/dedup đã rõ | Kết quả theo contract, không tự giả định |
| TC-MR-05 | Thêm bản ghi phù hợp khi top-N bật | Có ranking | Không dùng MR count +1; kiểm tra quan hệ top-N riêng |

## 15. Ví dụ thực hành: thay đổi biểu diễn ngày giờ

Giả sử API nhận trường created_at và requirement xác nhận giá trị được hiểu là một instant, lưu chuẩn hóa UTC.

### 15.1. Cặp đầu vào

~~~text
Input A: 2026-04-01T10:00:00+07:00
Input B: 2026-04-01T03:00:00Z
~~~

Hai biểu diễn cùng instant. Test gửi hai request trong fixture độc lập và kiểm tra:

- Thời điểm chuẩn hóa bằng nhau.
- Bộ lọc theo khoảng instant trả cùng kết quả.
- Không phát sinh sai lệch một ngày do timezone.
- Dữ liệu được lưu theo quy tắc UTC.
- Các trường hiển thị local time vẫn theo timezone được yêu cầu.

### 15.2. Trường hợp không áp dụng

Nếu API nhận delivery_date là ngày lịch của địa phương, hai chuỗi thời gian trên không nhất thiết tương đương. Không chuyển thành UTC rồi so sánh như instant khi yêu cầu nói về ngày địa phương.

## 16. Quy trình thiết kế test theo quan hệ biến đổi

1. **Chọn hành vi:** xác định chức năng hoặc quy tắc khó có oracle trực tiếp.
2. **Xác định nguồn:** requirement, contract, invariant hoặc quy tắc toán học.
3. **Chọn đầu vào gốc:** tạo dữ liệu đại diện và có thể tái tạo.
4. **Xác định phép biến đổi:** hoán vị, thêm/bớt, chuẩn hóa, đổi biểu diễn hoặc phép biến đổi khác.
5. **Viết tiền điều kiện:** xác định khi nào MR có hiệu lực.
6. **Viết quan hệ kết quả:** nêu rõ trường, tập, thứ tự, số lượng hoặc tolerance cần so sánh.
7. **Xác định ngoại lệ:** giới hạn, duplicate, thứ tự nghiệp vụ, side effect, timezone và trạng thái.
8. **Tạo input biến đổi:** chỉ thay đổi chiều được phép; giữ nguyên các yếu tố khác.
9. **Cô lập trạng thái:** dùng fixture, snapshot hoặc reset để tránh lần chạy trước ảnh hưởng lần sau.
10. **Thực thi cả hai phía:** lưu output, trạng thái và side effect.
11. **Đánh giá MR:** kiểm tra quan hệ, không chỉ kiểm tra từng output riêng.
12. **Phân tích phản ví dụ:** xác định lỗi hệ thống, tiền điều kiện thiếu hay MR sai.
13. **Truy vết:** liên kết MR, test case và requirement.
14. **Bảo trì:** đánh giá lại khi quy tắc, dữ liệu hoặc cấu hình thay đổi.

## 17. Mẫu biểu dùng trong thực tế

### 17.1. Mẫu đăng ký metamorphic relation

| Field | Nội dung |
|---|---|
| MR ID | MR-001 |
| Name | Tên quan hệ |
| Requirement ID | REQ-001 |
| Target function | API hoặc chức năng |
| Input domain | Miền đầu vào |
| Preconditions | Điều kiện áp dụng |
| Transformation | Phép biến đổi |
| Expected relation | Quan hệ kết quả |
| Comparison rule | Exact / Set / Multiset / Tolerance |
| Excluded cases | Các trường hợp không áp dụng |
| Side effects | Side effect cần kiểm tra |
| Approval | Người xác nhận và trạng thái |

### 17.2. Mẫu test case gốc–biến đổi

| Field | Original run | Transformed run |
|---|---|---|
| Test ID | TC-MR-001-A | TC-MR-001-B |
| Input ID | INPUT-001 | INPUT-001-T |
| Transformation | Không áp dụng | Permute items |
| Preconditions | P-01, P-02 | P-01, P-02 |
| Input | Dữ liệu gốc | Dữ liệu sau biến đổi |
| Output | Output A | Output B |
| Relation | Hai output phải tương đương theo MR-001 | Hai output phải tương đương theo MR-001 |
| Result | Pass / Fail / Not applicable | Pass / Fail / Not applicable |

Trong test management tool, có thể lưu một test case cha và hai lần chạy con để quan hệ được thể hiện rõ.

### 17.3. Mẫu điều kiện áp dụng và ngoại lệ

| Condition ID | Điều kiện | Áp dụng MR | Bằng chứng |
|---|---|---|---|
| PRE-01 | Không có thứ tự ưu tiên | Có | REQ-ORDER-01 |
| PRE-02 | Cùng snapshot dữ liệu | Có | Test setup |
| PRE-03 | Top-N đang bật | Không áp dụng MR tập kết quả bất biến | API contract |
| PRE-04 | Dữ liệu có duplicate | Cần xác định multiset/dedup semantics | Data policy |

### 17.4. Mẫu phân tích phản ví dụ

| Field | Nội dung |
|---|---|
| Counterexample ID | CE-001 |
| MR ID | MR-001 |
| Original input | Dữ liệu gốc |
| Transformed input | Dữ liệu biến đổi |
| Original output | Kết quả gốc |
| Transformed output | Kết quả biến đổi |
| Failed relation | Phần quan hệ bị vi phạm |
| Preconditions satisfied? | Yes / No / Unknown |
| Suspected cause | Product defect / MR defect / Setup issue |
| Requirement reference | REQ hoặc Rule ID |
| Reproduction seed | Seed hoặc fixture |
| Resolution | Defect / Update MR / Clarify requirement |

### 17.5. Mẫu truy vết

| Requirement | Metamorphic relation | Test cases | Evidence |
|---|---|---|---|
| REQ-SEARCH-01 | MR-SEARCH-01 | TC-MR-01, TC-MR-02 | Output pair và snapshot |
| REQ-PRICE-02 | MR-PRICE-01 | TC-MR-03 | Tổng tiền trước/sau |
| API-DATE-02 | MR-DATE-01 | TC-MR-04 | Instant đã chuẩn hóa |

## 18. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
|---|---|---|
| Cho rằng hoán vị luôn bảo toàn kết quả | Bỏ qua FIFO, ưu tiên hoặc tie-break | Xác nhận ngữ nghĩa thứ tự trước |
| Cho rằng thêm dữ liệu luôn làm kết quả tăng | Sai với top-N, median, quota và ranking | Phát biểu quan hệ theo loại hàm |
| Coi hai biểu diễn nhìn giống là tương đương | Sai Unicode, timezone, locale hoặc bảo mật | Dựa vào hợp đồng chuẩn hóa |
| Không ghi tiền điều kiện | Áp dụng MR ngoài phạm vi | Ghi precondition và excluded cases |
| So sánh sai kiểu kết quả | Set comparison che giấu duplicate hoặc thứ tự | Chọn exact, set, multiset hoặc tolerance đúng |
| Bỏ qua side effect | Output giống nhưng dữ liệu bị ghi trùng | So sánh state và side effect cần thiết |
| Không cô lập lần chạy | Lần chạy trước ảnh hưởng lần sau | Reset hoặc dùng snapshot độc lập |
| Dùng tolerance tùy ý | Che giấu sai lệch | Lấy tolerance từ yêu cầu và độ chính xác |
| Dùng transformer cùng logic implementation | Lỗi tự xác nhận | Dùng phép biến đổi độc lập và review |
| Không giữ seed và cặp input | Khó tái hiện phản ví dụ | Lưu original, transformed, seed và output |
| Áp dụng MR cho dữ liệu ngoài miền | Test fail giả | Kiểm tra miền và tiền điều kiện |
| Không có negative test | Bỏ sót cách hệ thống xử lý phép biến đổi bị cấm | Tách test âm theo contract |

## 19. Checklist trước khi bàn giao

- [ ] Hành vi cần kiểm thử và nguồn yêu cầu đã được xác định.
- [ ] Mỗi metamorphic relation có ID và mô tả rõ.
- [ ] Input gốc và input biến đổi được lưu.
- [ ] Phép biến đổi được định nghĩa có thể tái tạo.
- [ ] Tiền điều kiện và miền áp dụng được ghi rõ.
- [ ] Quan hệ kết quả chỉ rõ trường hoặc thuộc tính được so sánh.
- [ ] Hoán vị chỉ dùng khi thứ tự không có ý nghĩa theo hợp đồng.
- [ ] Phần tử trùng được xử lý theo list, set hoặc multiset đúng ngữ nghĩa.
- [ ] Mở rộng dữ liệu có quan hệ cụ thể, không giả định đơn điệu vô điều kiện.
- [ ] Top-N, phân trang, deduplication, quota và threshold được xem xét.
- [ ] Thay đổi biểu diễn có nguồn xác nhận về chuẩn hóa.
- [ ] Timezone, locale, Unicode và rounding được xét khi liên quan.
- [ ] Side effect, trạng thái và snapshot được kiểm soát.
- [ ] Tolerance có căn cứ nếu kết quả không so sánh chính xác.
- [ ] Generator, transformer và oracle không tự xác nhận lẫn nhau.
- [ ] Có test cho trường hợp tiền điều kiện không thỏa nếu thuộc phạm vi.
- [ ] Phản ví dụ được lưu cùng hai input và hai output.
- [ ] Test case truy vết đến MR và requirement.
- [ ] Quan hệ được review lại khi requirement hoặc contract thay đổi.

## Kết luận

Metamorphic testing kiểm tra quan hệ giữa kết quả của nhiều lần chạy khi oracle cho một đầu vào riêng lẻ khó xác định. Hoán vị, mở rộng dữ liệu và thay đổi biểu diễn là các phép biến đổi hữu ích, nhưng mỗi phép chỉ tạo ra một quan hệ đúng trong phạm vi điều kiện đã xác định.

Để thiết kế test đáng tin cậy, hãy ghi rõ đầu vào gốc, phép biến đổi, tiền điều kiện, quan hệ kết quả, ngoại lệ và nguồn yêu cầu. Hoán vị chỉ bảo toàn kết quả khi thứ tự không mang ý nghĩa; mở rộng chỉ có tính đơn điệu hoặc cộng tính khi không có ngưỡng và tương tác phá vỡ quan hệ; thay đổi biểu diễn chỉ tương đương khi hợp đồng xác định cách chuẩn hóa. So sánh đúng loại kết quả, cô lập trạng thái giữa các lần chạy và lưu phản ví dụ giúp biến quan hệ biến đổi thành bằng chứng kiểm thử có thể truy vết.

