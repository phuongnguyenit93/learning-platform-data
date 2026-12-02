# Tiêu chí chấp nhận và cách nhận biết một bài toán đã được giải

> **Chương:** Bài toán và đặc tả  
> **Phạm vi:** Từ một nhu cầu thực tế đến các điều kiện có thể kiểm chứng để kết luận lời giải, chương trình hoặc hệ thống đã đáp ứng yêu cầu trong phạm vi xác định.

Giả sử bạn được giao xây chức năng **mượn sách trực tuyến**. Chương trình đã có nút “Mượn”, nhấn nút thì hiện thông báo “Thành công”. Như vậy bài toán đã được giải chưa?

Chưa đủ thông tin để kết luận. Nếu thư viện đã hết sách, hệ thống có được ghi nhận thêm lượt mượn không? Nếu hai người bấm cùng lúc khi chỉ còn một cuốn, ai được mượn? Nếu mạng mất kết nối sau khi máy chủ đã ghi nhận lượt mượn, việc bấm lại có làm trừ số sách hai lần không? Khi dữ liệu chứa mã sách `000127`, chương trình có giữ nguyên các số không ở đầu mã không?

Những câu hỏi này cho thấy **“chương trình chạy được”**, **“thuật toán cho kết quả đúng”** và **“bài toán được giải theo yêu cầu”** là các nhận định khác nhau. Muốn biết khi nào có thể chấp nhận một lời giải, trước hết cần xác định **đúng theo tiêu chuẩn nào, trong điều kiện nào và dựa trên bằng chứng gì**.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt mô tả nhu cầu, phát biểu bài toán, đặc tả, tiêu chí chấp nhận và trường hợp kiểm thử.
2. Viết tiêu chí chấp nhận rõ nghĩa, quan sát được, có thể đo hoặc kiểm chứng.
3. Dùng tiền điều kiện, hậu điều kiện và bất biến để mô tả tính đúng đắn của thuật toán.
4. Phân loại bằng chứng: kiểm thử, lập luận, đo hiệu năng, kiểm tra tích hợp và xác nhận với người sử dụng.
5. Xử lý trường hợp biên, dữ liệu sai, lỗi hệ thống, đồng thời và những tình huống chưa được đặc tả.
6. Đưa ra quyết định chấp nhận hoặc chưa chấp nhận một lời giải kèm giới hạn của kết luận.

## 2. “Giải được bài toán” có nghĩa là gì?

Một bài toán kỹ thuật luôn xuất phát từ **mục tiêu** và các **ràng buộc**. Không thể đánh giá câu trả lời nếu chưa biết câu hỏi chính xác.

Ví dụ, “tìm sách nhanh” có thể mang nhiều nghĩa:

- Tìm **đúng một cuốn theo mã định danh** trong danh mục nội bộ.
- Tìm tất cả cuốn có từ khóa xuất hiện trong tên hoặc tên tác giả.
- Tìm sách có nội dung **tương tự** câu hỏi người đọc nhập.
- Trả kết quả trong giới hạn thời gian nhất định khi có nhiều người cùng dùng.

Các nhiệm vụ này cần kiểu dữ liệu, thuật toán và cách đánh giá khác nhau. Nếu người giao việc mong đợi tìm theo tên gần đúng mà chương trình chỉ tra mã tuyệt đối, chương trình vẫn có thể đúng về mặt thực thi nhưng không giải quyết đúng nhu cầu.

### 2.1. Năm tầng câu hỏi cần được trả lời

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Nhu cầu** | Người dùng muốn đạt điều gì? | Biết cuốn sách mình tìm còn có thể mượn không. |
| **Phát biểu bài toán** | Đầu vào, đầu ra và phạm vi là gì? | Nhập một mã sách; trả bản ghi khớp hoặc trạng thái không tìm thấy. |
| **Đặc tả** | Kết quả nào được xem là đúng? | So sánh mã chính xác; mã gồm sáu chữ số; không đổi dữ liệu nguồn. |
| **Tiêu chí chấp nhận** | Quan sát hoặc đo điều gì để quyết định đạt/chưa đạt? | Mã `000127` trả đúng sách; mã không tồn tại báo không tìm thấy; p95 đáp ứng trong ngưỡng đã thỏa thuận. |
| **Bằng chứng** | Kết quả kiểm chứng nào chứng minh đã đáp ứng tiêu chí? | Báo cáo kiểm thử, phép đo tải, phân tích tính đúng đắn và xác nhận nghiệm thu. |

Một câu “đã xong” có ý nghĩa khi chỉ rõ **phạm vi đã kiểm tra, tiêu chí áp dụng và bằng chứng**. Không có một tiêu chí chung duy nhất cho mọi bài toán khoa học máy tính.

### 2.2. Tính đúng, tính phù hợp và tính khả thi

Ba câu hỏi cần phân biệt:

1. **Tính đúng đắn (*correctness*):** Với những đầu vào thuộc phạm vi đặc tả, kết quả có thỏa các điều kiện yêu cầu không?
2. **Tính phù hợp (*fitness for purpose*):** Đặc tả và kết quả có thực sự giải quyết nhu cầu của người dùng trong bối cảnh sử dụng không?
3. **Tính khả thi (*feasibility*):** Lời giải có chạy với thời gian, bộ nhớ, chi phí, độ tin cậy và giới hạn công nghệ được chấp nhận không?

Thuật toán tìm tuyến tính có thể **đúng** cho một danh sách một triệu cuốn sách, nhưng nếu hệ thống phải xử lý hàng nghìn yêu cầu mỗi giây thì cách hiện thực chưa chắc **đủ nhanh**. Ngược lại, một hệ thống trả kết quả rất nhanh nhưng tìm sai mã sách vẫn chưa giải đúng bài toán.

## 3. Viết đặc tả trước khi viết giải pháp

Một cách diễn đạt có hệ thống là mô tả bài toán bằng:

\[
P=(I,O,A,C,Q,E)
\]

Trong đó:

- \(I\) — **Input:** dữ liệu và sự kiện đầu vào.
- \(O\) — **Output:** kết quả, mã lỗi, dữ liệu được tạo hoặc trạng thái sau xử lý.
- \(A\) — **Assumptions:** giả định mà lời giải được phép dựa vào.
- \(C\) — **Constraints:** quy tắc và ràng buộc bắt buộc.
- \(Q\) — **Quality:** tiêu chí chất lượng như tốc độ, độ tin cậy, tính bảo mật.
- \(E\) — **Environment:** môi trường thực thi, các hệ thống liên quan và điều kiện kiểm tra.

Đây là **khung tư duy** để không bỏ sót thông tin, không phải một ký pháp bắt buộc cho mọi dự án.

### 3.1. Ví dụ: tra cứu sách theo mã

Thay cho yêu cầu mơ hồ “viết chức năng tìm sách”, ta xây đặc tả:

| Thành phần | Nội dung được làm rõ |
| --- | --- |
| Đầu vào | Chuỗi `ma_sach`; ví dụ `"000127"`. |
| Miền hợp lệ | Đúng sáu chữ số ASCII từ `0` đến `9`; các số 0 ở đầu được giữ nguyên. |
| Dữ liệu nguồn | Danh sách bản ghi; mỗi mã sách là duy nhất trong phạm vi danh mục. |
| Kết quả thành công | Trả đúng bản ghi có mã bằng đầu vào. |
| Kết quả không tìm thấy | Trả một kết quả phân biệt được với lỗi nhập liệu và lỗi hệ thống. |
| Lỗi nhập liệu | Mã không đúng định dạng được báo lỗi; không tự ý đoán sang mã khác. |
| Tác dụng phụ | Thao tác tra cứu không thay đổi bản ghi hay số bản sách. |
| Giới hạn | Chức năng tìm **chính xác theo mã**; chưa hỗ trợ tìm gần đúng hay tìm theo tên. |

Theo đặc tả này, mã `"000127"` là một **chuỗi định danh**, không phải số nguyên 127. Nếu biến đầu vào thành số nguyên, phép chuyển đổi có thể làm mất các số 0 đầu và vi phạm yêu cầu.

