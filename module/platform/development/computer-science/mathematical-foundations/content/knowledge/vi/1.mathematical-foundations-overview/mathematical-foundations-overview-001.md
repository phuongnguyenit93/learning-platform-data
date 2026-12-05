# Toán học giải quyết những bài toán nào trong khoa học máy tính

Toán học giúp khoa học máy tính trả lời những câu hỏi cốt lõi: làm thế nào biểu diễn dữ liệu và mối liên hệ giữa chúng, điều kiện nào xác định một kết quả hợp lệ, vì sao một thuật toán luôn cho kết quả đúng, và tài nguyên cần thiết tăng lên ra sao khi dữ liệu lớn dần. Vì vậy, toán học trong khoa học máy tính không chỉ dùng để tính số. Nó cung cấp ngôn ngữ để mô hình hóa vấn đề, công cụ để lập luận và phương pháp để đánh giá lời giải.

Trong nền tảng toán học cho khoa học máy tính, các ý tưởng về logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc xuất hiện xuyên suốt. Chúng giúp biến một mô tả đời thường thành mô hình đủ chính xác để thiết kế và phân tích chương trình.

## 1. Từ vấn đề thực tế đến mô hình toán học

Máy tính xử lý dữ liệu theo những cấu trúc và quy tắc xác định. Trước khi chọn cấu trúc dữ liệu hay viết thuật toán, ta cần trả lời ba câu hỏi:

1. **Đối tượng nào đang được xét?** Ví dụ: người dùng, đơn hàng, thành phố, tác vụ hoặc ký tự trong một chuỗi.
2. **Đối tượng có những mối liên hệ nào?** Ví dụ: người dùng sở hữu đơn hàng, một thành phố nối với thành phố khác, hoặc một tác vụ phụ thuộc vào tác vụ khác.
3. **Ta cần tìm hoặc chứng minh điều gì?** Ví dụ: một phần tử có tồn tại hay không, có đường đi hay không, thứ tự nào hợp lệ, hoặc thuật toán có luôn trả về đáp án đúng không.

Toán học cung cấp cách mô tả các thành phần đó. Khi mô hình đã rõ, ta có thể chọn cách lưu trữ, xây dựng thuật toán và phân tích giới hạn của lời giải.

## 2. Biểu diễn dữ liệu và cấu trúc bằng tập hợp, quan hệ, hàm

### Tập hợp: xác định các phần tử cần quan tâm

Tập hợp mô tả một nhóm đối tượng mà ta xem như một đơn vị. Nếu `U` là tập tất cả người dùng và `A` là tập người dùng đang hoạt động, thì `A ⊆ U` diễn tả rằng mọi phần tử của `A` đều thuộc `U`.

Các phép toán tập hợp diễn tả những thao tác thường gặp trong hệ thống:

- `A ∪ B`: phần tử thuộc `A` hoặc `B`, tương ứng với việc gộp hai nhóm.
- `A ∩ B`: phần tử đồng thời thuộc cả `A` và `B`, tương ứng với việc tìm phần giao.
- `A \ B`: phần tử thuộc `A` nhưng không thuộc `B`, tương ứng với việc loại trừ một nhóm.
- `x ∈ A`: kiểm tra một đối tượng có thuộc nhóm hay không.

Ví dụ, một hệ thống có thể xác định người dùng được phép truy cập một chức năng bằng cách lấy giao giữa nhóm người dùng đang hoạt động và nhóm có quyền phù hợp. Mô hình tập hợp làm rõ chính xác ai nằm trong kết quả.

### Quan hệ: mô tả cách các đối tượng liên kết

Quan hệ hai ngôi từ tập `A` đến tập `B` là một tập con của tích Descartes `A × B`. Cặp `(a, b)` thuộc quan hệ có nghĩa là `a` có một liên hệ được định nghĩa với `b`.

Ví dụ, quan hệ `Prerequisite` có thể chứa cặp `(Toán rời rạc, Phân tích thuật toán)` để biểu diễn rằng môn thứ nhất là điều kiện tiên quyết của môn thứ hai. Quan hệ giữa các thành phố có thể biểu diễn đường nối; quan hệ giữa người dùng và tài nguyên có thể biểu diễn quyền sở hữu.

Một số tính chất quan hệ giúp phân loại cấu trúc:

- **Phản xạ:** mọi phần tử có quan hệ với chính nó.
- **Đối xứng:** nếu `a` liên hệ với `b` thì `b` cũng liên hệ với `a`.
- **Bắc cầu:** nếu `a` liên hệ với `b` và `b` liên hệ với `c` thì `a` liên hệ với `c`.

