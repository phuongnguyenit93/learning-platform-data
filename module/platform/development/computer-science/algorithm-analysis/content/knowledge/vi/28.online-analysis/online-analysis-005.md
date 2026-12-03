# Phương pháp đối thủ cho thuật toán trực tuyến xác định

Thuật toán trực tuyến (*online algorithm*) phải xử lý dữ liệu theo từng yêu cầu khi chúng xuất hiện. Tại thời điểm xử lý một yêu cầu, thuật toán chưa biết toàn bộ các yêu cầu trong tương lai và thường phải đưa ra quyết định không thể đảo ngược.

Để đánh giá thuật toán trực tuyến, ta so sánh chi phí của nó với một thuật toán ngoại tuyến (*offline algorithm*) được biết trước toàn bộ chuỗi yêu cầu. **Phương pháp đối thủ** (*adversary method*) xây dựng một chuỗi yêu cầu khiến thuật toán trực tuyến phải trả chi phí lớn, rồi so sánh với chi phí tối ưu ngoại tuyến trên chính chuỗi đó.

Với thuật toán xác định, đối thủ có thể chọn yêu cầu tiếp theo dựa trên trạng thái và quyết định mà thuật toán vừa đưa ra. Cách lập luận này giúp chứng minh cận dưới cho mọi thuật toán trực tuyến xác định, thay vì chỉ phân tích một cài đặt cụ thể.

## 1. Thuật toán trực tuyến và ngoại tuyến

Xét một chuỗi yêu cầu:

\[
\sigma=(r_1,r_2,\ldots,r_m).
\]

Thuật toán trực tuyến nhận \(r_i\) ở bước \(i\), quan sát trạng thái hiện tại rồi quyết định hành động. Nó không được xem trước \(r_{i+1},\ldots,r_m\).

Thuật toán ngoại tuyến được biết toàn bộ \(\sigma\) trước khi quyết định. Nó có thể chọn cách xử lý tối ưu cho cả chuỗi, nhưng vẫn phải tuân thủ các quy tắc và giới hạn tài nguyên của bài toán.

| Đặc điểm | Trực tuyến | Ngoại tuyến |
|---|---|---|
| Biết yêu cầu tương lai | Không | Có |
| Quyết định theo từng bước | Có | Có thể lập kế hoạch cho toàn chuỗi |
| Quyết định đã thực hiện | Thường không thể sửa lại | Có thể tối ưu trước khi thực hiện |
| Mục tiêu phân tích | Chi phí trên chuỗi chưa biết trước | Chi phí tối ưu khi biết toàn chuỗi |

Ví dụ, hệ thống quản lý bộ nhớ đệm phải quyết định trang nào cần thay thế khi có yêu cầu mới. Nó không biết trang nào sẽ được yêu cầu tiếp theo. Một thuật toán ngoại tuyến có thể nhìn toàn bộ chuỗi truy cập và chọn trang thay thế sao cho tổng số lỗi trang nhỏ nhất.

## 2. Tỷ lệ cạnh tranh

Với bài toán tối thiểu hóa, gọi:

- \(ALG(\sigma)\): chi phí của thuật toán trực tuyến trên chuỗi \(\sigma\).
- \(OPT(\sigma)\): chi phí nhỏ nhất của thuật toán ngoại tuyến trên cùng chuỗi.

Thuật toán \(ALG\) có tỷ lệ cạnh tranh (*competitive ratio*) không vượt quá \(c\) nếu tồn tại hằng số cộng \(\alpha\ge0\) sao cho với mọi chuỗi yêu cầu hợp lệ:

\[
\boxed{
ALG(\sigma)\le c\cdot OPT(\sigma)+\alpha.
}
\]

Hằng số cộng \(\alpha\) thường xử lý chi phí khởi tạo hoặc một số trường hợp nhỏ. Khi bỏ qua số hạng này trong phân tích tiệm cận, ta thường nói thuật toán là \(c\)-competitive.

Tỷ lệ cạnh tranh trường hợp xấu nhất có thể được mô tả:

\[
\boxed{
\sup_{\sigma:OPT(\sigma)>0}
\frac{ALG(\sigma)}{OPT(\sigma)}.
}
\]