### 3.2. Nêu rõ phạm vi và giả định

Một đặc tả đầy đủ không nhất thiết phải bao quát mọi tình huống trên đời. Nhưng những điều **ngoài phạm vi** cần được công bố rõ, chẳng hạn:

- Chức năng tìm sách có cần hỗ trợ tên có dấu và không dấu không?
- Danh mục có cho phép hai bản ghi có cùng mã không?
- Một mã hợp lệ nhưng chưa có trong danh mục phải trả `404`, danh sách rỗng hay một kết quả `None`?
- Nguồn dữ liệu có thể thay đổi trong lúc tìm không?
- Lỗi kết nối cơ sở dữ liệu có được xem như “không tìm thấy” không?

Không nên dùng giá trị “không tìm thấy” cho mọi trường hợp lỗi. **Không có bản ghi phù hợp** khác với **không thể kết luận vì truy vấn thất bại**.

## 4. Tiêu chí chấp nhận là gì?

**Tiêu chí chấp nhận** (*acceptance criteria*) là các điều kiện có thể kiểm tra để xác định một yêu cầu, chức năng hay sản phẩm có đáp ứng mong đợi đã thống nhất hay chưa.

Một tiêu chí hữu ích cần làm rõ:

- **Đối tượng:** đang kiểm tra chức năng hoặc chất lượng nào?
- **Điều kiện đầu:** dữ liệu, trạng thái và môi trường nào đang được giả định?
- **Tác động:** hành động, yêu cầu hoặc sự kiện nào được áp dụng?
- **Kết quả mong đợi:** điều gì phải quan sát được, và điều gì không được xảy ra?
- **Cách kiểm chứng:** thử nghiệm, phép đo, bằng chứng hoặc phương pháp đối chiếu nào cho phép ra quyết định?

Các tiêu chí nên **rõ nghĩa, có thể kiểm tra, đủ chi tiết và truy vết được** về yêu cầu gốc. Một câu có thể chứa nhiều quy tắc liên quan, nhưng nếu không thể biết tiêu chí đã đạt hay chưa, cần tách hoặc viết lại.

### 4.1. Từ câu mơ hồ đến tiêu chí kiểm tra được

| Yêu cầu mơ hồ | Vấn đề | Tiêu chí rõ hơn |
| --- | --- | --- |
| “Tìm sách chính xác.” | Không biết chính xác theo trường nào. | Khi tra mã `"000127"`, trả đúng bản ghi có `ma_sach == "000127"`, không trả bản ghi mang mã khác. |
| “Xử lý mã nhập sai.” | Không rõ sai là gì và phản hồi ra sao. | Chuỗi không gồm đúng sáu chữ số ASCII bị từ chối với mã lỗi `INVALID_BOOK_CODE`; không thực hiện truy vấn mượn. |
| “Chạy thật nhanh.” | Không có ngưỡng hoặc điều kiện đo. | Trong kịch bản tải và môi trường được thống nhất, p95 thời gian phản hồi nhỏ hơn hoặc bằng 300 ms. |
| “Không bị lỗi khi nhiều người dùng.” | Không định nghĩa tình huống tranh chấp. | Khi còn một bản và có hai yêu cầu mượn hợp lệ đồng thời cho cùng đầu sách, nhiều nhất một yêu cầu thành công; tồn kho không âm. |
| “Bảo mật dữ liệu.” | Không rõ quyền nào, dữ liệu nào. | Người dùng A không thể xem lịch sử mượn riêng của B qua giao diện hoặc API nếu không có quyền tương ứng. |

Ngưỡng 300 ms trong ví dụ chỉ là **một lựa chọn minh họa**. Trong dự án thật, ngưỡng phải được thống nhất theo nhu cầu, chi phí và môi trường sử dụng; không thể mặc nhiên áp dụng cho mọi hệ thống.

### 4.2. Định dạng Given–When–Then

Với quy tắc nghiệp vụ, có thể diễn đạt tiêu chí bằng cấu trúc:

> **Given** — trạng thái/điều kiện ban đầu; **When** — hành động xảy ra; **Then** — kết quả quan sát được.

Ví dụ:

```gherkin
Feature: Tra cứu sách theo mã

  Scenario: Tìm thấy đúng mã
    Given danh mục có sách mã "000127" với tiêu đề "Nhập môn thuật toán"
    When người dùng tra cứu mã "000127"
    Then hệ thống trả bản ghi có mã "000127"
    And không thay đổi thông tin tồn kho

  Scenario: Mã hợp lệ nhưng không tồn tại
    Given danh mục không có sách mã "999999"
    When người dùng tra cứu mã "999999"
    Then hệ thống trả kết quả "không tìm thấy"

  Scenario: Mã không hợp lệ
    When người dùng tra cứu mã "ABC127"
    Then hệ thống trả lỗi định dạng mã
    And không xem đây là trường hợp "không tìm thấy"
```

Given–When–Then thuận tiện khi giao tiếp với người sử dụng và chuyển thành kiểm thử. Nhưng **viết được kịch bản không đồng nghĩa kịch bản đã được chạy**, cũng không bảo đảm mọi trường hợp đã được liệt kê.

### 4.3. Tiêu chí chấp nhận khác kiểm thử và Definition of Done

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Đặc tả** | Mô tả hành vi/thuộc tính hệ thống cần thỏa. | Mã sách dài sáu chữ số, tra cứu không làm thay đổi dữ liệu. |
| **Tiêu chí chấp nhận** | Đặt điều kiện ra quyết định đạt/chưa đạt. | Mã không hợp lệ được báo lỗi; mã đúng trả bản ghi khớp. |
| **Ca kiểm thử** (*test case*) | Đưa dữ liệu, bước thực hiện và kết quả mong đợi cụ thể để kiểm tra một hoặc nhiều tiêu chí. | Nhập `"000127"`, đối chiếu mã và tiêu đề trong kết quả. |
| **Bằng chứng kiểm thử** | Cho biết quá trình kiểm tra thực sự đã cho kết quả gì. | Kết quả chạy, nhật ký, dữ liệu đối chiếu, bản ghi lỗi. |
| **Definition of Done** | Quy ước chung về mức hoàn thành công việc của nhóm, có thể bao gồm yêu cầu chất lượng và quy trình. | Đã kiểm thử, được xem xét mã, tài liệu phù hợp và đủ điều kiện bàn giao. |

Một tính năng có thể **đáp ứng vài tiêu chí chức năng** nhưng chưa đạt Definition of Done do thiếu kiểm thử bảo mật hoặc tài liệu vận hành. Ngược lại, đã viết mã, xem xét và chạy bộ kiểm thử chung cũng chưa đủ chứng minh tiêu chí nghiệp vụ đã đạt.

## 5. Dùng logic để mô tả “đúng”

Khoa học máy tính không chỉ mô tả kết quả bằng ví dụ. Ta có thể viết điều kiện chính xác cho cả lớp đầu vào.

### 5.1. Tiền điều kiện, hậu điều kiện và bất biến

Xét hàm tìm sách:

- **Tiền điều kiện (*precondition*):** đầu vào là mã sách hợp lệ; danh mục có mã duy nhất; cấu trúc bản ghi đúng định dạng.
- **Hậu điều kiện (*postcondition*):** nếu tìm thấy, kết quả có mã bằng mã cần tìm; nếu không tìm thấy, không tồn tại bản ghi nào có mã đó trong danh mục.
- **Bất biến (*invariant*):** danh mục không thay đổi vì phép tìm kiếm; trong vòng lặp tìm tuyến tính, những bản ghi đã kiểm tra trước đó đều không có mã khớp nếu thuật toán chưa trả kết quả.

Viết tổng quát, với một lời giải \(f\), đầu vào \(x\) và kết quả \(y=f(x)\):

\[
\operatorname{Pre}(x)\ \land\ \text{lời giải kết thúc}
\ \Longrightarrow\ \operatorname{Post}(x,y).
\]

