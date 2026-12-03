# Phân biệt tỉ số cạnh tranh với bảo đảm xấp xỉ cho bài toán ngoại tuyến

Thuật toán trực tuyến phải đưa ra quyết định khi dữ liệu đến từng phần và chưa biết các yêu cầu tương lai. Thuật toán ngoại tuyến được biết toàn bộ đầu vào trước khi chọn lời giải. Vì thiếu thông tin tương lai, một thuật toán trực tuyến thường được đánh giá bằng cách so sánh chi phí của nó với lời giải tối ưu ngoại tuyến trên cùng chuỗi yêu cầu.

Tỉ số cạnh tranh (competitive ratio) đo mức chi phí mà thuật toán trực tuyến phải trả so với đối thủ tối ưu biết trước toàn bộ chuỗi. Bảo đảm xấp xỉ (approximation ratio) đánh giá một thuật toán ngoại tuyến có lời giải gần tối ưu đến mức nào trên một instance đã biết. Hai đại lượng đều dùng nghiệm tối ưu làm mốc, nhưng khác nhau về thông tin sẵn có, cách chọn trường hợp xấu nhất và mô hình thuật toán.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích trực tuyến cần phân biệt rõ chi phí do thiếu thông tin tương lai với sai số do chấp nhận lời giải gần tối ưu. Bài này định nghĩa tỉ số cạnh tranh và tỉ số xấp xỉ, giải thích đối thủ và chuỗi yêu cầu, minh họa bằng Ski Rental và Vertex Cover, rồi chỉ ra cách công bố đúng loại bảo đảm.

## 1. Bài toán trực tuyến và ngoại tuyến

**Bài toán trực tuyến (online problem):** đầu vào xuất hiện theo một chuỗi yêu cầu. Thuật toán phải quyết định xử lý từng yêu cầu khi nó đến; quyết định trước đó thường không thể thay đổi hoặc chỉ có thể thay đổi với chi phí.

**Bài toán ngoại tuyến (offline problem):** thuật toán được cung cấp toàn bộ instance trước khi đưa ra lời giải. Nó có thể dùng thông tin về các phần tử hoặc yêu cầu tương lai để chọn quyết định tốt hơn.

Ví dụ, một hệ thống cache nhận các yêu cầu trang dữ liệu theo thời gian. Khi một trang không có trong cache, thuật toán phải chọn trang nào để thay thế ngay lúc đó. Thuật toán ngoại tuyến tối ưu có thể biết toàn bộ chuỗi yêu cầu và chọn trang sẽ không cần dùng trong thời gian dài nhất.

Khác biệt cốt lõi là lượng thông tin có sẵn tại thời điểm quyết định. Một thuật toán trực tuyến có thể phải trả chi phí cao vì không biết tương lai, ngay cả khi quy tắc xử lý từng yêu cầu của nó là hợp lý.

## 2. Tỉ số cạnh tranh

Gọi `σ` là một chuỗi yêu cầu hợp lệ, `ALG(σ)` là chi phí thuật toán trực tuyến và `OPT(σ)` là chi phí của thuật toán ngoại tuyến tối ưu khi biết toàn bộ chuỗi đó.

Một thuật toán trực tuyến có tỉ số cạnh tranh `ρ` nếu tồn tại hằng số cộng `β` sao cho với mọi chuỗi yêu cầu:

`ALG(σ) ≤ ρ · OPT(σ) + β`.

Hằng số cộng `β` cho phép bỏ qua một khoản chi phí khởi tạo cố định. Nếu không cần khoản này, có thể dùng dạng đơn giản `ALG(σ) ≤ ρ · OPT(σ)`.

Với bài toán tối thiểu hóa chi phí, `ρ` càng gần 1 càng tốt. `ρ=1` tương ứng với thuật toán tối ưu trực tuyến theo tiêu chuẩn đã nêu. Một cận `ρ=2` bảo đảm thuật toán tốn không quá khoảng hai lần chi phí tối ưu ngoại tuyến, ngoài hằng số cộng.