Tỷ lệ càng gần 1 thì thuật toán trực tuyến càng gần tối ưu ngoại tuyến trên mọi chuỗi. Một tỷ lệ hữu hạn bảo đảm rằng chi phí trực tuyến không tăng không kiểm soát so với tối ưu, ngay cả khi chuỗi yêu cầu được chọn bất lợi.

Để chứng minh tỷ lệ \(c\), cần chỉ ra bất đẳng thức đúng với **mọi** chuỗi yêu cầu. Để chứng minh không thuật toán xác định nào có thể đạt tỷ lệ nhỏ hơn \(c\), cần xây dựng đối thủ sao cho với mọi thuật toán xác định, tồn tại một chuỗi làm tỷ lệ ít nhất \(c\).

## 3. Mô hình đối thủ

Đối thủ (*adversary*) là một cách mô hình hóa việc lựa chọn chuỗi đầu vào. Nó không nhất thiết là một người dùng độc hại; đây là công cụ toán học để kiểm tra thuật toán trước các chuỗi khó.

### Đối thủ thích nghi

Đối thủ thích nghi (*adaptive adversary*) quan sát trạng thái hoặc quyết định của thuật toán sau mỗi bước rồi chọn yêu cầu tiếp theo. Với thuật toán xác định, hành động kế tiếp được xác định bởi tiền tố yêu cầu đã xuất hiện, nên đối thủ có thể dự đoán chính xác phản ứng của thuật toán.

Quá trình có thể mô tả:

~~~mermaid
flowchart TD
    A["Đối thủ phát yêu cầu r_i"] --> B["Thuật toán quan sát trạng thái"]
    B --> C["Thuật toán xác định hành động"]
    C --> D["Trạng thái được cập nhật"]
    D --> E{"Đã kết thúc chuỗi?"}
    E -->|"Chưa"| A
    E -->|"Rồi"| F["So sánh ALG(σ) với OPT(σ)"]
~~~

Đối thủ dùng hành động vừa quan sát để chọn yêu cầu tiếp theo. Khi chuỗi hoàn tất, ta có một chuỗi hợp lệ \(\sigma\) và có thể so sánh chi phí trực tuyến với tối ưu ngoại tuyến trên chính chuỗi đó.

### Đối thủ không thích nghi

Đối thủ không thích nghi (*oblivious adversary*) phải chọn toàn bộ chuỗi yêu cầu trước khi thuật toán chạy. Nó không được thay đổi chuỗi dựa trên các quyết định xảy ra trong lúc chạy.

Với thuật toán xác định, đối thủ thích nghi có thể mô phỏng thuật toán và tạo ra một chuỗi cụ thể trước khi thực thi; do đó, các lập luận cận dưới cho thuật toán xác định thường dùng được cách diễn giải này. Với thuật toán ngẫu nhiên, hai mô hình đối thủ có thể tạo ra bảo đảm khác nhau vì đối thủ thích nghi có thể quan sát một phần lựa chọn ngẫu nhiên.

## 4. Quy trình chứng minh bằng đối thủ

Giả sử cần chứng minh mọi thuật toán trực tuyến xác định có tỷ lệ cạnh tranh ít nhất \(c\). Có thể làm theo các bước:

1. Xác định trạng thái mà thuật toán trực tuyến phải duy trì.
2. Mô tả đối thủ quan sát trạng thái hoặc quyết định nào.
3. Chọn yêu cầu tiếp theo để buộc thuật toán trả một chi phí hoặc mất một cơ hội.
4. Lặp lại cho đến khi tạo được chuỗi yêu cầu bất lợi.
5. Tính cận dưới cho chi phí \(ALG(\sigma)\).
6. Xây dựng hoặc mô tả một chiến lược ngoại tuyến để chặn trên \(OPT(\sigma)\).
7. Chia hai cận để suy ra tỷ lệ cạnh tranh.
8. Kiểm tra chuỗi đối thủ tạo ra là hợp lệ và mọi bước đều tuân theo quy tắc bài toán.