Chẳng hạn, quan hệ “có cùng mã định danh chuẩn hóa” có thể được mô hình hóa như một quan hệ tương đương nếu nó phản xạ, đối xứng và bắc cầu. Quan hệ “đứng trước trong thứ tự” thường có tính bắc cầu và bất đối xứng. Việc nhận ra tính chất này giúp chọn cấu trúc phù hợp và tránh suy luận sai.

### Hàm: mô tả phép biến đổi có quy tắc

Hàm `f: A → B` gán cho mỗi phần tử đầu vào trong `A` đúng một giá trị đầu ra trong `B`. Ví dụ, hàm `normalize` nhận một chuỗi và trả về phiên bản đã chuẩn hóa; hàm tính thuế nhận thông tin giao dịch và trả về số thuế theo một quy tắc.

Hàm giúp mô tả rõ đầu vào, đầu ra và cách ghép các phép biến đổi. Nếu `f: A → B` và `g: B → C`, phép hợp thành `g ∘ f` nhận đầu vào thuộc `A`, áp dụng `f` trước rồi áp dụng `g` để tạo kết quả thuộc `C`. Ý tưởng này xuất hiện trong pipeline xử lý dữ liệu, chuỗi bước chuyển đổi và thiết kế API.

### Đồ thị: một mô hình quan hệ có cấu trúc

Đồ thị `G = (V, E)` gồm tập đỉnh `V` và tập cạnh `E`. Đỉnh biểu diễn đối tượng; cạnh biểu diễn mối liên hệ giữa các đối tượng. Cạnh có thể có hướng hoặc vô hướng, có trọng số hoặc không có trọng số.

Ví dụ, các tác vụ xây dựng phần mềm có thể được biểu diễn thành đồ thị có hướng: nếu tác vụ `A` phải hoàn tất trước `B`, ta tạo cạnh `A → B`.

```mermaid
flowchart LR
    A[Phân tích yêu cầu] --> B[Thiết kế]
    B --> C[Lập trình]
    B --> D[Chuẩn bị kiểm thử]
    C --> E[Tích hợp]
    D --> E
```

Từ mô hình này, ta có thể hỏi: có chu trình phụ thuộc hay không, những tác vụ nào có thể chạy song song, và thứ tự thực hiện nào thỏa mãn mọi ràng buộc. Những câu hỏi đó là nền tảng của lập lịch, phân tích mạng và duyệt đồ thị.

## 3. Logic: diễn đạt điều kiện và quy tắc

Logic mệnh đề xử lý các phát biểu có giá trị đúng hoặc sai. Các phép `¬` (phủ định), `∧` (và), `∨` (hoặc), `→` (kéo theo) và `↔` (khi và chỉ khi) giúp diễn tả quy tắc của chương trình một cách chính xác.

Giả sử yêu cầu là: “Nếu đơn hàng đã thanh toán thì đơn hàng phải có giao dịch thanh toán”. Có thể mô tả bằng vị từ:

\[
\forall o\; (Paid(o) \rightarrow \exists t\; TransactionOf(t,o))
\]

Trong đó `Paid(o)` nghĩa là đơn hàng `o` đã thanh toán và `TransactionOf(t,o)` nghĩa là giao dịch `t` thuộc đơn hàng `o`. Công thức thể hiện rõ rằng điều kiện về giao dịch áp dụng cho mọi đơn hàng đã thanh toán.

Logic vị từ mở rộng cách diễn đạt bằng biến, vị từ và lượng từ:

- `∀x P(x)`: mọi `x` trong miền đang xét đều thỏa mãn `P`.
- `∃x P(x)`: tồn tại ít nhất một `x` thỏa mãn `P`.

Các ý tưởng này có mặt trong điều kiện `if`, biểu thức Boolean, truy vấn cơ sở dữ liệu, kiểm tra quyền truy cập, ràng buộc dữ liệu và đặc tả phần mềm. Khi điều kiện được viết rõ, nhóm phát triển dễ phát hiện trường hợp bị bỏ sót, chẳng hạn nhầm giữa “mọi” và “tồn tại ít nhất một”.

## 4. Chứng minh: giải thích vì sao thuật toán đúng

Một chương trình chạy được trên vài ví dụ chưa đủ để kết luận nó đúng với mọi đầu vào hợp lệ. Chứng minh toán học giúp xác lập kết luận tổng quát dựa trên giả thiết và lập luận có thể kiểm tra.

Một cách mô tả tính đúng đắn là dùng **tiền điều kiện** và **hậu điều kiện**:

- Tiền điều kiện nêu những gì phải đúng trước khi thuật toán chạy.
- Hậu điều kiện nêu kết quả phải đúng sau khi thuật toán hoàn tất.

Ví dụ, thuật toán tìm kiếm nhị phân cần tiền điều kiện rằng dãy đã được sắp xếp. Hậu điều kiện là trả về vị trí của phần tử nếu phần tử tồn tại, hoặc thông báo không tìm thấy nếu nó không tồn tại. Nếu đầu vào không được sắp xếp, lập luận đúng đắn của tìm kiếm nhị phân không còn áp dụng.