**Tính đúng đắn bộ phận** (*partial correctness*) bảo đảm hậu điều kiện nếu chương trình kết thúc. **Tính đúng đắn toàn phần** (*total correctness*) cần thêm bằng chứng rằng chương trình kết thúc đối với mọi đầu vào thuộc phạm vi đã nêu. Hai mức này khác nhau: một vòng lặp có thể không bao giờ trả kết quả nên chưa hoàn thành bài toán, dù nó không bao giờ trả kết quả sai.

### 5.2. Ví dụ sắp xếp: chỉ “tăng dần” là chưa đủ

Đặc tả yếu: “Đưa ra một dãy đã sắp xếp tăng dần”.

Với đầu vào `[5, 2, 2]`, chương trình trả `[2, 5]`. Dãy kết quả tăng dần, nhưng **đánh mất một phần tử**. Đặc tả cần hai điều kiện:

1. **Có thứ tự:** với mọi chỉ số hợp lệ \(i\), \(b_i \le b_{i+1}\).
2. **Giữ nguyên đa tập phần tử:** với mọi giá trị \(v\), số lần xuất hiện của \(v\) trong \(a\) và \(b\) là như nhau.

Diễn đạt:

\[
\begin{aligned}
&\forall i\in\{0,\ldots,n-2\}: b_i\le b_{i+1},\\
&\forall v:\operatorname{count}(a,v)=\operatorname{count}(b,v).
\end{aligned}
\]

Điều kiện thứ hai kéo theo độ dài không đổi và không có phần tử nào bị thêm, mất hoặc thay sai. Khi dữ liệu là bản ghi có cùng khóa sắp xếp, nếu cần giữ thứ tự tương đối của các bản ghi cùng khóa thì còn phải thêm yêu cầu **sắp xếp ổn định** (*stable sorting*).

Trong phạm vi sắp xếp các số với quan hệ so sánh đã xác định, hai điều kiện trên mô tả kết quả mong muốn. Đặc tả có thể bổ sung **không sửa đầu vào**, giới hạn bộ nhớ hoặc yêu cầu về độ phức tạp nếu ứng dụng cần.

### 5.3. Phân biệt điều kiện cần và đủ

“Đầu ra tăng dần” là điều kiện **cần** nhưng **chưa đủ** để khẳng định thuật toán sắp xếp đúng. Tương tự:

- Chức năng mượn trả `201 Created` chưa đủ nếu tồn kho đã âm.
- Dịch vụ phản hồi trong 50 ms chưa đủ nếu dữ liệu trả về của người khác.
- Kiểm thử đã chạy qua mọi dòng lệnh chưa đủ chứng minh mọi đầu vào hợp lệ đều được xử lý đúng.

Khi xây tiêu chí, hãy thử hỏi: **Có kết quả sai nào vẫn thỏa câu mô tả hiện tại không?** Nếu có, đặc tả còn thiếu ràng buộc.

## 6. Từ tiêu chí đến “bộ phán định” kết quả

**Bộ phán định** (*test oracle*) là cơ chế xác định kết quả thực tế có đúng hay không theo yêu cầu đã định. Bộ phán định có thể là:

- Giá trị mong đợi được tính độc lập.
- Điều kiện logic hoặc bất biến được kiểm tra.
- Mô hình tham chiếu đơn giản, đáng tin cậy.
- So sánh với dữ liệu hoặc dịch vụ đã được xác nhận.
- Nhận xét của chuyên gia hay người sử dụng theo tiêu chuẩn đã thống nhất.

Không phải lúc nào cũng có một “đáp án mẫu” đơn giản. Ví dụ, bài toán đề xuất sách có thể có nhiều gợi ý hợp lý; khi ấy cần tiêu chí về tập dữ liệu đánh giá, chất lượng xếp hạng, mức hài lòng hoặc tác động nghiệp vụ, thay vì so khớp từng kết quả với một danh sách duy nhất.

### 6.1. Ví dụ bằng Python: thuật toán tra cứu và bộ kiểm tra

Trong mô hình dưới đây, mã sách có đúng sáu chữ số ASCII; mỗi mã xuất hiện tối đa một lần. Hàm xử lý dữ liệu **trong bộ nhớ**, chưa gồm API, cơ sở dữ liệu hay mạng.

```python
from dataclasses import dataclass


@dataclass(frozen=True)
class Sach:
    ma: str
    tieu_de: str
    so_ban_con: int


def ma_hop_le(ma: str) -> bool:
    return (
        isinstance(ma, str)
        and len(ma) == 6
        and ma.isascii()
        and ma.isdigit()
    )


def tim_theo_ma(danh_muc: list[Sach], ma: str) -> Sach | None:
    if not ma_hop_le(ma):
        raise ValueError("INVALID_BOOK_CODE")

    for sach in danh_muc:
        if sach.ma == ma:
            return sach
    return None


danh_muc = [
    Sach("000127", "Nhập môn thuật toán", 2),
    Sach("000128", "Cơ sở dữ liệu", 0),
]

# Tiêu chí: khớp chính xác, giữ số 0 đầu.
ket_qua = tim_theo_ma(danh_muc, "000127")
assert ket_qua is not None
assert ket_qua.ma == "000127"
assert ket_qua.tieu_de == "Nhập môn thuật toán"

# Tiêu chí: mã hợp lệ nhưng không tồn tại.
assert tim_theo_ma(danh_muc, "999999") is None

# Tiêu chí: không làm thay đổi dữ liệu nguồn.
assert danh_muc[0].so_ban_con == 2

# Tiêu chí: lỗi định dạng không bị đánh đồng với "không tìm thấy".
try:
    tim_theo_ma(danh_muc, "ABC127")
    raise AssertionError("Đã chấp nhận mã không hợp lệ")
except ValueError as exc:
    assert str(exc) == "INVALID_BOOK_CODE"
```

Đoạn mã là **minh họa cách viết tiêu chí thành phép kiểm tra**, không phải kết quả kiểm thử đã được xác nhận chạy trên môi trường triển khai. Nó cũng chưa bao phủ toàn bộ dữ liệu, trường hợp trùng mã hoặc yêu cầu về tốc độ.

Hàm tìm tuyến tính trên danh mục \(n\) cuốn có độ phức tạp thời gian trường hợp xấu nhất \(O(n)\), bộ nhớ phụ trợ \(O(1)\) nếu không tính danh mục đầu vào. Nhận định này dựa trên mô hình truy cập danh sách trong bộ nhớ. Khi chuyển sang cơ sở dữ liệu, chi phí phụ thuộc thêm vào chỉ mục, truy xuất lưu trữ, bộ nhớ đệm và các yếu tố hệ thống.

### 6.2. Kiểm thử đúng quy tắc, không chỉ đúng vài ví dụ

Một vài ca kiểm thử trên ví dụ đã biết có thể bỏ sót lỗi. Hãy phân chia đầu vào thành các **lớp tương đương**:

| Lớp | Ví dụ | Kết quả cần kiểm tra |
| --- | --- | --- |
| Mã hợp lệ, có trong danh mục | `"000127"` | Đúng bản ghi khớp, không đổi dữ liệu. |
| Mã hợp lệ, không có | `"999999"` | Trạng thái “không tìm thấy”. |
| Ngắn hơn sáu ký tự | `"00127"` | Từ chối định dạng. |
| Dài hơn sáu ký tự | `"0000127"` | Từ chối định dạng. |
| Có chữ cái | `"ABC127"` | Từ chối định dạng. |
| Có ký tự khoảng trắng | `"000127 "` | Từ chối hoặc xử lý theo quy tắc chuẩn hóa được đặc tả; ví dụ này chọn từ chối. |
| Dùng chữ số Unicode ngoài ASCII | `"０００１２７"` | Từ chối theo hợp đồng “sáu chữ số ASCII”. |
| Danh mục rỗng | `[]` | “Không tìm thấy” với mã hợp lệ. |

**Phân tích biên** (*boundary-value analysis*) kiểm tra điểm sát ranh giới, chẳng hạn độ dài 5–6–7 ký tự hoặc tồn kho 0–1. Những lỗi tại biên thường bị bỏ sót khi chỉ kiểm tra trường hợp thông thường.