Điểm quan trọng là cận dưới phải đúng với **mọi thuật toán xác định**. Đối thủ có thể phụ thuộc vào thuật toán đang xét, nhưng không được dựa vào thông tin mà mô hình không cho phép quan sát.

## 5. Ví dụ: bài toán thuê hay mua (Ski Rental)

Một người cần dùng thiết bị trượt tuyết trong \(D\) ngày liên tiếp, nhưng không biết trước \(D\).

- Thuê thiết bị tốn 1 đơn vị mỗi ngày.
- Mua thiết bị tốn \(B\) đơn vị và có thể dùng cho mọi ngày còn lại.
- Giả sử \(B\) là số nguyên dương.

Thuật toán ngoại tuyến biết trước \(D\), nên chọn phương án rẻ hơn:

\[
\boxed{OPT(D)=\min(D,B).}
\]

Thuật toán trực tuyến không biết \(D\). Nếu mua quá sớm, có thể người dùng chỉ cần thiết bị trong vài ngày. Nếu thuê quá lâu, tổng tiền thuê có thể vượt giá mua.

### Chiến lược trực tuyến đạt tỷ lệ \(2-1/B\)

Một chiến lược xác định là:

1. Thuê trong \(B-1\) ngày đầu.
2. Nếu ngày \(B\) vẫn cần thiết bị, mua vào ngày đó.

Nếu \(D\le B-1\), thuật toán chỉ thuê:

\[
ALG(D)=D=OPT(D).
\]

Nếu \(D\ge B\), thuật toán thuê \(B-1\) ngày rồi mua:

\[
ALG(D)=(B-1)+B=2B-1.
\]

Trong trường hợp này \(OPT(D)=B\), nên:

\[
\frac{ALG(D)}{OPT(D)}
=\frac{2B-1}{B}
=\boxed{2-\frac1B}.
\]

Vì vậy chiến lược này có tỷ lệ cạnh tranh:

\[
\boxed{c=2-\frac1B.}
\]

### Đối thủ chứng minh cận dưới cho mọi chiến lược xác định

Xét một thuật toán trực tuyến xác định bất kỳ. Đối thủ phát yêu cầu từng ngày cho đến ngày thuật toán quyết định mua. Giả sử thuật toán mua vào ngày \(t\), sau khi đã thuê \(t-1\) ngày. Đối thủ kết thúc chuỗi ngay sau ngày mua đó.

Chi phí trực tuyến:

\[
ALG=B+t-1.
\]

Chi phí ngoại tuyến:

\[
OPT=\min(t,B).
\]

Có hai trường hợp.

**Trường hợp \(t\le B\):** ngoại tuyến chỉ thuê \(t\) ngày. Tỷ lệ là:

\[
\begin{aligned}
\frac{ALG}{OPT}
&=\frac{B+t-1}{t}\\
&=1+\frac{B-1}{t}\\
&\ge1+\frac{B-1}{B}\\
&=2-\frac1B.
\end{aligned}
\]

**Trường hợp \(t>B\):** ngoại tuyến mua ngay với chi phí \(B\). Khi đó:

\[
\frac{ALG}{OPT}
=\frac{B+t-1}{B}
>2-\frac1B.
\]

Nếu thuật toán không bao giờ mua, đối thủ tiếp tục yêu cầu trong \(D\) ngày với \(D\) lớn tùy ý. Khi đó:

\[
\frac{ALG}{OPT}=\frac{D}{B}
\]

có thể lớn tùy ý.

Vì vậy, với mọi thuật toán trực tuyến xác định, đối thủ có thể tạo một chuỗi sao cho:

\[
\boxed{
\frac{ALG}{OPT}\ge2-\frac1B.
}
\]

Kết hợp cận dưới này với chiến lược đạt được ở trên, tỷ lệ cạnh tranh tối ưu của bài toán thuê hay mua rời rạc là:

\[
\boxed{c^*=2-\frac1B.}
\]

Đây là một ví dụ hoàn chỉnh: ta vừa xây dựng thuật toán có bảo đảm, vừa chứng minh đối thủ không cho bất kỳ thuật toán xác định nào làm tốt hơn trong mô hình đã nêu.

## 6. Vì sao đối thủ cần biết quyết định của thuật toán?