### Quy nạp toán học và vòng lặp

Quy nạp thường được dùng để chứng minh một mệnh đề đúng với mọi số nguyên trong một miền, hoặc chứng minh một thuộc tính được duy trì qua các bước lặp.

Xét thuật toán tính tổng các số nguyên từ `1` đến `n`:

```text
sum = 0
for i = 1 to n:
    sum = sum + i
return sum
```

Ta muốn chứng minh kết quả bằng `n(n + 1) / 2` với `n ≥ 0`.

1. **Cơ sở:** khi `n = 0`, vòng lặp không chạy, `sum = 0`; công thức cũng cho `0(0 + 1) / 2 = 0`.
2. **Giả thiết quy nạp:** giả sử tổng từ `1` đến `n` bằng `n(n + 1) / 2`.
3. **Bước quy nạp:** khi thêm số `n + 1`, tổng mới là

   \[
   \frac{n(n+1)}{2} + (n+1)
   = \frac{(n+1)(n+2)}{2}.
   \]

   Đây chính là công thức cần chứng minh cho `n + 1`.

Do đó công thức đúng với mọi `n ≥ 0`. Lập luận này cũng giải thích vì sao vòng lặp cộng lần lượt từng số tạo ra kết quả mong muốn.

Trong phân tích chương trình, ta còn dùng **bất biến vòng lặp**: một mệnh đề phải đúng trước vòng lặp và tiếp tục đúng sau mỗi lần lặp. Để chứng minh, cần chỉ ra bất biến đúng lúc bắt đầu, được bảo toàn qua một lần lặp, và khi vòng lặp kết thúc thì bất biến đủ để suy ra hậu điều kiện. Một chứng minh đầy đủ thường phải xem xét cả tính đúng đắn của kết quả lẫn việc thuật toán có kết thúc hay không.

## 5. Độ phức tạp: ước lượng tài nguyên khi dữ liệu tăng

Một thuật toán đúng vẫn có thể không thực tế nếu cần quá nhiều thời gian hoặc bộ nhớ. Phân tích độ phức tạp mô tả cách lượng tài nguyên tăng theo kích thước đầu vào, thường ký hiệu kích thước là `n`.

Ký hiệu tiệm cận như `O(1)`, `O(log n)`, `O(n)` và `O(n²)` giúp so sánh tốc độ tăng trưởng mà không phụ thuộc vào một máy cụ thể hay một phép đo thời gian đơn lẻ. `O(g(n))` biểu thị một chặn trên tiệm cận theo nghĩa toán học; trong thực hành, người ta thường dùng nó để mô tả trường hợp xấu nhất, nhưng cần nêu rõ đang phân tích trường hợp nào.

| Dạng tăng trưởng | Ví dụ thường gặp | Ý nghĩa trực quan |
|---|---|---|
| `O(1)` | Truy cập phần tử mảng theo chỉ số | Số thao tác không tăng theo `n` trong mô hình truy cập thông thường |
| `O(log n)` | Tìm kiếm nhị phân trên dãy đã sắp xếp | Mỗi bước thu hẹp đáng kể miền tìm kiếm |
| `O(n)` | Duyệt toàn bộ danh sách một lần | Công việc tăng tỷ lệ với số phần tử |
| `O(n log n)` | Một số thuật toán sắp xếp hiệu quả | Tăng nhanh hơn tuyến tính nhưng chậm hơn bậc hai khi `n` lớn |
| `O(n²)` | So sánh mọi cặp phần tử | Số cặp tăng theo bình phương kích thước đầu vào |
| `O(2^n)` | Duyệt mọi tập con của `n` phần tử | Không gian tìm kiếm tăng rất nhanh |

Ví dụ, vòng lặp sau xét mọi cặp chỉ số khác nhau trong một danh sách có `n` phần tử:

```text
for i = 0 to n - 1:
    for j = i + 1 to n - 1:
        compare(items[i], items[j])
```

Số cặp được xét là `n(n - 1) / 2`, vì vậy số phép so sánh có bậc tăng trưởng `O(n²)`. Khi `n` tăng gấp đôi, lượng công việc chính tăng xấp xỉ bốn lần. Điều này có thể chấp nhận với dữ liệu nhỏ nhưng trở thành nút thắt khi dữ liệu lớn.

Độ phức tạp không trực tiếp cho biết chương trình chạy mất bao nhiêu giây. Thời gian thực tế còn phụ thuộc vào phần cứng, ngôn ngữ, cách cài đặt, dữ liệu đầu vào và hằng số ẩn. Phân tích tiệm cận giúp dự đoán xu hướng và so sánh thiết kế khi kích thước đầu vào tăng.