### 6.3. Kiểm thử thuộc tính và kiểm thử biến hình

Với bài toán sắp xếp, có thể kiểm tra những thuộc tính áp dụng cho nhiều đầu vào:

```python
from collections import Counter


def dap_ung_dac_ta_sap_xep(a: list[int], b: list[int]) -> bool:
    co_thu_tu = all(
        b[i] <= b[i + 1] for i in range(len(b) - 1)
    )
    giu_nguyen_phan_tu = Counter(a) == Counter(b)
    return co_thu_tu and giu_nguyen_phan_tu


assert dap_ung_dac_ta_sap_xep(
    [5, 2, 2], [2, 2, 5]
)
assert not dap_ung_dac_ta_sap_xep(
    [5, 2, 2], [2, 5]
)
```

Trong **kiểm thử dựa trên thuộc tính** (*property-based testing*), công cụ có thể sinh nhiều danh sách đầu vào và kiểm tra các thuộc tính này. Trong **kiểm thử biến hình** (*metamorphic testing*), ta kiểm tra quan hệ giữa các lần thực thi, ví dụ: hoán vị đầu vào không được làm thay đổi đa tập phần tử của kết quả sắp xếp; sắp xếp lại một dãy đã sắp xếp phải cho cùng dãy nếu thứ tự so sánh xác định.

Những kỹ thuật này bổ sung kiểm thử ví dụ cụ thể. Chúng không thay thế đặc tả về trường hợp nào được phép đưa vào thuật toán, khả năng dừng hay yêu cầu phi chức năng.

## 7. Một bộ tiêu chí chấp nhận đầy đủ cho chức năng mượn sách

Ta mở rộng ví dụ tra cứu thành nghiệp vụ **đặt mượn một bản sách** để thấy vì sao chỉ kiểm tra giá trị trả về chưa đủ.

### 7.1. Phạm vi và giả định của tình huống

Giả sử trong một hệ thống minh họa:

- Sách được nhận diện bằng mã sáu chữ số ASCII; `"000127"` là một mã hợp lệ.
- Người dùng phải đăng nhập và đáp ứng chính sách mượn.
- Một đầu sách có biến `available_copies` biểu thị số bản còn có thể mượn, luôn không âm.
- Một yêu cầu mượn thành công giảm `available_copies` đi 1 và tạo một phiếu mượn.
- Mỗi yêu cầu gửi kèm một mã định danh thao tác, giúp nhận ra yêu cầu được gửi lại.
- API minh họa dùng `POST /loans`; mã phản hồi trong bảng bên dưới là **hợp đồng đề xuất cho bài toán này**, không phải quy chuẩn duy nhất cho mọi ứng dụng.

### 7.2. Ma trận tiêu chí

| ID | Tiêu chí chấp nhận | Cách chứng minh |
| --- | --- | --- |
| **AC-01** | Mã sách hợp lệ được tra cứu chính xác; không đổi mã `"000127"` thành `"127"`. | Kiểm thử mã có số 0 đầu và nhiều bản ghi gần giống. |
| **AC-02** | Mã sai định dạng trả lỗi yêu cầu không hợp lệ; mã hợp lệ không có trong danh mục trả kết quả không tìm thấy. | Kiểm thử hai nhóm đầu vào với phản hồi khác nhau. |
| **AC-03** | Khi người mượn hợp lệ và tồn kho còn ít nhất một bản, mượn thành công tạo **đúng một** phiếu, giảm tồn kho **đúng một** bản. | Kiểm tra phản hồi, phiếu được lưu và giá trị tồn kho trước/sau. |
| **AC-04** | Khi tồn kho bằng 0, yêu cầu mượn bị từ chối; không tạo phiếu thành công và không giảm tồn kho. | Kiểm thử ranh giới 0 và 1. |
| **AC-05** | Khi chỉ còn một bản và hai yêu cầu mượn hợp lệ đồng thời, **nhiều nhất một** yêu cầu được chấp nhận và tồn kho không âm. | Kiểm thử tích hợp đồng thời, đối chiếu trạng thái lưu trữ. |
| **AC-06** | Gửi lại cùng thao tác với cùng khóa yêu cầu không tạo thêm phiếu và không trừ tồn kho thêm lần nữa. | Thử lại sau khi phản hồi bị mất; kiểm tra giao dịch và kết quả lưu. |
| **AC-07** | Người dùng chưa xác thực hoặc thiếu quyền không thể tạo phiếu mượn hay đọc dữ liệu cá nhân ngoài quyền của mình. | Kiểm thử quyền qua API và kiểm tra dữ liệu không bị thay đổi khi từ chối. |
| **AC-08** | Nếu cập nhật tồn kho thành công nhưng ghi phiếu lỗi, hệ thống không để lại trạng thái nghiệp vụ nửa chừng. | Mô phỏng lỗi trong giao dịch, đối chiếu dữ liệu sau phục hồi. |
| **AC-09** | Với tải, môi trường và dữ liệu chuẩn đã thống nhất, thời gian phản hồi và tỷ lệ lỗi nằm trong ngưỡng. | Báo cáo đo tải có phương pháp, số mẫu và điều kiện rõ ràng. |
| **AC-10** | Mọi thao tác thành công có lịch sử tối thiểu phục vụ đối soát mà không lộ dữ liệu nhạy cảm cho người không có quyền. | Kiểm tra bản ghi sự kiện và chính sách truy cập lịch sử. |

Tập này là **ví dụ có giới hạn**, chưa phải đặc tả hoàn chỉnh cho một thư viện thật: còn có thời hạn mượn, số sách tối đa mỗi người, sách đặt trước, hủy/gia hạn/trả, luật phí, quyền của thủ thư, khả năng truy cập giao diện và quy định về dữ liệu cá nhân. Trong dự án, người phụ trách nghiệp vụ phải xác nhận những yêu cầu nào thuộc phạm vi phiên bản được nghiệm thu.

### 7.3. Định nghĩa rõ giao thức quan sát

Giả sử hệ thống thỏa thuận trả:

| Tình huống | Phản hồi API minh họa |
| --- | --- |
| Mượn thành công | `201 Created` cùng `loan_id` và trạng thái phiếu. |
| Mã sách sai định dạng | `400 Bad Request` cùng mã lỗi `INVALID_BOOK_CODE`. |
| Người dùng chưa đăng nhập | `401 Unauthorized` theo chính sách xác thực của API. |
| Mã sách hợp lệ nhưng không tồn tại | `404 Not Found`. |
| Đã hết sách hoặc xung đột trạng thái | `409 Conflict` và lý do đã xác định. |
| Hệ thống tạm thời lỗi | Thông báo lỗi hệ thống riêng, có thể thử lại an toàn theo hợp đồng. |

**Chấp nhận phải dựa trên hợp đồng thực sự đã thống nhất.** Không nên gán cứng `404` hay `409` là đáp án đúng cho mọi API; điều quan trọng là phân biệt trường hợp và đảm bảo kết quả nhất quán từ đầu đến cuối.

### 7.4. Cần nêu cả trạng thái trước và sau

Tiêu chí AC-03 có thể diễn đạt dưới dạng hợp đồng:

```text
PRE:
    user.authorized = true
    books["000127"].available_copies = 2
    không có phiếu nào cho operation_id = "op-42"

WHEN:
    nhận yêu cầu mượn ("000127", operation_id="op-42")

POST (thành công):
    có đúng 1 phiếu ứng với operation_id = "op-42"
    phiếu thuộc người yêu cầu và sách "000127"
    books["000127"].available_copies = 1
    các sách khác không bị thay đổi
```

Nếu chỉ kiểm tra máy chủ trả `201` mà không kiểm tra phiếu và tồn kho, tiêu chí vẫn có thể bị vi phạm. Đối với thao tác **thay đổi trạng thái**, phải quan sát tác động lên dữ liệu có thẩm quyền.

## 8. Khi tính đúng đắn gặp hệ điều hành, mạng và cơ sở dữ liệu