Trong bài toán thuê hay mua, nếu đối thủ chọn sẵn một số ngày \(D\) trước khi thuật toán chạy, thuật toán có thể không mua đúng lúc mà đối thủ mong muốn. Đối thủ thích nghi chọn thời điểm dừng dựa trên ngày thuật toán mua:

- Nếu thuật toán mua sớm, đối thủ kết thúc sớm để phí mua trở nên lãng phí.
- Nếu thuật toán chờ lâu, đối thủ tiếp tục để chi phí thuê tích lũy.
- Nếu thuật toán không mua, đối thủ tiếp tục đủ lâu để tỷ lệ chi phí tăng.

Vì thuật toán xác định, đối thủ biết quyết định của nó trên mỗi tiền tố yêu cầu. Đây là cơ sở để tạo chuỗi bất lợi.

Tuy nhiên, khi phân tích thuật toán ngẫu nhiên, đối thủ không thể luôn biết trước kết quả tung đồng xu. Khi đó, cần nêu rõ đối thủ được phép quan sát gì và tỷ lệ cạnh tranh được lấy kỳ vọng theo biến ngẫu nhiên nào.

## 7. Phân biệt cận trên và cận dưới cạnh tranh

Hai nghĩa vụ chứng minh có hướng khác nhau:

| Mục tiêu | Cách chứng minh |
|---|---|
| Thuật toán có tỷ lệ không quá \(c\) | Với mọi chuỗi \(\sigma\), chứng minh \(ALG(\sigma)\le cOPT(\sigma)+\alpha\) |
| Không thuật toán xác định nào đạt tỷ lệ nhỏ hơn \(c\) | Với mọi thuật toán xác định, xây dựng một chuỗi \(\sigma\) khiến \(ALG(\sigma)\ge cOPT(\sigma)\) hoặc đạt cận tương đương |
| Thuật toán tối ưu theo tỷ lệ cạnh tranh | Chứng minh cận trên và cận dưới trùng nhau |

Một cận trên tốt cho một thuật toán cụ thể không tự chứng minh mọi thuật toán khác đều không thể tốt hơn. Muốn có cận dưới tổng quát, đối thủ phải áp dụng được cho mọi thuật toán thuộc mô hình.

## 8. Một số bài toán trực tuyến thường dùng phương pháp đối thủ

### Thay trang trong bộ nhớ đệm

Khi cache đầy và có yêu cầu trang mới, thuật toán phải chọn trang nào bị loại. Thuật toán ngoại tuyến biết các yêu cầu tương lai và có thể chọn trang ít cần dùng nhất trong tương lai. Đối thủ có thể chọn chuỗi yêu cầu làm cho quyết định thay trang của thuật toán trực tuyến gây ra nhiều lỗi trang.

### Lập lịch trực tuyến

Các công việc xuất hiện theo thời gian. Thuật toán phải quyết định xử lý, trì hoãn hoặc từ chối công việc khi chưa biết các công việc tương lai. Đối thủ có thể phát các công việc có thời hạn hoặc thời gian xử lý khiến lịch đã chọn trở nên bất lợi.

### Quản lý tài nguyên và thuê/mua

Thuật toán phải chọn giữa trả chi phí nhỏ lặp lại hoặc trả chi phí lớn một lần để sở hữu tài nguyên. Đối thủ điều chỉnh độ dài nhu cầu để làm lộ rủi ro của quyết định mua quá sớm hoặc quá muộn.

Trong mọi trường hợp, bước quan trọng là mô tả rõ trạng thái, hành động không thể đảo ngược và thông tin mà đối thủ được phép quan sát.

## 9. Giới hạn của phương pháp đối thủ

Phương pháp đối thủ phụ thuộc vào mô hình:

- Nếu đối thủ được phép chọn yêu cầu dựa trên mọi quyết định, ta đang xét đối thủ thích nghi.
- Nếu chuỗi phải cố định trước khi thuật toán chạy, ta đang xét đối thủ không thích nghi.
- Nếu thuật toán có ngẫu nhiên, phải nêu tỷ lệ cạnh tranh là theo từng lần chạy, theo kỳ vọng hay theo xác suất.
- Nếu chi phí có thể bằng 0, cần xử lý riêng các chuỗi có \(OPT(\sigma)=0\) hoặc dùng định nghĩa có hằng số cộng.
- Nếu bài toán có nhiều loại tài nguyên, phải định nghĩa chính xác hàm chi phí dùng để so sánh.