Tỉ số cạnh tranh thường là cận xấu nhất trên mọi chuỗi yêu cầu hợp lệ. Nó không phải là thời gian trung bình hoặc chi phí trung bình trên một phân phối dữ liệu, trừ khi phát biểu được bổ sung rõ mô hình xác suất.

## 3. Tỉ số xấp xỉ cho thuật toán ngoại tuyến

Với một instance `I` đã biết đầy đủ, gọi `ALG(I)` là giá trị lời giải do thuật toán xấp xỉ tạo ra và `OPT(I)` là giá trị tối ưu.

Đối với bài toán tối thiểu hóa, thuật toán có bảo đảm xấp xỉ `α` nếu:

`ALG(I) ≤ α · OPT(I)` với mọi instance `I`.

Đối với bài toán tối đa hóa, một quy ước thường dùng là:

`ALG(I) ≥ OPT(I)/α` với mọi instance `I`.

Ở cả hai trường hợp, `α≥1` và càng gần 1 thì lời giải càng gần tối ưu. Thuật toán ngoại tuyến có thể dùng toàn bộ instance để xây dựng lời giải; sai số nằm ở khoảng cách giữa giá trị lời giải và optimum, không phải do phải quyết định trước khi biết dữ liệu tương lai.

## 4. So sánh trực tiếp hai loại bảo đảm

| Tiêu chí | Tỉ số cạnh tranh | Tỉ số xấp xỉ ngoại tuyến |
|---|---|---|
| Thông tin đầu vào | Yêu cầu đến dần | Biết toàn bộ instance |
| Đối tượng so sánh | Thuật toán online với OPT offline trên cùng chuỗi | Lời giải xấp xỉ với OPT trên cùng instance |
| Nguồn bất lợi | Thiếu thông tin tương lai và thứ tự yêu cầu | Không tìm được nghiệm tối ưu nhưng có lời giải gần tối ưu |
| Cách đánh giá | Thường lấy trường hợp xấu nhất trên chuỗi | Bảo đảm trên mọi instance thuộc lớp xét |
| Phát biểu thường gặp | `ALG(σ) ≤ ρ OPT(σ) + β` | `ALG(I) ≤ α OPT(I)` cho bài toán min |

Không nên gọi một thuật toán ngoại tuyến là `ρ`-competitive chỉ vì nó có tỉ số xấp xỉ `ρ`. Cũng không nên gọi một thuật toán trực tuyến là `α`-approximation nếu phát biểu không nói rõ nó được so sánh với OPT trên chuỗi yêu cầu và không nêu hạn chế thông tin.

## 5. Ví dụ trực tuyến: bài toán Ski Rental

Giả sử cần dùng ván trượt trong một mùa có độ dài chưa biết. Thuê ván tốn 1 đơn vị mỗi ngày; mua ván tốn `B` đơn vị và sau đó không mất tiền thuê. Thuật toán phải quyết định mỗi ngày nên thuê tiếp hay mua.

Thuật toán ngoại tuyến biết trước mùa kéo dài `D` ngày, nên chi phí tối ưu là:

`OPT(D) = min(D, B)`.

Chiến lược trực tuyến đơn giản là thuê trong `B` ngày đầu; nếu mùa vẫn tiếp tục, mua ván vào ngày tiếp theo.

- Nếu `D ≤ B`, thuật toán chỉ thuê và trả `D`, đúng bằng `OPT(D)`.
- Nếu `D > B`, thuật toán trả `B` tiền thuê rồi mua với giá `B`, tổng là `2B`; trong khi `OPT(D)=B`.

Vì vậy, với mọi `D`, chi phí của thuật toán không vượt `2·OPT(D)`. Đây là bảo đảm 2-competitive cho chiến lược xác định này.