Một lời giải có thể đáp ứng bộ kiểm thử của hàm thuần nhưng thất bại khi chạy trong hệ thống. Đây là lý do yêu cầu chấp nhận phải xem xét **đường đi thực tế**.

```mermaid
flowchart TD
    A["Người dùng gửi yêu cầu"] --> B["API xác thực và kiểm tra dữ liệu"]
    B --> C["Kiểm tra quyền và trạng thái"]
    C --> D["Giao dịch cập nhật tồn kho và phiếu"]
    D --> E{"Giao dịch thành công?"}
    E -->|Có| F["Lưu kết quả thao tác"]
    F --> G["Trả phản hồi thành công"]
    E -->|Không| H["Trả lỗi rõ nghĩa hoặc cho phép thử lại an toàn"]
```

Sơ đồ trên mô tả **luồng logic**. Nếu lưu kết quả thao tác để chống lặp, việc ghi mã thao tác, phiếu và tồn kho phải được phối hợp để không có khoảng trống khiến cùng thao tác được xử lý hai lần.

### 8.1. Giao dịch và tính nguyên tử

Giả sử tồn kho còn một bản. Hai yêu cầu đồng thời đều đọc giá trị 1, sau đó mỗi yêu cầu tạo một phiếu. Nếu hệ thống không phối hợp việc đọc và cập nhật, có thể có **hai phiếu thành công cho một bản sách**.

Một thao tác cập nhật có điều kiện trong hệ quản trị cơ sở dữ liệu quan hệ:

```sql
UPDATE books
SET available_copies = available_copies - 1
WHERE book_id = '000127'
  AND available_copies > 0;
```

Ứng dụng phải kiểm tra **số hàng được cập nhật**, đồng thời đặt thao tác giảm tồn kho và tạo phiếu vào **một giao dịch phù hợp** nếu chúng ở cùng cơ sở dữ liệu. Nếu tạo phiếu thất bại, cần hoàn tác các thay đổi chưa được xác nhận theo quy tắc giao dịch. Với nhiều dịch vụ hoặc nhiều cơ sở dữ liệu, bảo đảm nhất quán cần thiết kế riêng; không thể giả định một câu SQL đơn lẻ bảo vệ toàn bộ quy trình phân tán.

Tiêu chí chấp nhận cần bao gồm **trạng thái cuối cùng của toàn bộ nghiệp vụ**, chứ không chỉ một thao tác cơ sở dữ liệu chạy thành công.

### 8.2. Sự kiện trùng và mất phản hồi trên mạng

Khi máy chủ đã tạo phiếu nhưng phản hồi bị mất trên mạng, người dùng có thể tưởng thao tác thất bại và gửi lại. Không thể suy ra “gửi một lần” đồng nghĩa “máy chủ xử lý một lần”.

Một chính sách chấp nhận minh họa:

- Cùng `operation_id`, cùng người dùng và cùng nội dung yêu cầu phải đưa về **cùng một kết quả nghiệp vụ**; không tạo thêm phiếu.
- Cùng `operation_id` nhưng nội dung khác phải bị từ chối theo hợp đồng để tránh dùng lại mã sai.
- Trả về kết quả đã lưu khi yêu cầu gốc được xử lý thành công nhưng phản hồi bị thất lạc.
- Việc lưu mã thao tác phải nhất quán với giao dịch tạo phiếu; chỉ kiểm tra mã ở bộ nhớ của từng máy chủ là chưa đủ khi có nhiều máy chủ.

Đây là một cách thiết kế **tính lũy đẳng** (*idempotency*). Khả năng thử lại mà không tạo tác dụng phụ ngoài ý muốn là tiêu chí thiết yếu với nhiều API ghi dữ liệu.

### 8.3. Hệ điều hành và tài nguyên thực thi

Một chương trình có thể đúng về logic nhưng hết RAM, bị thiếu quyền đọc tệp, chờ khóa tài nguyên quá lâu hoặc bị hệ điều hành kết thúc khi vượt giới hạn. Do đó có thể cần tiêu chí chấp nhận về:

- Dung lượng bộ nhớ lớn nhất trong kịch bản dữ liệu đã nêu.
- Cách xử lý lỗi cấp phát, truy cập tệp, mất nguồn hoặc khởi động lại.
- Khả năng khôi phục trạng thái sau khi tiến trình bị dừng.
- Độ ổn định khi nhiều luồng/tiến trình cùng xử lý.

Một phép kiểm thử chạy trên một máy phát triển không thể tự động xác nhận tính ổn định trên hạ tầng triển khai khác.

### 8.4. Bảo mật và quyền riêng tư là phần của tính đúng

Nếu tra cứu trả đúng lịch sử mượn của **người khác**, chương trình có thể cho đáp án khớp trong cơ sở dữ liệu nhưng vẫn vi phạm đặc tả quyền truy cập. Vì vậy tiêu chí cần gắn với **ai đang yêu cầu, có quyền gì và dữ liệu được phép xem là gì**.

Ví dụ: với người dùng A không có quyền xem lịch sử B, yêu cầu truy xuất lịch sử B phải bị từ chối và không được tiết lộ thông tin qua nội dung phản hồi, nhật ký thông thường hoặc lỗi chi tiết. Để kiểm chứng cần thử nhiều mức quyền, bao gồm đường truy cập trực tiếp qua API.

## 9. Tiêu chí phi chức năng phải có phương pháp đo

Câu “hệ thống phải nhanh, ổn định, an toàn” không đủ để nghiệm thu. Các thuộc tính này cần cách đo, phạm vi và người xác nhận.

### 9.1. Thời gian phản hồi và khả năng xử lý tải

Một tiêu chí đo tải **minh họa** có thể viết:

> Trong môi trường nghiệm thu đã định cấu hình, với danh mục 100.000 đầu sách, dữ liệu được chuẩn bị thống nhất, tải 100 yêu cầu/giây trong 30 phút sau giai đoạn khởi động, p95 thời gian phản hồi của yêu cầu tra cứu thành công không vượt 300 ms và tỷ lệ lỗi phía máy chủ không vượt 0,5%.

Các con số là **giả định để học cách viết tiêu chí**, không phải mức chuẩn bắt buộc.

Cần làm rõ thêm:

1. Bắt đầu và dừng đo lúc nào, có tính giai đoạn khởi động (*warm-up*) không?
2. Dữ liệu và tập yêu cầu có đại diện cho cách dùng thực tế không?
3. Thời gian đo từ phía máy khách hay từ bên trong máy chủ? Có gồm độ trễ mạng không?
4. Có tính thời gian của các yêu cầu thất bại và quá hạn không?
5. Hệ thống có giới hạn tổng số yêu cầu đồng thời và tần suất tạo kết nối không?
6. Kết quả được so sánh với ngưỡng nào, ở môi trường nào và do ai chấp nhận?

**p95** nghĩa là ít nhất khoảng 95% số phép đo có giá trị **không vượt ngưỡng phân vị thứ 95**, tùy phương pháp tính phân vị. Không nên báo duy nhất thời gian trung bình rồi kết luận đạt tiêu chí p95. Một vài yêu cầu rất chậm có thể bị che khuất bởi giá trị trung bình.

**Thông lượng** (ví dụ yêu cầu/giây) và **độ trễ** (ví dụ mili giây/yêu cầu) là hai đại lượng khác nhau. Hệ thống xử lý được nhiều yêu cầu mỗi giây vẫn có thể khiến một số người dùng chờ lâu; cần xem cả phân bố độ trễ và tỷ lệ lỗi.

### 9.2. Độ phức tạp thuật toán không thay thế phép đo thực tế

Big O mô tả tốc độ tăng chi phí theo kích thước đầu vào trong một mô hình tính toán:

| Phương pháp | Giả định | Chi phí tìm kiếm |
| --- | --- | --- |
| Quét danh sách | Danh sách thông thường chưa được tổ chức để tra cứu theo khóa. | \(O(n)\) trường hợp xấu nhất. |
| Tìm nhị phân | Mảng đã sắp theo khóa và truy cập phần tử giữa hiệu quả. | \(O(\log n)\) trường hợp xấu nhất. |
| Bảng băm | Phân phối băm và triển khai phù hợp. | \(O(1)\) trung bình; trường hợp xấu nhất có thể \(O(n)\). |