Một cận dưới trong mô hình đối thủ thích nghi không tự động áp dụng cho mô hình đối thủ yếu hơn hoặc cho thuật toán ngẫu nhiên. Ngược lại, một thuật toán có tỷ lệ cạnh tranh tốt trước đối thủ không thích nghi chưa chắc giữ nguyên bảo đảm trước đối thủ thích nghi.

## 10. Cách trình bày một chứng minh đối thủ

Một chứng minh nên có cấu trúc rõ ràng:

1. **Mô hình:** mô tả yêu cầu, trạng thái, hành động và chi phí.
2. **Định nghĩa đối thủ:** nêu thông tin đối thủ quan sát được và cách chọn yêu cầu tiếp theo.
3. **Cận chi phí trực tuyến:** chứng minh mỗi bước hoặc cả chuỗi khiến \(ALG\) phải trả ít nhất bao nhiêu.
4. **Cận chi phí ngoại tuyến:** xây dựng một chiến lược hợp lệ cho \(OPT\) và chặn trên chi phí của nó.
5. **Tỷ lệ:** chia hai cận và rút ra tỷ lệ cạnh tranh.
6. **Tính hợp lệ:** xác nhận chuỗi yêu cầu đối thủ tạo ra hợp lệ và không dùng thông tin vượt quá mô hình.

Với bài toán thuê hay mua, đối thủ dừng vào ngày thuật toán mua. Cận trên được chứng minh bằng chiến lược mua vào ngày \(B\), còn cận dưới áp dụng cho mọi thời điểm mua \(t\). Hai phía trùng nhau tại \(2-1/B\), nên kết quả là chặt.

## 11. Những lỗi thường gặp

- **So sánh với một thuật toán ngoại tuyến bất kỳ:** phải so với chi phí tối ưu \(OPT\), hoặc dùng một cận trên hợp lệ cho \(OPT\) trong chứng minh cận dưới.
- **Không định nghĩa tỷ lệ cạnh tranh:** cần nêu rõ hàm chi phí, chuỗi yêu cầu và hằng số cộng.
- **Đối thủ chọn yêu cầu không hợp lệ:** mọi yêu cầu phải thuộc miền bài toán và tuân thủ thứ tự thời gian.
- **Quên quyết định không thể đảo ngược:** đây thường là nguồn tạo chênh lệch giữa trực tuyến và ngoại tuyến.
- **Chỉ xây dựng một chuỗi xấu cho một thuật toán cụ thể:** cận dưới tổng quát cần áp dụng cho mọi thuật toán trong mô hình.
- **Nhầm đối thủ thích nghi với đối thủ không thích nghi:** phải nói rõ đối thủ có được quan sát quyết định hay không.
- **Áp dụng cận cho thuật toán xác định sang thuật toán ngẫu nhiên:** cần phân tích lại biến ngẫu nhiên và mô hình đối thủ.
- **Chỉ chứng minh cận trên:** điều đó cho biết một thuật toán đạt mức nào, chưa chứng minh mức đó là tối ưu.
- **Bỏ qua hằng số cộng:** khi chuỗi rất ngắn hoặc \(OPT=0\), cần dùng định nghĩa cạnh tranh đầy đủ.

Phương pháp đối thủ chứng minh giới hạn của thuật toán trực tuyến bằng cách tạo chuỗi yêu cầu làm lộ cái giá của việc không biết tương lai. Với thuật toán xác định, đối thủ thích nghi có thể dựa vào trạng thái và hành động hiện tại để chọn yêu cầu kế tiếp. Kết hợp cận dưới của chi phí trực tuyến với một chiến lược ngoại tuyến hợp lệ cho phép chứng minh tỷ lệ cạnh tranh tối thiểu; ví dụ thuê hay mua cho thấy cận \(2-1/B\) vừa đạt được vừa không thể cải thiện trong mô hình xác định rời rạc.