## 6. Đếm, cấu trúc rời rạc và các miền ứng dụng khác

Nhiều bài toán khoa học máy tính có không gian lựa chọn rất lớn. Tổ hợp học giúp đếm số cấu hình, cách sắp xếp hoặc tập con mà không cần liệt kê từng trường hợp. Chẳng hạn, một tập có `n` phần tử có `2^n` tập con; kết quả này giúp nhận ra vì sao thuật toán thử mọi tập con có thể trở nên quá tốn kém.

Một số nhánh toán học khác cũng hỗ trợ các lĩnh vực chuyên biệt:

- **Lý thuyết số và số học modulo:** hỗ trợ các thuật toán mật mã và phép tính trên số nguyên.
- **Xác suất:** mô hình hóa tính ngẫu nhiên, lấy mẫu, độ tin cậy và hiệu năng kỳ vọng của thuật toán ngẫu nhiên.
- **Đại số tuyến tính:** biểu diễn và biến đổi vector, ma trận; là nền tảng quan trọng trong đồ họa, xử lý tín hiệu và học máy.
- **Giải tích và thống kê:** hỗ trợ tối ưu hóa, mô hình liên tục, suy luận từ dữ liệu và huấn luyện nhiều mô hình học máy.

Như vậy, toán rời rạc là nền tảng đặc biệt quan trọng để hiểu cấu trúc dữ liệu, logic và thuật toán, nhưng khoa học máy tính còn sử dụng nhiều nhánh toán học khác tùy theo loại bài toán.

## 7. Một quy trình dùng toán học để giải quyết bài toán

Khi gặp một yêu cầu mới, có thể đi qua các bước sau:

1. **Xác định đối tượng và phạm vi:** dữ liệu gồm những gì, đầu vào hợp lệ là gì, kết quả cần trả về là gì.
2. **Lập mô hình:** chọn tập hợp, quan hệ, hàm, đồ thị, dãy hoặc cấu trúc thích hợp; ghi rõ các giả thiết.
3. **Biểu diễn yêu cầu bằng logic:** nêu điều kiện, ràng buộc và trường hợp biên.
4. **Chọn thuật toán:** dựa trên cấu trúc mô hình và mục tiêu cần đạt.
5. **Lập luận về tính đúng đắn:** chứng minh thuật toán thỏa mãn hậu điều kiện và kết thúc với đầu vào hợp lệ.
6. **Phân tích tài nguyên:** ước lượng thời gian và bộ nhớ theo kích thước đầu vào.
7. **Kiểm thử và đo đạc:** kiểm tra cách cài đặt thực tế, đặc biệt ở trường hợp biên và quy mô dữ liệu dự kiến.

Ví dụ với bài toán tìm đường giao hàng, ta mô hình hóa địa điểm thành đỉnh và tuyến đường thành cạnh có trọng số. Điều kiện đầu vào xác định điểm xuất phát, điểm đích và những tuyến đường được phép đi. Thuật toán tìm đường tạo ra một lộ trình; chứng minh cần làm rõ lộ trình đó thỏa mãn yêu cầu tối ưu trong các giả thiết đã đặt ra; phân tích độ phức tạp giúp đánh giá khả năng xử lý khi số địa điểm và tuyến đường tăng.

## 8. Chứng minh và kiểm thử bổ trợ cho nhau

Chứng minh toán học trả lời câu hỏi thuật toán có đúng theo mô hình và giả thiết hay không. Kiểm thử giúp phát hiện lỗi trong mã nguồn, dữ liệu, cấu hình và những giả thiết bị hiểu sai khi triển khai. Một thuật toán được chứng minh đúng vẫn có thể được cài đặt sai; ngược lại, việc vượt qua nhiều ca kiểm thử không tự nó chứng minh thuật toán đúng với mọi đầu vào.

Tương tự, độ phức tạp mô tả xu hướng tăng trưởng theo mô hình tính toán, còn đo đạc thực tế cho biết hiệu năng trên môi trường cụ thể. Kết hợp mô hình, chứng minh, phân tích và kiểm thử giúp đánh giá lời giải từ cả góc độ lý thuyết lẫn triển khai.

## Kết luận

Toán học giúp khoa học máy tính biểu diễn dữ liệu và quan hệ, mô tả điều kiện, chứng minh tính đúng đắn, đếm không gian lựa chọn và phân tích sự tăng trưởng của tài nguyên. Logic làm rõ quy tắc; tập hợp, quan hệ, hàm và đồ thị tạo mô hình; chứng minh và quy nạp xác lập tính đúng; phân tích độ phức tạp đánh giá khả năng mở rộng. Nắm được các công cụ này giúp người học chuyển từ việc chỉ viết chương trình chạy được sang việc xây dựng lời giải có mô hình rõ ràng, có căn cứ và có thể phân tích.