Nếu chương trình tìm tuyến tính chỉ làm việc với vài chục phần tử, thời gian thực tế có thể hoàn toàn đạt. Nếu cơ sở dữ liệu dùng chỉ mục nhưng truy vấn phải qua mạng chậm, tổng thời gian đáp ứng vẫn có thể vượt ngưỡng. Tiêu chí chấp nhận nên chỉ định **hiệu năng quan sát được**; phân tích độ phức tạp giúp giải thích và dự đoán hiệu năng khi quy mô thay đổi.

### 9.3. Độ tin cậy và tính sẵn sàng

Ví dụ, một thỏa thuận vận hành có thể nêu **tính sẵn sàng đạt ít nhất 99,9% trong một tháng lịch**, với cách xác định thời gian ngừng dịch vụ, bảo trì, phạm vi và nguồn số liệu rõ ràng.

Không thể kiểm chứng một mục tiêu dài hạn chỉ bằng bài kiểm thử kéo dài vài phút. Cần phân biệt:

- **Tiêu chí chấp nhận trước phát hành:** thử khôi phục, mô phỏng mất kết nối, kiểm tra giám sát và cảnh báo.
- **Chỉ tiêu vận hành sau phát hành:** theo dõi tính sẵn sàng, tỷ lệ lỗi, thời gian phục hồi trong giai đoạn đủ dài.

Cả hai đều có vai trò riêng trong việc đánh giá một giải pháp, nhưng cần báo đúng **đã kiểm tra được gì** và **điều gì còn chờ số liệu vận hành**.

## 10. Chọn cách kiểm chứng cho từng loại tiêu chí

Không có một loại kiểm thử nào đủ cho tất cả yêu cầu.

| Loại bằng chứng | Phù hợp để kiểm tra | Giới hạn cần hiểu |
| --- | --- | --- |
| **Kiểm thử đơn vị** | Logic của hàm, guard, điều kiện biên, xử lý lỗi. | Không xác nhận được toàn bộ mạng, cơ sở dữ liệu hoặc nhiều máy chủ. |
| **Kiểm thử tích hợp** | Sự phối hợp giữa các thành phần, giao dịch, API và lưu trữ. | Cần môi trường và dữ liệu gần điều kiện sử dụng để suy luận rộng hơn. |
| **Kiểm thử đầu cuối** | Quy trình từ thao tác người dùng đến kết quả cuối cùng. | Thường chậm, phụ thuộc môi trường và không bao phủ mọi hoán vị dữ liệu. |
| **Kiểm thử tải** | Độ trễ, thông lượng, lỗi và tài nguyên dưới tải được định nghĩa. | Chỉ nói về điều kiện đo; không tự bảo đảm hành vi ở mọi quy mô. |
| **Kiểm thử bảo mật** | Quyền truy cập, ranh giới tin cậy, khả năng lạm dụng đã nhận diện. | Không chứng minh hoàn toàn không tồn tại lỗ hổng. |
| **Lập luận/kiểm chứng hình thức** | Chứng minh một tính chất logic từ các giả định và mô hình. | Giá trị phụ thuộc tính đúng của mô hình và sự tương ứng với triển khai. |
| **Nghiệm thu người dùng** | Sự phù hợp với công việc, cách hiểu, luồng thao tác thực tế. | Nhận xét cần được gắn với mục tiêu và tiêu chí cụ thể. |
| **Giám sát vận hành** | Hành vi và độ ổn định sau phát hành. | Cần đủ thời gian, dữ liệu và cơ chế cảnh báo tin cậy. |

### 10.1. Verification và validation

Hai thuật ngữ thường gặp:

- **Verification — xác minh:** giải pháp có đáp ứng **đặc tả đã nêu** không? Ví dụ: hàm luôn giữ tồn kho không âm khi xử lý tuần tự.
- **Validation — xác nhận phù hợp:** đặc tả và giải pháp có đáp ứng **nhu cầu thực của người dùng** không? Ví dụ: người đọc có cần giữ chỗ khi hết sách, thay vì chỉ nhận lỗi “Hết sách”?

Có thể xác minh thành công một đặc tả sai mục tiêu. Vì vậy tiêu chí chấp nhận cần được đối chiếu với cả **mục tiêu nghiệp vụ** lẫn **tính đúng của cách thực hiện**.

### 10.2. Kiểm thử không chứng minh hết mọi khả năng

Một bộ kiểm thử dù lớn đến đâu chỉ quan sát hữu hạn tình huống. Với không gian đầu vào rất lớn, vẫn có thể tồn tại trường hợp chưa được thử.

Để tăng độ tin cậy, có thể kết hợp:

1. Chọn lớp đầu vào có ý nghĩa, trường hợp biên và đầu vào bất thường.
2. Bao phủ các nhánh quyết định, phép chuyển trạng thái và lỗi.
3. Kiểm tra thuộc tính và bất biến trên nhiều dữ liệu được sinh ra.
4. Lập luận về thuật toán và xác định giả định dùng trong chứng minh.
5. Kiểm tra đồng thời, lỗi một phần và khả năng phục hồi của hệ thống.
6. Thử nghiệm với người dùng trong đúng bối cảnh sử dụng.

“Đạt 100% bao phủ dòng mã” là một chỉ số về phạm vi mã đã được chạy, **không phải bằng chứng mọi hành vi đều đúng**. Đặc biệt, kiểm thử có thể thiếu câu lệnh xác nhận kết quả, hoặc kiểm thử chỉ quan sát đường đi thuận lợi.

## 11. Xây ma trận truy vết từ yêu cầu đến bằng chứng

Một tiêu chí được coi là có thể nghiệm thu khi người kiểm tra biết **cần chạy thử gì, nhìn kết quả ở đâu và đánh giá bằng quy tắc nào**.

Ví dụ ma trận cho hệ thống mượn sách:

| Yêu cầu | Tiêu chí | Phương pháp | Bằng chứng kỳ vọng |
| --- | --- | --- | --- |
| Tìm đúng sách | AC-01, AC-02 | Kiểm thử đơn vị và tích hợp API. | Kết quả cho mã có số 0 đầu, không tồn tại và sai định dạng. |
| Mượn không vượt kho | AC-03, AC-04, AC-05 | Kiểm thử giao dịch và đồng thời. | Trạng thái trước/sau, số phiếu, số bản còn; không âm. |
| Thử lại an toàn | AC-06 | Gửi lại cùng thao tác, gây lỗi mất phản hồi. | Không tăng số phiếu hoặc giảm thêm tồn kho. |
| Đúng quyền người dùng | AC-07 | Kiểm thử xác thực và phân quyền. | Yêu cầu thiếu quyền bị từ chối; không lộ dữ liệu. |
| Không ghi trạng thái nửa chừng | AC-08 | Chèn lỗi tại các bước giao dịch. | Trạng thái nghiệp vụ được hoàn tác hoặc phục hồi đúng. |
| Đáp ứng tải | AC-09 | Đo tải với tập dữ liệu và môi trường cố định. | Báo cáo p95, thông lượng, tỷ lệ lỗi, điều kiện đo. |
| Có thể đối soát | AC-10 | Kiểm tra lịch sử và phân quyền đọc lịch sử. | Sự kiện đủ thông tin truy vết, không truy cập trái phép. |

Lợi ích của ma trận:

- Không bỏ sót tiêu chí khi có nhiều người tham gia.
- Phát hiện tiêu chí chưa có cách kiểm chứng.
- Khi yêu cầu thay đổi, biết phép kiểm thử nào phải cập nhật.
- Truy nguyên nguyên nhân khi một tiêu chí bị đánh giá không đạt.

Trong dự án thực, bằng chứng có thể liên kết tới mã phiên bản, cấu hình môi trường, dữ liệu đầu vào, kết quả kiểm thử và thời điểm thực hiện. Điều này giúp kết luận **có thể lặp lại và kiểm tra độc lập**.

## 12. Quy trình ra quyết định chấp nhận một lời giải