Ví dụ cho thấy tỉ số cạnh tranh đo tác động của việc không biết mùa sẽ kéo dài bao lâu. Thuật toán ngoại tuyến chọn thuê hay mua ngay từ đầu dựa trên `D`; thuật toán trực tuyến phải chọn một ngưỡng mua để cân bằng các khả năng tương lai.

## 6. Ví dụ ngoại tuyến: Vertex Cover có bảo đảm 2-approx

Trong Vertex Cover, cần chọn tập đỉnh sao cho mỗi cạnh có ít nhất một đầu mút được chọn. Một thuật toán ngoại tuyến đơn giản:

1. Khởi tạo tập kết quả `C` rỗng.
2. Chọn một cạnh chưa được phủ `(u,v)`.
3. Thêm cả `u` và `v` vào `C`.
4. Xóa khỏi đồ thị mọi cạnh kề với `u` hoặc `v`, rồi lặp lại.

Các cạnh được chọn ở bước 2 tạo thành một matching: không có hai cạnh nào trong matching chung đầu mút, vì sau khi chọn một cạnh, mọi cạnh kề với hai đầu mút đã bị xóa.

Mọi vertex cover hợp lệ phải chọn ít nhất một đầu mút của mỗi cạnh trong matching. Nếu matching có `q` cạnh, nghiệm tối ưu có kích thước ít nhất `q`. Thuật toán chọn hai đầu mút cho mỗi cạnh matching, nên `|C|=2q`.

Do đó:

`|C| ≤ 2 · OPT`.


## 7. Đối thủ trong phân tích cạnh tranh

Để tìm tỉ số cạnh tranh, ta thường xây dựng một chuỗi yêu cầu bất lợi cho thuật toán trực tuyến. Đối thủ có thể chọn yêu cầu tiếp theo dựa trên trạng thái mà thuật toán đã tạo ra, tùy mô hình được xét.

Ví dụ trong cache, đối thủ có thể yêu cầu các trang khiến lựa chọn thay thế trước đó trở nên bất lợi. Một chứng minh cần so sánh tổng chi phí của thuật toán trực tuyến và OPT trên cùng chuỗi cuối cùng.

Với thuật toán xác định, đối thủ thích nghi có thể quan sát quyết định của thuật toán trước khi chọn yêu cầu tiếp theo. Với thuật toán ngẫu nhiên, cần nói rõ đối thủ có được quan sát kết quả ngẫu nhiên hay không:

- **Oblivious adversary:** chọn toàn bộ chuỗi trước khi thấy các lựa chọn ngẫu nhiên của thuật toán.
- **Adaptive adversary:** có thể chọn yêu cầu tiếp theo sau khi quan sát một phần hành vi hoặc kết quả ngẫu nhiên của thuật toán.

Bảo đảm trước đối thủ thích nghi thường mạnh hơn và khó đạt hơn. Không thể chuyển một kết quả từ mô hình đối thủ này sang mô hình khác mà không có chứng minh.

## 8. Tỉ số cạnh tranh kỳ vọng cho thuật toán ngẫu nhiên

Với thuật toán trực tuyến ngẫu nhiên, chi phí `ALG(σ)` là biến ngẫu nhiên theo các lựa chọn nội bộ. Một phát biểu phổ biến trước đối thủ cố định là:

`E[ALG(σ)] ≤ ρ · OPT(σ) + β`.

Kỳ vọng được lấy theo ngẫu nhiên của thuật toán, còn chuỗi `σ` được cố định trước. Nếu đối thủ có thể thích nghi với kết quả ngẫu nhiên, phát biểu và cách chứng minh phải thay đổi.

Với thuật toán ngẫu nhiên, cần phân biệt tỉ số cạnh tranh kỳ vọng với cận xác suất cao. Kỳ vọng giới hạn chi phí trung bình theo ngẫu nhiên; cận xác suất cao còn cho biết xác suất chi phí vượt một ngưỡng là nhỏ.

## 9. Vì sao không thể thay OPT bằng cùng một khái niệm mơ hồ?