Một quy trình thực dụng gồm sáu bước:

### Bước 1 — Chốt bài toán và phạm vi

Xác nhận người sử dụng, đầu vào, đầu ra, điều kiện hợp lệ, trường hợp ngoài phạm vi và môi trường dự kiến. Nếu các bên hiểu khác nhau về mục tiêu, hãy giải quyết trước khi thiết kế bộ kiểm thử.

### Bước 2 — Chuyển yêu cầu thành tiêu chí

Mỗi tiêu chí cần chỉ rõ hành vi hoặc thuộc tính quan sát được. Kiểm tra các tình huống thất bại, ranh giới, quyền truy cập và tác dụng phụ. Viết mức chất lượng bằng **ngưỡng và cách đo**, không dùng tính từ mơ hồ.

### Bước 3 — Tổ chức phương pháp chứng minh

Gán một hoặc nhiều loại bằng chứng phù hợp cho từng tiêu chí. Ví dụ, tính đúng của phép sắp xếp có thể dùng bất biến và kiểm thử thuộc tính; độ trễ API cần phép đo; tính nhất quán khi đồng thời cần kiểm thử tích hợp với giao dịch thích hợp.

### Bước 4 — Chuẩn bị dữ liệu và môi trường

Ghi lại phiên bản chương trình, cấu hình, dữ liệu kiểm thử, trạng thái ban đầu, phụ thuộc mạng/cơ sở dữ liệu, quyền truy cập và ngưỡng đánh giá. Điều kiện đo thay đổi có thể khiến kết quả không so sánh được.

### Bước 5 — Thu thập kết quả, điều tra sai lệch

Không nên sửa kỳ vọng sau khi thấy kết quả kém chỉ để biến kiểm thử thành “đạt”. Nếu phát hiện yêu cầu gốc chưa phù hợp, hãy trao đổi với bên có thẩm quyền và **cập nhật đặc tả/tiêu chí có lịch sử thay đổi**, sau đó chạy lại các phép kiểm tra liên quan.

### Bước 6 — Ghi quyết định và giới hạn

Quyết định cần trả lời:

- Tiêu chí nào đạt và bằng chứng nào hỗ trợ?
- Tiêu chí nào chưa đạt, chưa kiểm tra hoặc đang thiếu dữ liệu?
- Có rủi ro còn tồn tại và điều kiện nào phải đáp ứng trước khi đưa vào sử dụng?
- Ai xác nhận bộ tiêu chí giải đúng nhu cầu?

Một bài toán được **chấp nhận theo phạm vi đã thống nhất** khi các tiêu chí bắt buộc được đáp ứng bằng bằng chứng phù hợp và những ngoại lệ, nếu có, đã được quyết định bởi người có thẩm quyền. Không nên biến kết luận ấy thành lời hứa rằng hệ thống sẽ không bao giờ có lỗi trong bất kỳ hoàn cảnh nào.

### Ví dụ báo cáo nghiệm thu có thể kiểm tra

```text
Chức năng: Mượn sách theo mã
Phạm vi: Đặt mượn một bản sách qua API đã xác thực
Phiên bản kiểm tra: <mã phiên bản>
Môi trường: <cấu hình kiểm thử>
Ngày kiểm tra: <ngày thực hiện>

AC-01: PASS — kết quả kiểm thử tra cứu chính xác theo mã
AC-02: PASS — phân biệt lỗi định dạng và không tìm thấy
AC-03: PASS — tạo một phiếu, giảm một bản
AC-04: PASS — từ chối khi hết sách
AC-05: PENDING — chưa có bằng chứng kiểm thử đồng thời
AC-06: PENDING — chưa thử mất phản hồi và gửi lặp
AC-07: PASS — kiểm thử quyền theo phạm vi đã xác định
AC-08: PENDING — chưa kiểm tra lỗi giữa giao dịch
AC-09: PENDING — chưa đo tải theo môi trường chuẩn
AC-10: PASS — kiểm tra lịch sử và quyền đọc

Kết luận: CHƯA ĐỦ ĐIỀU KIỆN NGHIỆM THU
Lý do: AC-05, AC-06, AC-08, AC-09 chưa có bằng chứng.
```

Đây là **mẫu minh họa cách báo cáo**, không phải báo cáo về một hệ thống đã được chạy kiểm thử. Việc dùng trạng thái `PENDING` quan trọng: “chưa kiểm tra” không được đánh đồng với “đạt”, nhưng cũng không phải bằng chứng chức năng đã sai.

## 13. Những trường hợp khó khi xác định đã giải xong

### 13.1. Có nhiều đáp án đúng

Một bài toán tìm đường đi có thể có nhiều tuyến cùng độ dài ngắn nhất. Nếu đặc tả chỉ cần *một đường ngắn nhất hợp lệ*, kiểm thử không nên mặc định phải trả đúng từng đỉnh của một tuyến đã chọn trước. Có thể dùng bộ phán định kiểm tra:

- Tuyến nối đúng điểm đầu và cuối.
- Mỗi cặp điểm liên tiếp có cạnh hợp lệ.
- Tổng trọng số đúng theo dữ liệu đồ thị.
- Độ dài bằng độ dài tối ưu được xác định bằng một phương pháp tham chiếu độc lập trong tập kiểm thử.

Đây là lý do phải đặc tả **tính chất của đáp án**, không chỉ một ví dụ đầu ra.

### 13.2. Kết quả xấp xỉ hoặc ngẫu nhiên

Một thuật toán tối ưu hóa có thể trả lời giải gần tối ưu; một mô hình học máy có thể tạo kết quả có xác suất. Khi đó tiêu chí có thể yêu cầu:

- Độ chính xác hoặc mức sai số trong một tập dữ liệu đánh giá xác định.
- Giới hạn chi phí tính toán.
- Điều kiện thống kê và phương pháp đánh giá được công bố.
- Giám sát chất lượng khi phân phối dữ liệu thực tế thay đổi.

Nếu kết quả biến thiên giữa các lần chạy, không nên chỉ dùng một lần thử may mắn để kết luận đạt. Mức tin cậy phải tương xứng với rủi ro của ứng dụng.

### 13.3. Kết quả đúng hôm nay có thể sai ngày mai

Một chương trình tính quy tắc phí, lịch mượn hoặc phân quyền có thể đúng với quy định hiện tại nhưng không còn phù hợp khi chính sách thay đổi. Tiêu chí chấp nhận cần có **phiên bản** hoặc dấu mốc áp dụng nếu quy định và dữ liệu có tính thời gian.

Thay đổi yêu cầu không nhất thiết chứng tỏ lời giải cũ sai theo đặc tả cũ; nó có thể cho thấy **bài toán hiện tại đã khác**. Khi ấy cần đặc tả lại, cập nhật các ca kiểm thử liên quan và đánh giá hồi quy.

### 13.4. Có bài toán không tồn tại thuật toán giải tổng quát

Khoa học máy tính còn đặt câu hỏi về **khả năng tính toán** và **độ phức tạp**. Có những bài toán tổng quát không thể được giải bằng một thuật toán luôn kết thúc và luôn đúng cho mọi đầu vào, điển hình là bài toán dừng. Có những bài toán giải được về lý thuyết nhưng chi phí tính toán quá lớn ở quy mô thực tế.

Khi không thể đáp ứng yêu cầu tuyệt đối, việc “giải bài toán” có thể chuyển thành việc thống nhất **phạm vi thu hẹp**, điều kiện đủ, thuật toán xấp xỉ, mức sai số hoặc ngân sách tài nguyên. Nhưng phải nêu rõ **bảo đảm nào đã thay đổi**; không được gọi một heuristic là lời giải chính xác nếu chưa có chứng minh phù hợp.