Trong phân tích trực tuyến, `OPT(σ)` là thuật toán ngoại tuyến tối ưu biết toàn bộ chuỗi `σ`. Nó không phải thuật toán trực tuyến khác, cũng không phải trung bình trên các chuỗi.

Trong phân tích xấp xỉ ngoại tuyến, `OPT(I)` là nghiệm tối ưu cho instance `I`. Thuật toán được phép nhìn toàn bộ `I`; bảo đảm nói về chất lượng lời giải của nó.

Cùng một bài toán có thể có cả hai loại phân tích. Ví dụ, bài toán cache có thể nghiên cứu tỉ số cạnh tranh của chính sách thay trang trực tuyến, còn một thuật toán ngoại tuyến có thể được đánh giá theo tỉ số xấp xỉ nếu nó chỉ tìm được một lịch thay trang gần tối ưu.

## 10. Những lỗi thường gặp

**Nhầm tỉ số cạnh tranh với tỉ số xấp xỉ.** Một loại đo bất lợi do thiếu thông tin tương lai; loại kia đo chất lượng lời giải trên instance đã biết.

**Không nêu đối thủ.** Với thuật toán ngẫu nhiên, cần nói đối thủ cố định hay thích nghi.

**Quên hằng số cộng.** Một số định nghĩa cho phép `ALG(σ) ≤ ρ OPT(σ)+β`; phải nêu rõ có dùng `β` hay không.

**Không xác định bài toán min hay max.** Chiều của bất đẳng thức xấp xỉ khác nhau giữa tối thiểu hóa và tối đa hóa.

**So sánh trên các chuỗi khác nhau.** `ALG` và `OPT` phải được đánh giá trên cùng chuỗi yêu cầu.

**Gọi cận kỳ vọng là cận worst-case.** Kỳ vọng theo ngẫu nhiên không bảo đảm mọi lần chạy đều đạt cùng chi phí.

**Bỏ qua điều kiện OPT bằng 0.** Với bài toán có thể có `OPT=0`, tỉ số thuần có thể không xác định; cần dùng hằng số cộng hoặc phát biểu riêng cho trường hợp đó.

## 11. Quy trình công bố đúng loại bảo đảm

Khi phân tích một thuật toán, hãy thực hiện:

1. **Xác định mô hình đầu vào:** toàn bộ instance có sẵn hay yêu cầu đến theo thời gian.
2. **Xác định thông tin tương lai:** thuật toán có được biết các yêu cầu chưa đến không.
3. **Định nghĩa chi phí:** thời gian, số lần thay trang, tổng quãng đường, số tài nguyên hoặc một đại lượng cụ thể.
4. **Xác định chuẩn so sánh:** OPT ngoại tuyến trên cùng chuỗi hay nghiệm tối ưu trên cùng instance.
5. **Chọn loại tỉ số:** competitive ratio cho online; approximation ratio cho offline.
6. **Nêu mô hình đối thủ:** cố định hay thích nghi; nếu ngẫu nhiên, nêu kỳ vọng được lấy trên nguồn nào.
7. **Nêu hằng số cộng và trường hợp biên:** đặc biệt khi OPT có thể bằng 0.
8. **Chứng minh cận:** dùng chuỗi bất lợi cho online hoặc phân tích chất lượng nghiệm cho offline.
9. **Tách expected và high probability:** không thay thế hai loại bảo đảm cho nhau.

Tỉ số cạnh tranh đánh giá chi phí của quyết định trực tuyến so với lời giải ngoại tuyến tối ưu trên cùng chuỗi yêu cầu. Tỉ số xấp xỉ đánh giá chất lượng lời giải của thuật toán ngoại tuyến so với optimum của instance đã biết. Nêu rõ thông tin đầu vào, chuẩn so sánh, đối thủ và loại bảo đảm giúp tránh nhầm lẫn giữa hai khái niệm dù chúng cùng dùng nghiệm tối ưu làm mốc.