## 14. Những lỗi phổ biến khi viết và đánh giá tiêu chí

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Viết “nhanh”, “dễ dùng”, “ổn định” nhưng không có thước đo. | Không có cơ sở thống nhất đạt/chưa đạt. | Nêu điều kiện đo, ngưỡng, cách quan sát và người xác nhận. |
| Chỉ kiểm thử đường thành công. | Bỏ sót lỗi dữ liệu, hết tài nguyên, quyền và yêu cầu trùng. | Bao phủ lỗi, biên, điều kiện sai và trạng thái bất thường. |
| Đồng nhất “không tìm thấy” với “truy vấn lỗi”. | Che khuất sự cố, người dùng nhận thông tin sai. | Đặc tả các loại kết quả và lỗi riêng biệt. |
| Chỉ quan sát phản hồi, không kiểm tra dữ liệu sau cập nhật. | Trả thành công nhưng dữ liệu sai hoặc thiếu. | Kiểm tra hậu điều kiện và bất biến ở nguồn dữ liệu có thẩm quyền. |
| Kiểm tra thuật toán trong bộ nhớ rồi kết luận cả hệ thống đã đúng. | Bỏ qua mạng, giao dịch, đồng thời, quyền và cấu hình. | Bổ sung kiểm thử tích hợp, đầu cuối và vận hành đúng phạm vi. |
| Kiểm thử qua giao diện rồi bỏ qua API. | Hệ thống có thể bị gọi trực tiếp với thao tác trái phép. | Kiểm tra quy tắc tại tầng có thẩm quyền. |
| Chọn đầu vào kiểm thử quá giống nhau. | Bỏ sót trường hợp biên và lớp lỗi khác. | Phân lớp tương đương, kiểm tra biên và sinh dữ liệu. |
| Đổi ngưỡng sau khi nhìn kết quả mà không có quyết định yêu cầu. | Mất ý nghĩa nghiệm thu và khả năng truy vết. | Quản lý phiên bản tiêu chí, lý do thay đổi, phê duyệt và kiểm thử lại. |
| Xem “đã qua 100% ca kiểm thử” là bằng chứng tuyệt đối. | Tạo sự tự tin sai nếu bộ kiểm thử thiếu hoặc sai oracle. | Đánh giá cả chất lượng tiêu chí, phạm vi và giả định. |

## 15. Bài thực hành: tự xác định điều kiện “đã giải”

### Bài A — Đặc tả thuật toán tìm số lớn nhất

Yêu cầu ban đầu: “Viết hàm trả về số lớn nhất trong danh sách số nguyên”.

Hãy trả lời:

1. Nếu danh sách rỗng thì phải trả gì? Có cần yêu cầu tiền điều kiện “danh sách không rỗng” không?
2. Hậu điều kiện nào diễn tả chính xác giá trị lớn nhất, ngoài việc “kết quả là một số trong danh sách”?
3. Hãy viết ít nhất năm trường hợp kiểm thử, gồm số âm, số trùng, một phần tử và vị trí lớn nhất ở cuối.
4. Có thể chứng minh thuật toán quét một lần bằng bất biến vòng lặp nào?
5. Nếu đầu vào có hàng triệu phần tử, độ phức tạp thời gian và bộ nhớ phụ trợ mong đợi là gì?

*Gợi ý:* Với danh sách không rỗng \(a\), kết quả \(m\) phải **thuộc danh sách** và thỏa \(\forall x\in a: x\le m\). Hai điều kiện kết hợp đủ để đặc tả giá trị lớn nhất. Một thuật toán quét một lần đúng có thời gian \(O(n)\) và có thể dùng \(O(1)\) bộ nhớ phụ trợ.

### Bài B — Viết tiêu chí cho máy bán vé

Một máy bán vé cần nhận thanh toán, xuất vé và trả lỗi rõ ràng nếu thanh toán thất bại. Hãy viết tiêu chí chấp nhận cho:

1. Thanh toán thành công và xuất đúng một vé.
2. Thanh toán bị từ chối.
3. Khách bấm thanh toán hai lần.
4. Mạng mất kết nối sau khi bên thanh toán đã ghi nhận.
5. Hai người cùng cố giữ ghế cuối cùng.
6. Thời gian phản hồi trong tải cao.

*Gợi ý:* Phân biệt trạng thái **đã thu tiền** và **đã xuất vé**; với thao tác gồm nhiều thành phần, cần quy trình xử lý khi chỉ một phần thành công. Mọi mệnh đề “đúng một lần” cần được xác định ở mức **hiệu ứng nghiệp vụ**, không mặc định mạng chỉ giao thông điệp một lần.

### Bài C — Phân loại và sửa tiêu chí mơ hồ

Xét các câu:

1. “Dữ liệu luôn chính xác.”
2. “Chương trình phải hỗ trợ nhiều người dùng.”
3. “Chỉ những người có quyền mới xem được thông tin.”
4. “Sắp xếp danh sách theo thứ tự tăng dần.”

Hãy chỉ ra **thông tin còn thiếu** ở từng câu, viết lại một phiên bản có thể kiểm chứng, đồng thời nêu cách thu thập bằng chứng. Ví dụ, câu 4 cần xác định **khóa sắp xếp, quan hệ so sánh, bảo toàn phần tử và yêu cầu ổn định** nếu nghiệp vụ cần.

### Bài D — Tự đánh giá một lời giải đã viết

Chọn một chức năng bạn đã xây dựng, dù nhỏ như kiểm tra mật khẩu hoặc tính điểm trung bình:

1. Viết một câu nêu mục tiêu người dùng.
2. Ghi rõ đầu vào, đầu ra, giả định, giới hạn và môi trường.
3. Lập ít nhất năm tiêu chí chấp nhận, trong đó có một tiêu chí biên và một tiêu chí lỗi.
4. Gắn mỗi tiêu chí với loại bằng chứng phù hợp.
5. Viết một báo cáo: `PASS`, `FAIL` hoặc `PENDING` cho từng tiêu chí, kèm giới hạn của kết luận.

## 16. Mẫu ngắn có thể áp dụng cho bài toán mới

```text
TÊN BÀI TOÁN:
MỤC TIÊU NGƯỜI DÙNG:
PHẠM VI / NGOÀI PHẠM VI:

ĐẦU VÀO:
ĐẦU RA:
GIẢ ĐỊNH:
RÀNG BUỘC / BẤT BIẾN:
MÔI TRƯỜNG THỰC THI:

AC-01:
  Given: ...
  When: ...
  Then: ...
  Kiểm chứng bằng: ...

AC-02:
  Given: ...
  When: ...
  Then: ...
  Kiểm chứng bằng: ...

TIÊU CHÍ CHẤT LƯỢNG:
  Đại lượng đo: ...
  Ngưỡng chấp nhận: ...
  Điều kiện đo: ...

KẾT QUẢ:
  AC-01: PASS / FAIL / PENDING
  AC-02: PASS / FAIL / PENDING
  Bằng chứng: ...
  Giới hạn kiểm tra: ...
  Quyết định nghiệm thu: ...
```

Mẫu này giúp chuyển từ “tôi nghĩ đã làm xong” sang “những người liên quan có thể cùng kiểm tra và đi tới một quyết định có căn cứ”.

## 17. Tổng kết

**Tiêu chí chấp nhận** nối bài toán thực tế với bằng chứng kỹ thuật. Một lời giải đáng tin cậy cần làm được ba việc liên tiếp:

1. **Đặc tả đúng mục tiêu:** xác định rõ đầu vào, đầu ra, giả định, ràng buộc, chất lượng và môi trường.
2. **Đặt điều kiện kiểm chứng:** dùng hành vi quan sát được, tiền/hậu điều kiện, bất biến, trường hợp biên và thước đo phù hợp.
3. **Thu thập bằng chứng và ra quyết định trong phạm vi:** kết hợp kiểm thử, lập luận, đo lường và xác nhận với người sử dụng; công bố những điều chưa được kiểm tra.

Ba câu hỏi nên luôn đặt ra trước khi nói một bài toán đã được giải là: **“Đúng theo đặc tả nào?”**, **“Bằng chứng nào cho thấy đã đúng?”** và **“Kết luận này còn đúng trong những điều kiện nào?”**. Chúng giúp người học chuyển từ tư duy “viết mã chạy được” sang tư duy thiết kế và đánh giá một giải pháp khoa học máy tính có trách nhiệm.
