# Kiểm thử, chứng minh và phân tích tĩnh cung cấp những bằng chứng khác nhau

## 1. “Chương trình chạy đúng” là một kết luận cần bằng chứng

Một chức năng trong nền tảng học tập nhận danh sách điểm, tính điểm trung bình rồi quyết định học viên có đạt hay không. Chạy thử với ba danh sách đều cho kết quả hợp lý. Vậy có thể kết luận chức năng **luôn đúng** không?

Chưa thể. Có thể chương trình sai khi danh sách rỗng, có điểm âm, giá trị rất lớn hoặc một thao tác khác sửa dữ liệu trong lúc tính toán. Để đánh giá **độ đúng chương trình (program correctness)**, ta cần xác định rõ:

- **Yêu cầu:** kết quả nào được coi là đúng với đầu vào hợp lệ?
- **Giả định:** kiểu dữ liệu, giới hạn giá trị, trạng thái môi trường, cách xử lý lỗi là gì?
- **Bằng chứng:** điều gì cho phép tin rằng mã nguồn thực hiện yêu cầu?
- **Phạm vi:** bằng chứng nói về một lần chạy, nhiều lớp đầu vào, mọi đầu vào trong một mô hình hay một cấu hình triển khai cụ thể?

Ba nhóm kỹ thuật quan trọng là **kiểm thử (testing)**, **chứng minh (proof/verification)** và **phân tích tĩnh (static analysis)**. Chúng bổ sung cho nhau nhưng **không cho cùng một loại kết luận**.

| Cách tiếp cận | Hoạt động điển hình | Loại bằng chứng cốt lõi |
| --- | --- | --- |
| **Kiểm thử** | Chạy chương trình với các trường hợp đầu vào và đối chiếu kết quả | Chương trình đã thực hiện đúng hoặc sai trong **những tình huống được kiểm tra** |
| **Chứng minh hình thức** | Lập luận từ đặc tả, các giả định và quy tắc suy diễn | Một **tính chất được bảo đảm trong mô hình**, nếu chứng minh và giả định đều đúng |
| **Phân tích tĩnh** | Phân tích mã hoặc biểu diễn trung gian mà không cần chạy chương trình trên từng đầu vào thực | Những kết luận hoặc cảnh báo **theo quy tắc và mô hình của bộ phân tích** |

Không nên suy ra “đã chạy nhiều test nên đã chứng minh mọi đầu vào đều đúng”, cũng không nên suy ra “đã qua static analyzer nên chương trình không có lỗi”. Ngược lại, một chứng minh đúng trên mô hình cũng chưa tự bảo đảm ứng dụng triển khai thực tế không gặp lỗi hạ tầng, cấu hình hay sai đặc tả.

Trong chương **Độ đúng chương trình** của nền tảng khoa học máy tính, bài học nối logic, bất biến, thuật toán và độ phức tạp với cách phát triển, kiểm tra và vận hành phần mềm thực tế.

### Mục tiêu học tập

1. Phân biệt **đặc tả**, **thực thi**, **quan sát** và **lập luận về tất cả đầu vào**.
2. Đọc đúng ý nghĩa của kiểm thử đơn vị, tích hợp, kiểm thử thuộc tính, fuzzing, coverage và mutation testing.
3. Hiểu điều kiện trước, điều kiện sau, bất biến và chứng minh tính đúng đắn từng phần/toàn phần.
4. Giải thích phân tích tĩnh, hệ kiểu, luồng dữ liệu, phân tích trừu tượng, false positive và false negative.
5. Nhận ra giới hạn của từng công cụ, đặc biệt khi chương trình tổng quát không thể được quyết định hoàn toàn.
6. Kết hợp cả ba cách để xây một bộ bằng chứng phù hợp với rủi ro của hệ thống.

## 2. Tính đúng phụ thuộc đặc tả, không chỉ đầu ra “trông hợp lý”

Một chương trình **đúng theo đặc tả** khi hành vi của nó đáp ứng những điều kiện đã được nêu trong phạm vi xét.

Giả sử cần tìm chỉ số xuất hiện đầu tiên của một số `x` trong mảng đã sắp xếp. Những câu dưới đây là **các đặc tả khác nhau**:

- “Trả về chỉ số bất kỳ có phần tử bằng `x`.”
- “Trả về **chỉ số đầu tiên** có phần tử bằng `x`.”
- “Trả về chỉ số đầu tiên có phần tử **lớn hơn hoặc bằng `x`**.”
- “Trả về `−1` nếu không có phần tử bằng `x`.”
- “Trả về độ dài mảng nếu không có phần tử lớn hơn hoặc bằng `x`.”

Một cài đặt có thể hoàn toàn đúng với đặc tả thứ ba nhưng **sai** với đặc tả thứ nhất nếu nó trả về phần tử lớn hơn `x`. Trước khi kiểm thử hay chứng minh, phải chọn đúng **hợp đồng đầu vào–đầu ra**.

### 2.1. Yêu cầu chức năng và phi chức năng

**Tính đúng chức năng** nói về giá trị, trạng thái và hành vi được phép: tìm đúng học viên, không trừ tồn kho hai lần, không trả về chỉ số sai.

Những yêu cầu phi chức năng gồm:

- Phản hồi trong một thời hạn.
- Giữ giới hạn bộ nhớ.
- Không lộ thông tin cá nhân.
- Chịu được nhiều yêu cầu đồng thời.
- Tiếp tục hoạt động khi mạng hoặc ổ đĩa lỗi.

Các yêu cầu này có thể được viết thành **thuộc tính cần kiểm tra**, nhưng cần đúng mô hình đo: một chứng minh tính toán số học chính xác không tự chứng minh yêu cầu mạng luôn phản hồi trong 100 ms.

### 2.2. Bốn lớp cần phân biệt

~~~text
YÊU CẦU NGHIỆP VỤ
  "Chỉ được cấp chứng chỉ nếu đã đạt mọi bài bắt buộc"
        |
        v
ĐẶC TẢ CÓ THỂ KIỂM TRA
  Complete(s) => ForAll(required lessons, Passed(s, lesson))
        |
        v
THIẾT KẾ + MÃ NGUỒN
  Thuật toán, dữ liệu, xử lý lỗi, giao dịch
        |
        v
CHƯƠNG TRÌNH TRIỂN KHAI
  Runtime, cấu hình, mạng, DB, tác vụ đồng thời
~~~

Bằng chứng có thể chắc chắn ở một lớp nhưng không bao trùm các lớp khác. Ví dụ chứng minh một hàm có điều kiện trước “danh sách đã sắp xếp” **không** giúp ích nếu phía gọi thường xuyên truyền danh sách chưa sắp xếp.

## 3. Khung lập luận: điều kiện trước, điều kiện sau, bất biến

Trong logic Hoare, một hợp đồng dạng:

\[
\{P\}\ C\ \{Q\}
\]

gồm:

- `P`: **điều kiện trước (precondition)**.
- `C`: chương trình hoặc thao tác.
- `Q`: **điều kiện sau (postcondition)**.

Theo cách hiểu chuẩn của **đúng đắn từng phần (partial correctness)**: nếu `P` đúng trước khi chạy, và `C` **kết thúc bình thường**, thì `Q` đúng sau khi chạy. Nó **chưa chứng minh `C` sẽ kết thúc**.

**Đúng đắn toàn phần (total correctness)** cần cả tính đúng đắn từng phần và **tính kết thúc**, trong mô hình và phạm vi đã định.

Đối với chương trình có thể ném ngoại lệ, hủy tác vụ hoặc thay đổi trạng thái bên ngoài, cần xác định thêm **hậu điều kiện cho đường lỗi**, hoặc chủ động giới hạn hợp đồng vào đường chạy bình thường.

### 3.1. Ví dụ: tổng tích lũy

~~~python
def tong(a: list[int]) -> int:
    i = 0
    result = 0

    while i < len(a):
        result += a[i]
        i += 1

    return result
~~~

Giả sử `a` là danh sách số nguyên hữu hạn, không bị sửa đồng thời trong lúc tính; các phép cộng dùng ngữ nghĩa số nguyên Python.

**Điều kiện sau** mong muốn:

\[
result=\sum_{k=0}^{n-1}a[k],
\quad n=len(a).
\]

Một **bất biến vòng lặp** thích hợp ở đầu mỗi lần kiểm tra điều kiện là:

\[
0\le i\le n
\quad\land\quad
result=\sum_{k=0}^{i-1}a[k].
\]

Quy ước tổng trên đoạn rỗng bằng 0.

- **Khởi tạo:** `i=0`, `result=0` nên bất biến đúng.
- **Duy trì:** khi `i<n`, thêm `a[i]` vào `result` và tăng `i` một đơn vị, bất biến đúng với chỉ số mới.
- **Khi dừng:** `i<n` sai và `i≤n` nên `i=n`; từ bất biến suy ra tổng đúng.
- **Tiến triển:** đại lượng `n−i` là số nguyên không âm, giảm đúng 1 mỗi vòng, nên vòng lặp kết thúc.

Đó là một **lập luận tổng quát** về mọi danh sách hợp lệ theo mô hình, khác với việc chạy thử `a=[2,3,5]` rồi nhìn thấy kết quả 10.

### 3.2. Bất biến không nhất thiết đúng giữa từng câu lệnh

Ở ví dụ trên, giữa lệnh `result += a[i]` và `i += 1`, quan hệ tổng theo **giá trị `i` hiện tại** tạm thời không còn đúng. Bất biến được yêu cầu tại **đầu vòng sau khi thân vòng đã hoàn tất**, không phải ở mọi điểm trung gian.

Nếu một luồng khác có thể nhìn vào các biến trong lúc cập nhật, hoặc callback/ngoại lệ có thể xảy ra giữa hai câu lệnh, ta cần xác định thêm **ranh giới quan sát** và tính nguyên tử. Chứng minh tuần tự không tự động trở thành chứng minh cho chương trình đa luồng.

## 4. Kiểm thử: bằng chứng từ những lần thực thi quan sát được

**Kiểm thử phần mềm** chạy mã dưới những điều kiện nhất định, sau đó so sánh hành vi thực tế với **kết quả mong đợi (test oracle)**.

Một ca kiểm thử thường gồm:

1. **Đầu vào và trạng thái ban đầu**.
2. **Hành động thực hiện**.
3. **Kết quả hoặc thuộc tính mong đợi**.
4. **Quan sát thực tế**: đầu ra, ngoại lệ, thay đổi dữ liệu, thời gian, log...
5. **Kết luận Pass/Fail** dựa trên điều kiện so sánh.

Ví dụ, cho hàm `tong`:

~~~python
def test_tong():
    assert tong([]) == 0
    assert tong([7]) == 7
    assert tong([2, -5, 3]) == 0
    assert tong([0, 0, 0]) == 0
~~~

Những ca trên giúp phát hiện các kiểu lỗi thường gặp: thiếu giá trị khởi tạo, bỏ phần tử cuối, giả định sai về số âm, xử lý mảng rỗng.

**Bằng chứng chúng cung cấp:** hàm trả kết quả kỳ vọng **trong các ca đã chạy**, với môi trường và phiên bản mã đã dùng. Nếu ca thử thất bại, ta có một **phản ví dụ cụ thể** cho giả thuyết chương trình đúng với mọi đầu vào.

**Điều chưa chứng minh được:** hàm đúng với tất cả danh sách số nguyên có độ dài bất kỳ.

### 4.1. Vì sao kiểm thử rất mạnh trong việc phát hiện lỗi?

Giả sử có phát biểu:

\[
\forall x\in D:\ Program(x)=Specification(x).
\]

Để **bác bỏ** phát biểu phổ quát, chỉ cần tìm **một** `x∈D` khiến hai vế khác nhau.

Một test thất bại được kiểm tra chính xác chính là phản ví dụ như thế. Nhưng một triệu test thành công chỉ xác nhận một triệu đầu vào đã được thử, trừ khi số đầu vào ấy thực sự bao phủ **toàn bộ miền xét** và mọi điều kiện quan sát.

Vì vậy kiểm thử đặc biệt hữu ích để **tìm lỗi**, không tự động chứng minh **vắng mặt mọi lỗi**.

### 4.2. Kiểm thử có thể chứng minh trên miền hữu hạn đã duyệt hết

Không nên khẳng định tuyệt đối rằng “kiểm thử không bao giờ chứng minh gì”. Nếu miền đầu vào là **hữu hạn và đủ nhỏ**, mọi đầu vào hợp lệ đã được kiểm thử đầy đủ với oracle đáng tin cậy và môi trường/thực thi xác định, ta có thể kết luận chính xác cho **miền hữu hạn đó**.

Ví dụ, một hàm Boolean thuần chỉ nhận **ba bit**, có đúng `2^3=8` đầu vào; thử đầy đủ cả tám đầu vào có thể kiểm chứng toàn bộ bảng chân lý trong mô hình đã xét.

Nhưng nếu còn trạng thái ẩn, lịch chạy đồng thời, cấu hình, ngoại lệ hoặc dữ liệu ngoài, “đã thử hết các giá trị tham số” **không nhất thiết** là đã thử hết mọi tình huống thực thi.

## 5. Những tầng kiểm thử trả lời các câu hỏi khác nhau

| Tầng hoặc kiểu | Trọng tâm | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Unit test** | Hàm hoặc mô-đun nhỏ, phụ thuộc thường được kiểm soát | Tính điểm trung bình |
| **Integration test** | Tương tác giữa nhiều thành phần | Ghi kết quả vào cơ sở dữ liệu rồi đọc lại |
| **Contract/API test** | Hợp đồng giữa bên gọi và bên phục vụ | Mã lỗi, schema JSON, phiên bản API |
| **End-to-end test** | Luồng nghiệp vụ qua nhiều lớp hệ thống | Học viên hoàn thành bài rồi được cấp chứng chỉ |
| **Regression test** | Hành vi trước đây không bị hỏng sau thay đổi | Đảm bảo sửa lỗi điểm âm không hỏng tổng điểm |
| **Property-based test** | Những quy luật đúng với nhiều đầu vào được sinh | Kết quả sắp xếp phải có thứ tự và giữ đa tập phần tử |
| **Fuzzing** | Sinh nhiều đầu vào tự động, thường chú trọng tính đa dạng và dữ liệu bất thường | Tệp bài nộp sai cấu trúc, đầu vào biên của parser |
| **Performance/load test** | Thời gian và tài nguyên khi tải xác định | 1.000 người nộp bài gần đồng thời |
| **Security test** | Hành vi trước đầu vào không tin cậy hoặc quyền truy cập | Học viên không thể xem điểm của người khác |

Tất cả đều là **kiểm thử**, nhưng đo các tính chất và tầng hệ thống khác nhau. Một bộ unit test hoàn hảo đối với hàm tính điểm không chứng minh các giao dịch cơ sở dữ liệu không bị thất lạc khi mất kết nối.

### 5.1. Test oracle: biết kết quả đúng bằng cách nào?

Một test chỉ có ích khi điều kiện mong đợi đủ đáng tin cậy. Nếu code dùng cùng công thức sai cả ở chương trình và trong oracle, test có thể “Pass” mà không phát hiện lỗi.

Ví dụ để kiểm thử hàm tìm kiếm nhị phân, ta có thể dùng một cách **độc lập, đơn giản hơn**: duyệt tuyến tính để tìm vị trí đầu tiên thỏa điều kiện. Việc oracle chậm hơn không quan trọng nếu chỉ thử dữ liệu nhỏ.

**Câu hỏi cần hỏi:** nếu chương trình sai, bằng cách nào test biết nó sai? Oracle có đang sao chép chính logic cần kiểm tra không?

## 6. Chọn dữ liệu kiểm thử: phân lớp và giá trị biên

Không thể tùy tiện chọn vài ví dụ thuận tay rồi kỳ vọng phát hiện mọi lỗi. Một cách hệ thống là chia miền đầu vào thành **các lớp tương đương** có khả năng gây hành vi tương tự và kiểm tra **ranh giới** giữa các lớp.

Với hàm nhận điểm từ 0 đến 10:

| Lớp dữ liệu | Ví dụ | Mục tiêu kiểm tra |
| --- | --- | --- |
| Giá trị nhỏ nhất hợp lệ | 0 | Biên dưới |
| Giá trị lớn nhất hợp lệ | 10 | Biên trên |
| Giá trị trong khoảng | 5, 7 | Luồng thông thường |
| Nhỏ hơn biên | −1 | Từ chối dữ liệu lỗi |
| Lớn hơn biên | 11 | Từ chối dữ liệu lỗi |
| Sai kiểu | `None` hoặc chuỗi | Hợp đồng kiểu / xử lý lỗi |
| Dữ liệu thiếu | Không có trường `score` | Chính sách dữ liệu đầu vào |
| Giá trị cực hạn | Số rất lớn hoặc float đặc biệt | Tràn, kiểm tra miền, so sánh |

Ranh giới `<` và `≤` rất dễ gây lỗi lệch một đơn vị (*off-by-one*). Với mảng, các trường hợp `n=0`, `n=1`, vị trí đầu/cuối, phần tử trùng và không tìm thấy thường cần được ưu tiên.

### 6.1. Khác biệt giữa kiểm tra dữ liệu và assertion nội bộ

Đầu vào từ người dùng, mạng hay tệp cần được **xác thực và xử lý lỗi rõ ràng**. Không nên dùng riêng lệnh `assert` của Python để bảo vệ dữ liệu không tin cậy, vì assertion có thể bị tắt khi chạy Python ở chế độ tối ưu hóa.

~~~python
def chuan_hoa_diem(score):
    if type(score) not in (int, float):
        raise TypeError("Diem phai la so")
    if not (0 <= score <= 10):
        raise ValueError("Diem phai trong [0, 10]")
    return score
~~~

Phần kiểm tra trên còn cần chính sách rõ cho các kiểu số và tính chính xác của số thực theo nghiệp vụ; ví dụ `NaN` không thỏa điều kiện khoảng và sẽ bị từ chối qua phép kiểm tra đã viết. Chương trình sản phẩm cần quyết định có chấp nhận `Decimal`, `bool`, chuỗi số hay không, và tránh làm tròn sai khi điểm có ý nghĩa tài chính hoặc pháp lý.

## 7. Coverage: đã đi qua đâu, chưa nói đúng đến mức nào

**Độ bao phủ kiểm thử (test coverage)** đo những phần mã hoặc cấu trúc chương trình đã được thực thi trong một tập ca thử.

Các loại chỉ số thường gặp:

- **Statement/line coverage:** tỷ lệ câu lệnh hoặc dòng thực thi được chạy.
- **Branch coverage:** tỷ lệ nhánh quyết định đã được thực hiện.
- **Condition coverage:** các thành phần điều kiện Boolean có từng nhận đúng và sai hay không.
- **Path coverage:** những đường thực thi khác nhau; có thể rất nhiều hoặc vô hạn do vòng lặp.
- **MC/DC:** một tiêu chí mạnh hơn ở một số lĩnh vực yêu cầu cho thấy mỗi điều kiện đơn có thể ảnh hưởng độc lập đến kết quả quyết định theo quy tắc cụ thể.

### 7.1. 100% line coverage vẫn có thể bỏ lỗi

~~~python
def chia(a: int, b: int) -> float:
    return a / b
~~~

Một test `chia(8,2)==4` chạy qua **toàn bộ dòng mã**, nên có thể đạt 100% line coverage cho hàm. Nhưng `chia(8,0)` ném ngoại lệ. Nếu đặc tả yêu cầu hàm xử lý rõ trường hợp `b=0`, bộ test chưa kiểm chứng yêu cầu ấy.

Một ví dụ khác: chạy mọi dòng của hàm tính thuế với vài số nhỏ không chứng minh đúng khi số lớn, biên làm tròn hoặc chính sách thuế thay đổi.

**Coverage cho biết phạm vi đã đi qua, không phải tỷ lệ lỗi đã được loại bỏ.**

### 7.2. Coverage vẫn có giá trị

Nếu một nhánh xử lý ngoại lệ chưa từng chạy, đó là dấu hiệu bộ test thiếu chứng cứ cho nhánh ấy. Coverage giúp định hướng ca thử bổ sung và phát hiện vùng mã chưa được kiểm tra.

Không nên tối ưu chỉ số coverage bằng cách tạo các test không có assertion hoặc không có oracle đáng tin. Một test “chạy qua” không nhất thiết “đã kiểm tra đúng”.

## 8. Kiểm thử thuộc tính, metamorphic testing và fuzzing

### 8.1. Thay ví dụ riêng lẻ bằng thuộc tính tổng quát

Giả sử `sort` trả về danh sách đã sắp xếp không giảm. Những thuộc tính cần đúng:

1. **Có thứ tự**:

\[
\forall i\in\{0,\ldots,n-2\}:\ result[i]\le result[i+1].
\]

2. **Giữ nguyên đa tập giá trị**: mỗi giá trị xuất hiện cùng số lần như đầu vào.
3. **Độ dài không đổi**: `len(result)=len(input)`.
4. **Không thay đổi đầu vào**, nếu hợp đồng yêu cầu hàm thuần trả về bản sao.

Chỉ kiểm tra tính có thứ tự là **chưa đủ**: một hàm luôn trả về danh sách rỗng cũng tạo kết quả “đã sắp xếp”.

~~~python
from collections import Counter

def check_sort_properties(original, result):
    assert len(result) == len(original)
    assert all(result[i] <= result[i+1] for i in range(len(result)-1))
    assert Counter(result) == Counter(original)
~~~

Với các giá trị là số nguyên thông thường, ba thuộc tính đầu đủ để xác nhận `result` là một dãy sắp xếp hợp lệ của đầu vào. Nếu có các giá trị đặc biệt như `NaN`, quy tắc so sánh và đếm cần được xác định lại.

**Property-based testing** có thể sinh nhiều danh sách (rỗng, trùng, âm, dài...) và kiểm tra thuộc tính này. Một số công cụ còn **thu nhỏ phản ví dụ (shrinking)** để tạo ca thất bại ngắn và dễ hiểu hơn.

### 8.2. Metamorphic testing khi không có oracle trực tiếp

Đôi khi rất khó biết ngay đáp án chính xác của một đầu vào lớn. Ta kiểm tra **quan hệ giữa nhiều lần chạy**.

Ví dụ với hàm tổng:

\[
sum(a+b)=sum(a)+sum(b),
\]

trong đó `a+b` là phép nối hai danh sách.

Hoặc với hàm tìm giá trị lớn nhất trên danh sách không rỗng:

\[
max(a+[x])=\max(max(a),x).
\]

Nếu quan hệ này bị phá, có thể có lỗi. Tuy nhiên, một hàm sai vẫn có thể thỏa một số quan hệ metamorphic; các quan hệ đó **không tự đủ** để chứng minh mọi yêu cầu.

### 8.3. Fuzzing và kiểm thử khác biệt

**Fuzzing** tự động sinh hoặc biến đổi nhiều đầu vào để phát hiện crash, sai bộ nhớ, timeout, vi phạm bất biến hoặc đầu ra bất thường. Nó đặc biệt hữu ích với parser, decoder và các thành phần nhận dữ liệu từ bên ngoài.

**Differential testing** chạy cùng đầu vào trên hai cài đặt độc lập và so sánh kết quả. Khi có bất đồng, ít nhất một thành phần hoặc giả định đang không nhất quán, nhưng vẫn cần biết đặc tả để xác định cái nào đúng.

Không nên kết luận hai cài đặt giống kết quả là chắc chắn đúng: chúng có thể chia sẻ cùng một lỗi hoặc cùng diễn giải sai đặc tả.

## 9. Mutation testing: liệu bộ test có đủ nhạy để phát hiện lỗi?

**Mutation testing** chủ động tạo các thay đổi nhỏ trong mã, chẳng hạn thay `<` bằng `<=`, `+` bằng `−` hoặc xóa một kiểm tra, rồi chạy lại bộ test.

Nếu test phát hiện được biến thể sai, ta nói **mutation bị tiêu diệt (killed)**. Nếu biến thể vẫn vượt qua test, nó có thể chỉ ra ca thử thiếu hoặc oracle yếu.

Ví dụ:

~~~python
def thuoc_khoang(x: int) -> bool:
    return 0 <= x <= 10
~~~

Một mutation có thể biến thành:

~~~python
def thuoc_khoang_mutant(x: int) -> bool:
    return 0 < x <= 10
~~~

Nếu bộ test không có `x=0`, mutation có thể sống sót. Bổ sung test cho biên dưới giúp phát hiện.

### 9.1. Không phải mọi mutation sống sót đều chứng minh test yếu

Có các mutation **tương đương về mặt ngữ nghĩa** trên miền đầu vào hợp lệ; chúng không thể bị phân biệt bằng test chỉ quan sát đầu ra hợp đồng. Một số mutation có thể không thuộc vùng mã được gọi hoặc không làm thay đổi hành vi có ý nghĩa nghiệp vụ.

Do đó chỉ số mutation score hữu ích nhưng không phải **chứng minh độ đúng của chương trình** và phải được diễn giải trong phạm vi công cụ tạo mutation.

## 10. Chứng minh hình thức: kết luận dựa trên logic và mô hình

**Chứng minh hình thức (formal proof)** khác với kiểm thử ở chỗ nó xây dựng một chuỗi suy luận từ **tiên đề, quy tắc logic và giả định được ghi rõ**, nhằm thiết lập một thuộc tính trên **toàn bộ miền đầu vào được mô hình hóa**.

Các phong cách thường gặp:

- Chứng minh bằng tay từ điều kiện trước/sau và bất biến.
- Dùng một hệ quy tắc như **logic Hoare**.
- Dùng **proof assistant** để máy kiểm tra các bước chứng minh.
- Sử dụng **SMT solver** hoặc công cụ kiểm chứng để tìm bằng chứng, phản ví dụ hoặc kết luận trong một lý thuyết được hỗ trợ.
- Dùng **model checking** để khám phá không gian trạng thái và kiểm tra tính chất trên mô hình được khai báo.

Điểm quan trọng là **phát biểu chính xác** điều được chứng minh: kết quả đúng, không vượt giới hạn mảng, không có deadlock, mọi yêu cầu cuối cùng được phục vụ, hay một ràng buộc dữ liệu luôn được duy trì.

### 10.1. Một chứng minh có điều kiện

Nếu ta chứng minh:

\[
\{Sorted(a)\}\ BinarySearch(a,x)\ \{CorrectIndex\},
\]

thì kết luận dựa trên điều kiện `Sorted(a)`. Nó không có nghĩa hàm sẽ đúng khi nhận mảng chưa sắp xếp.

Tương tự, nếu mô hình số học coi số nguyên có độ chính xác vô hạn, chứng minh không mặc nhiên bảo đảm cho kiểu số nguyên 32 bit có giới hạn và các quy tắc tràn số khác nhau.

**Độ tin cậy của chứng minh** phụ thuộc vào độ đúng của đặc tả, các giả định môi trường, mô hình ngôn ngữ và sự tương ứng giữa mã đã chứng minh với mã thật được triển khai.

### 10.2. Chứng minh bằng tay có giá trị gì?

Một chứng minh có cấu trúc giúp:

1. Làm rõ **trường hợp biên**.
2. Nêu các giả định ẩn.
3. Chỉ ra **lý do** thuật toán đúng, thay vì chỉ thấy nó chạy đúng.
4. Hướng dẫn thiết kế các test cho đường lỗi và điều kiện trước.
5. Phát hiện những chỗ mã sửa đổi có thể phá bất biến.

Không nhất thiết phải có một proof assistant mới có thể suy luận hình thức, nhưng với hệ thống lớn, việc kiểm tra cơ học có thể giúp hạn chế lỗi lập luận hoặc bỏ sót nghĩa vụ chứng minh.

## 11. Ví dụ xuyên suốt: tìm vị trí đầu tiên không nhỏ hơn x

Để so sánh ba phương pháp bằng một đối tượng cụ thể, xét **lower bound** trên danh sách số nguyên đã sắp xếp không giảm.

### 11.1. Đặc tả rõ ràng

Đầu vào:

- Danh sách hữu hạn `a` gồm số nguyên, đã sắp xếp **không giảm**.
- Giá trị mục tiêu `x` là số nguyên.
- Danh sách không bị sửa đồng thời khi hàm chạy.

Đầu ra: chỉ số `p` đầu tiên sao cho `a[p]≥x`. Nếu không có phần tử nào thỏa, trả `p=len(a)`.

Có thể viết điều kiện sau:

\[
0\le p\le n,
\]

\[
\forall k<p:\ a[k]<x,
\]

\[
\forall k\ (p\le k<n):\ a[k]\ge x.
\]

Với `n=len(a)`. Đây là đặc tả mạnh hơn câu “trả về một vị trí có phần tử ≥x”, vì nó bắt buộc vị trí trả về phải là **đầu tiên**.

### 11.2. Cài đặt

~~~python
def lower_bound(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2

        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid

    return lo
~~~

Thuật toán duy trì khoảng chưa được phân loại `[lo,hi)` và mỗi bước giảm kích thước khoảng này. Trong Python, biểu thức tính `mid` không bị tràn số nguyên thông thường; ở ngôn ngữ dùng số nguyên có giới hạn, cách tính trung điểm là một chi tiết cài đặt cần xét.

### 11.3. Kiểm thử ví dụ

~~~python
def test_lower_bound_examples():
    assert lower_bound([], 5) == 0
    assert lower_bound([2], 2) == 0
    assert lower_bound([2], 3) == 1
    assert lower_bound([1, 3, 3, 3, 8], 3) == 1
    assert lower_bound([1, 3, 3, 3, 8], 4) == 4
    assert lower_bound([1, 3, 3, 3, 8], 0) == 0
    assert lower_bound([1, 3, 3, 3, 8], 9) == 5
~~~

Các ca này kiểm tra danh sách rỗng, một phần tử, giá trị trùng, phần tử không có trong danh sách, nhỏ hơn tất cả và lớn hơn tất cả.

Chúng hữu ích, nhưng không chứng minh mọi danh sách sắp xếp có độ dài bất kỳ đều cho kết quả đúng.

### 11.4. Kiểm thử thuộc tính với oracle độc lập

Một oracle đơn giản là duyệt từ trái sang phải:

~~~python
def oracle_lower_bound(a: list[int], x: int) -> int:
    for i, value in enumerate(a):
        if value >= x:
            return i
    return len(a)


def test_lower_bound_small_domain():
    from itertools import combinations_with_replacement

    values = [-2, 0, 2]
    for n in range(6):
        for values_tuple in combinations_with_replacement(values, n):
            a = list(values_tuple)
            for x in range(-3, 4):
                assert lower_bound(a, x) == oracle_lower_bound(a, x)
~~~

Bộ test trên thử **toàn bộ danh sách không giảm có độ dài từ 0 đến 5 trên tập giá trị `{-2,0,2}`**, với `x` từ −3 đến 3. Vì vậy nó kiểm tra toàn diện **miền hữu hạn đã định nghĩa**, không phải mọi danh sách số nguyên.

Oracle duyệt tuyến tính dùng logic đơn giản hơn tìm kiếm nhị phân, giúp giảm nguy cơ sao chép cùng một lỗi ranh giới.

### 11.5. Chứng minh hình thức bằng bất biến

Ở đầu mỗi lần kiểm tra điều kiện vòng lặp, giữ:

\[
I:\quad 0\le lo\le hi\le n,
\]

\[
\forall k<lo:\ a[k]<x,
\]

\[
\forall k\ (hi\le k<n):\ a[k]\ge x.
\]

Nghĩa là mọi vị trí bên trái `lo` đã được xác nhận có giá trị nhỏ hơn `x`; mọi vị trí từ `hi` tới cuối đã được xác nhận có giá trị ≥`x`. Khoảng `[lo,hi)` chứa các vị trí chưa phân loại.

**Khởi tạo:** `lo=0`, `hi=n`. Hai vùng được phân loại đều rỗng; mệnh đề về chúng đúng. Bất biến chỉ số cũng đúng.

**Duy trì — nhánh `a[mid]<x`:** danh sách đã sắp xếp không giảm, nên mọi phần tử từ `lo` đến `mid` đều nhỏ hơn `x`. Kết hợp vùng trước `lo`, ta có thể đặt `lo=mid+1`. Vùng từ `hi` trở đi không đổi.

**Duy trì — nhánh `a[mid]≥x`:** vì danh sách không giảm, mọi phần tử từ `mid` đến `hi−1` đều ≥`x`. Kết hợp vùng từ `hi` trở đi, ta đặt `hi=mid`. Vùng trước `lo` không đổi.

**Kết thúc:** khi `lo<hi` sai nhưng bất biến vẫn cho `lo≤hi`, suy ra `lo=hi`. Hai vùng phân loại phủ toàn bộ mảng: trước `lo` mọi phần tử nhỏ hơn `x`, từ `lo` trở đi mọi phần tử ≥`x`. Vì vậy `p=lo` thỏa đúng hậu điều kiện.

**Chứng minh dừng:** khi `lo<hi`, ta có:

\[
lo\le mid<hi.
\]

Nếu cập nhật `lo=mid+1`, độ dài `hi−lo` giảm ít nhất 1; nếu cập nhật `hi=mid`, độ dài cũng giảm ít nhất 1. Đại lượng `hi−lo` là số nguyên không âm, không thể giảm nghiêm ngặt mãi. Vòng lặp kết thúc.

Cùng một bài toán, **kiểm thử** cho bằng chứng từ nhiều ca quan sát, còn **chứng minh** cho một kết luận tổng quát **trong điều kiện mảng đã sắp xếp và mô hình xử lý số nguyên đã nêu**.

### 11.6. Phân tích tĩnh nhìn thấy gì?

Một bộ kiểm tra kiểu có thể xác minh một số quan hệ kiểu: `a` là danh sách số nguyên và `x` được dùng như số nguyên trong những phép so sánh/cộng trừ.

Một bộ phân tích khoảng giá trị có thể suy diễn từ `lo<hi`, `mid=lo+(hi−lo)//2` rằng:

\[
0\le lo\le mid<hi\le n
\]

nếu nó có đủ khả năng xử lý bất biến và số học của vòng lặp. Từ đó có thể **chứng minh không truy cập ngoài biên `a[mid]`** trong mô hình thích hợp.

Tuy nhiên, **không phải mọi static analyzer tự động có thể tìm hoặc chứng minh đầy đủ bất biến về thứ tự của mọi phần tử**. Công cụ có thể cần chú thích, chứng minh thủ công hoặc một mô hình mạnh hơn để kết luận rằng vị trí trả về là **đầu tiên**.

Sự khác nhau rất quan trọng:

- **Kiểm tra kiểu thành công** không đồng nghĩa chứng minh thuật toán tìm đúng đáp án.
- **Không cảnh báo truy cập ngoài biên** không đồng nghĩa chứng minh tính đúng của điều kiện sau.
- **Một bất biến hình thức được chứng minh** có thể bao phủ mạnh hơn các thuộc tính mà một static analyzer cụ thể kiểm tra.

## 12. Một lỗi nhỏ và ba cách tìm ra nó

Giả sử ai đó sửa nhánh `else` thành:

~~~python
def lower_bound_loi(a: list[int], x: int) -> int:
    lo, hi = 0, len(a)

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if a[mid] < x:
            lo = mid + 1
        else:
            hi = mid - 1  # SAI với quy ước [lo, hi)

    return lo
~~~

Với `a=[3]` và `x=3`:

- Ban đầu `lo=0`, `hi=1`, `mid=0`.
- `a[mid]≥x` nên `hi=−1`.
- Điều kiện vòng lặp sai và hàm trả `lo=0`; trường hợp này **ngẫu nhiên đúng**.
  
Nhưng với `a=[1,3]` và `x=3`:

- Ban đầu `lo=0`, `hi=2`, `mid=1`, `a[1]=3`.
- Nhánh sai đặt `hi=0`, loại vị trí 1.
- Vòng lặp kết thúc với `lo=0`, trả 0 dù phần tử đầu tiên ≥3 ở vị trí 1.

### 12.1. Kiểm thử phát hiện phản ví dụ

~~~python
assert lower_bound_loi([1, 3], 3) == 1
# AssertionError: hàm trả 0
~~~

Một test thất bại **bác bỏ** tính đúng tổng quát của hàm sai. Không cần chạy hàng triệu trường hợp.

### 12.2. Chứng minh chỉ ra nghĩa vụ bị vi phạm

Khi `a[mid]≥x`, vị trí `mid` có thể **chính là vị trí đầu tiên hợp lệ**. Đặt `hi=mid−1` loại mất `mid` mà không có bằng chứng rằng `mid` không thể là đáp án. Phép cập nhật phá **bất biến vùng từ `hi` trở đi đều ≥`x`**, vì vùng mới có thể chứa một phần tử nhỏ hơn `x`.

Do đó không thể hoàn thành chứng minh bước duy trì theo bất biến đã chọn.

### 12.3. Phân tích tĩnh có nhất thiết phát hiện không?

Không. Hàm sai có thể vẫn **hợp lệ về kiểu**, không đọc phần tử ngoài biên và kết thúc. Một bộ phân tích chỉ kiểm tra kiểu và truy cập bộ nhớ có thể **không cảnh báo**.

Một công cụ phân tích mạnh hơn, biết hậu điều kiện của lower bound và có cơ chế kiểm tra bất biến hoặc chứng minh tự động, **có thể** tìm được phản ví dụ hoặc báo không chứng minh được điều kiện mong muốn. Nhưng không nên mặc định mọi công cụ phân tích tĩnh đều hiểu **ngữ nghĩa nghiệp vụ** của hàm.

Bài học: ba phương pháp không thay thế nhau. Chúng kiểm tra các **mệnh đề khác nhau**, và chỉ khi đặt câu hỏi đủ rõ mới so sánh được bằng chứng.

## 13. Phân tích tĩnh: suy luận về mã mà không chạy theo từng đầu vào thực

**Phân tích tĩnh (static analysis)** là họ phương pháp kiểm tra thuộc tính của chương trình dựa trên **mã nguồn, mã trung gian, bytecode hoặc mô hình chương trình**, không cần thực thi toàn bộ chương trình với mọi dữ liệu đầu vào thực như kiểm thử động.

Các công cụ rất khác nhau về mục tiêu:

| Loại phân tích | Đầu ra thường gặp | Ví dụ |
| --- | --- | --- |
| **Lint / quy tắc mã** | Cảnh báo mẫu cú pháp hoặc phong cách dễ gây lỗi | Biến chưa dùng, nhánh điều kiện đáng ngờ |
| **Kiểm tra kiểu tĩnh** | Xác nhận hoặc cảnh báo về quan hệ kiểu trong mô hình | Dùng chuỗi ở nơi cần số |
| **Luồng dữ liệu (data-flow)** | Thuộc tính có thể truyền qua các điểm chương trình | Biến chưa khởi tạo, giá trị có thể null |
| **Phân tích khoảng / giá trị** | Cận giá trị biến hoặc chỉ số | Chỉ số có thể âm hoặc vượt kích thước |
| **Phân tích taint** | Luồng dữ liệu từ nguồn không tin cậy tới điểm nhạy cảm | Chuỗi người dùng đi vào câu lệnh SQL |
| **Phân tích điều khiển** | Các nhánh, đường thực thi, mã không thể tới | Code không thể được chạy theo mô hình |
| **Phân tích rò rỉ tài nguyên** | Đường xử lý có thể bỏ quên giải phóng | File mở nhưng không đóng |
| **Phân tích luồng đồng thời** | Truy cập dữ liệu chia sẻ và ràng buộc đồng bộ | Khả năng data race |
| **Phân tích trừu tượng** | Xấp xỉ có cấu trúc của nhiều trạng thái chạy | Chứng minh một biến luôn thuộc miền hợp lệ |

Một công cụ có thể kết hợp nhiều loại phân tích trên. Tên “static analyzer” **không nói đủ** nó chứng minh được gì.

### 13.1. Phân biệt linter, type checker và bộ kiểm chứng

Một **linter** phát hiện các mẫu dễ gây lỗi hoặc vi phạm quy ước; nhiều cảnh báo là **heuristic**, không phải định lý.

Một **bộ kiểm tra kiểu** chứng minh một số quan hệ về kiểu trên chương trình mà nó chấp nhận, theo hệ kiểu đang dùng. Điều này có thể loại trừ **một lớp lỗi kiểu**, nhưng thường không bảo đảm tính đúng của thuật toán hoặc ràng buộc nghiệp vụ.

Một **bộ kiểm chứng hình thức** có thể nhận đặc tả và kiểm tra/đòi chứng minh những tính chất cụ thể. Một số công cụ kiểm chứng cũng dùng phân tích tĩnh. Các tên gọi **có giao nhau về kỹ thuật**, không phải ba hộp công cụ tách biệt hoàn toàn.

## 14. Phân tích luồng dữ liệu và phép xấp xỉ trừu tượng

### 14.1. Control-flow graph (CFG)

Một chương trình có thể được biểu diễn thành **đồ thị luồng điều khiển**:

~~~text
        Đầu hàm
           |
           v
       Điều kiện?
       /       \
   Đúng       Sai
     |          |
  Nhánh A     Nhánh B
     \          /
      \        /
       v      v
       Điểm gộp
           |
           v
         Kết thúc
~~~

Bộ phân tích quan sát trạng thái trừu tượng tại mỗi điểm và truyền thông tin dọc theo các cạnh theo từng phép gán/điều kiện.

Ví dụ: sau kiểm tra `if x is None: return`, một bộ kiểm tra kiểu có thể suy ra `x` không còn `None` trên đường đi tiếp, nên truy cập phương thức của `x` an toàn hơn về kiểu.

### 14.2. Phân tích khoảng (interval analysis)

Giả sử có:

~~~python
def read_at(a: list[int], index: int) -> int:
    if index < 0 or index >= len(a):
        raise IndexError("chi so ngoai gioi han")
    return a[index]
~~~

Trên đường tới lệnh `return`, điều kiện rẽ nhánh cho phép suy ra:

\[
0\le index<len(a).
\]

Một bộ phân tích **có khả năng theo dõi ràng buộc này** có thể kết luận chỉ số an toàn.

Ngược lại:

~~~python
def read_at_unsafe(a: list[int], index: int) -> int:
    if index > len(a):
        raise IndexError("chi so qua lon")
    return a[index]
~~~

Điều kiện thiếu `index==len(a)` và `index<0`. Một bộ phân tích khoảng có thể chỉ ra các đường thực thi `index=len(a)` hoặc `index=−1` vẫn đi tới phép đọc. Trong Python, chỉ số âm có ngữ nghĩa riêng và không nhất thiết ném ngoại lệ, nhưng nếu **đặc tả** yêu cầu chỉ số không âm thì đó vẫn là một lỗi hợp đồng.

### 14.3. Abstract interpretation: theo dõi tập trạng thái bằng một mô hình nhỏ

**Phân tích trừu tượng (abstract interpretation)** thay vì giữ chính xác mọi trạng thái cụ thể, giữ một biểu diễn **bao phủ** nhiều trạng thái.

Ví dụ, một biến có thể mang một trong vô số số nguyên, nhưng ta chỉ ghi:

\[
x\in[0,100].
\]

Khi gặp `y=x+1`, một phép chuyển trừu tượng có thể suy ra:

\[
y\in[1,101].
\]

Sau điều kiện `if y < 50`, ở nhánh Đúng có thể làm hẹp thành:

\[
y\in[1,49].
\]

Đây không phải một lần chạy với giá trị `y` cụ thể mà là **suy luận về mọi giá trị được biểu diễn trong khoảng trừu tượng**.

Một phép xấp xỉ **bao trên (over-approximation)** an toàn không bỏ sót trạng thái thực có thể xảy ra, nhưng đôi khi đưa vào cả **trạng thái không thể xảy ra**. Nếu một trạng thái trừu tượng có thể vi phạm điều kiện, công cụ có thể cảnh báo dù không tồn tại ca thực nào gây lỗi.

Ví dụ, nếu biết `x∈[0,10]`, `y∈[0,10]` nhưng không theo dõi quan hệ `x=y`, công cụ có thể cho rằng `x−y` thuộc `[−10,10]`; trong chương trình thực nếu `x==y` luôn đúng thì hiệu luôn 0. Sự mất **thông tin quan hệ** tạo ra cảnh báo bảo thủ.

### 14.4. Hợp nhất nhánh và điểm cố định

Khi hai nhánh điều khiển gặp nhau, bộ phân tích cần **hợp nhất thông tin** từ cả hai nhánh. Với vòng lặp, thông tin có thể được truyền qua vòng nhiều lần cho tới một **điểm cố định** của phân tích.

Để công cụ luôn kết thúc trên những chương trình phức tạp, một số phân tích dùng kỹ thuật như **widening** để đẩy nhanh hội tụ; điều đó có thể làm kết quả **kém chính xác hơn**.

Vì vậy “không chứng minh được” có thể là vì công cụ thiếu miền trừu tượng đủ mạnh hoặc hết ngân sách phân tích, **không có nghĩa chương trình thật sự sai**.

## 15. Soundness, completeness và ý nghĩa cảnh báo

Hai thuật ngữ dễ bị hiểu sai trong phân tích chương trình là **soundness** và **completeness**. Phải nói rõ công cụ đang cố chứng minh **tính an toàn** hay đang cố phát hiện **lỗi**.

### 15.1. Ví dụ một bộ phân tích an toàn

Giả sử công cụ muốn kiểm tra thuộc tính:

> “Mọi đường chạy hợp lệ đều không đọc bộ nhớ ngoài giới hạn.”

Một bộ phân tích **sound cho việc xác nhận an toàn** chỉ được trả về `SAFE` nếu thuộc tính **thật sự đúng** trong mô hình đã cho.

Nếu công cụ dùng xấp xỉ bao trên, nó có thể thấy một lỗi **khả dĩ** trong mô hình trừu tượng và trả `POSSIBLE_ERROR`, kể cả khi thực tế không có đường chạy lỗi.

- **False positive (cảnh báo giả):** công cụ báo có khả năng lỗi, nhưng không có lỗi thật trong phạm vi xét.
- **False negative (bỏ sót lỗi):** công cụ cho qua/đánh dấu an toàn dù có một đường chạy lỗi thật.

Một công cụ sound khi khẳng định `SAFE` **không được có false negative theo nghĩa này**, nhưng có thể có false positive. Điều này phụ thuộc vào việc mô hình hóa chính xác mã, dữ liệu ngoài, aliasing, ngoại lệ và môi trường.

### 15.2. Nếu công cụ tập trung phát hiện lỗi thì cách gọi có thể đổi

Có công cụ được thiết kế để **chỉ báo lỗi khi có bằng chứng lỗi**, chấp nhận không phát hiện mọi lỗi. Khi đó người ta đôi khi mô tả “soundness của báo cáo lỗi” là mỗi cảnh báo đã chứng thực thật sự tương ứng một lỗi.

Do hướng diễn đạt khác nhau, câu “công cụ sound” **chưa đủ** nếu không nói nó bảo đảm điều gì:

- **Không báo `SAFE` sai**?
- Hay **không đưa cảnh báo lỗi giả**?
- Hay đang bảo đảm một mệnh đề trong một phân tích trừu tượng nhất định?

Đọc tài liệu công cụ, xác định **ý nghĩa mỗi trạng thái kết quả** và những giả định về ngôn ngữ/phiên bản.

### 15.3. Ba trạng thái tốt hơn hai trạng thái

Một bộ phân tích nghiêm túc thường cần phân biệt:

| Kết quả | Diễn giải đúng |
| --- | --- |
| **PROVED / SAFE** | Thuộc tính đã được chứng minh trong mô hình và giả định |
| **COUNTEREXAMPLE / BUG** | Có đường thực thi hoặc mô hình phản ví dụ; cần xác minh nó tương ứng chương trình thật |
| **UNKNOWN / INCONCLUSIVE** | Công cụ không đủ bằng chứng để kết luận đúng hoặc sai |

Đối với một công cụ chính xác tuyệt đối trên mô hình, phản ví dụ phải là đường thực thi thật trong mô hình. Nhưng **mô hình trừu tượng** có thể đưa ra *spurious counterexample* (phản ví dụ giả), cần được tinh chỉnh hoặc kiểm tra.

**UNKNOWN không đồng nghĩa UNSAFE**, cũng không đồng nghĩa SAFE.

## 16. Tại sao không có bộ phân tích hoàn hảo cho mọi chương trình?

Trong mô hình chương trình tổng quát đủ sức mô phỏng máy Turing, **bài toán dừng** không có một thuật toán luôn kết thúc và luôn trả lời đúng cho mọi chương trình/đầu vào.

Vì vậy nếu một bộ phân tích có thể đọc **mọi chương trình**, luôn kết thúc và trả lời chính xác chương trình sẽ dừng hay chạy vô hạn, nó sẽ là một bộ quyết định bài toán dừng — điều đã được chứng minh là không thể.

Nhiều tính chất **ngữ nghĩa không tầm thường** của hàm mà chương trình tổng quát tính được cũng có kết quả bất khả tương ứng, thường được liên hệ với **định lý Rice**. Điều này không có nghĩa mọi câu hỏi về mã đều không quyết định được.

Ví dụ:

- Kiểm tra **mã nguồn có chứa từ khóa `while`** hay không là câu hỏi cú pháp trên chuỗi hữu hạn, quyết định được.
- Kiểm tra **mọi lần chạy có dừng** đối với một chương trình Turing-complete nói chung có thể dẫn đến bài toán không quyết định được.
- Kiểm tra một **hệ trạng thái hữu hạn** có đạt trạng thái lỗi hay không thường quyết định được bằng duyệt đồ thị trạng thái, dù tập trạng thái có thể rất lớn.
- Kiểm tra một chương trình **đã được giới hạn số bước** có đến trạng thái lỗi trong giới hạn đó không là một bài toán khác, quyết định được bằng mô phỏng hữu hạn.

Giới hạn bất khả là lý do các bộ phân tích thực tế dùng **xấp xỉ, giả định, tập con ngôn ngữ hoặc kết quả UNKNOWN**, không phải lý do để bỏ công cụ phân tích.

### 16.1. Độ phức tạp khác tính quyết định được

Một câu hỏi có thể **quyết định được** nhưng phải duyệt tới `2^n` trạng thái, `n!` phương án hoặc nhiều hơn. Một bộ model checker có thể hết RAM, hết thời gian hoặc dừng ở trạng thái UNKNOWN dù tính chất đang xét **về lý thuyết vẫn quyết định được** trên mô hình hữu hạn.

Không nên diễn giải timeout của công cụ như một chứng minh “bài toán không giải được về mặt toán học”.

## 17. Model checking, SMT, chứng minh tự động và kiểm chứng giới hạn

Các phương pháp dưới đây liên quan mật thiết tới phân tích tĩnh hoặc chứng minh hình thức, nhưng **không thể gộp tất cả thành một “máy chứng minh đúng toàn hệ thống”**.

### 17.1. Model checking trên hệ trạng thái hữu hạn

**Model checking** biểu diễn hệ thống thành các **trạng thái** và **chuyển trạng thái**, rồi kiểm tra tính chất đã nêu.

Ví dụ, một quy trình cấp chứng chỉ có trạng thái:

~~~text
START
  |
  v
LESSONS_DONE
  |
  v
EXAM_PASSED
  |
  v
CERTIFICATE_ISSUED
~~~

Có thể muốn kiểm tra bất biến:

\[
status=CERTIFICATE\_ISSUED
\Rightarrow lessonsDone\land examPassed.
\]

Một model checker có thể duyệt trạng thái có thể đạt của mô hình và xác định **có trạng thái nào phát hành chứng chỉ mà chưa đạt điều kiện** hay không.

Nếu tìm thấy đường đi:

~~~text
START -> CERTIFICATE_ISSUED
~~~

trong mô hình, đó là **phản ví dụ** cho tính chất. Nó cũng giúp người phát triển xác định chuyển trạng thái nào chưa được ràng buộc.

Nhưng kết luận chỉ áp dụng cho **mô hình được cung cấp**, không tự động cho mã ứng dụng thật. Nếu mô hình bỏ qua cơ chế quản trị có thể cấp chứng chỉ trực tiếp, ta có thể chứng minh đúng trên mô hình thiếu một đường thao tác quan trọng.

### 17.2. State-space explosion

Nếu một thành phần có 10 trạng thái và có 20 thành phần độc lập, tích không gian trạng thái có thể có tới:

\[
10^{20}
\]

tổ hợp. Không gian trạng thái lớn là thách thức ngay cả khi mỗi thành phần hữu hạn và bài toán kiểm chứng có thể quyết định về lý thuyết.

Các công cụ có thể dùng trừu tượng hóa, giảm thứ tự bộ phận, biểu diễn ký hiệu, tìm kiếm có hướng hoặc các kỹ thuật khác để tránh duyệt tường minh toàn bộ tổ hợp.

### 17.3. Bounded model checking

**Bounded model checking (BMC)** tìm đường phản ví dụ có độ dài **không vượt giới hạn `k`** theo mô hình, thường bằng cách mã hóa thành một bài toán SAT/SMT.

Nếu công cụ báo tìm thấy một phản ví dụ độ dài 12, ta đã có một dấu hiệu cụ thể để kiểm tra. Nếu công cụ báo **không có phản ví dụ trong 12 bước**, không được tùy tiện kết luận **không có phản ví dụ ở bước thứ 13, 100 hay 1 triệu**.

Chỉ khi có một lập luận bổ sung chứng minh **giới hạn `k` đã đủ bao trùm** mọi hành vi cần xét (ví dụ một giới hạn hoàn chỉnh đã chứng minh) mới có thể suy rộng thành kết luận toàn phần.

### 17.4. SMT solver và nghĩa vụ chứng minh

**SMT (Satisfiability Modulo Theories)** giải các công thức logic kết hợp với một số lý thuyết như số nguyên, số thực, mảng, bit-vector hoặc các cấu trúc khác.

Ví dụ một nghĩa vụ chứng minh an toàn chỉ số có thể là:

\[
0\le lo<hi\le n
\quad\land\quad
mid=lo+\left\lfloor\frac{hi-lo}{2}\right\rfloor
\quad\Rightarrow\quad
0\le mid<n.
\]

Một SMT solver hỗ trợ các lý thuyết phù hợp có thể kiểm tra tính hợp lệ của mệnh đề thông qua việc tìm mô hình phản ví dụ cho phủ định.

Tuy nhiên, hỗ trợ lý thuyết, giới hạn tài nguyên và chiến lược giải khác nhau. Công cụ có thể trả **SAT**, **UNSAT** hoặc **UNKNOWN** trong bài toán kiểm tra tính thỏa, và cần diễn giải đúng hướng mã hóa:

- **UNSAT của phủ định nghĩa vụ** cho biết không tồn tại phản ví dụ trong mô hình, nên nghĩa vụ được chứng minh.
- **SAT của phủ định** cho một cách gán vi phạm nghĩa vụ trong mô hình.
- **UNKNOWN** không cho phép kết luận nghĩa vụ đúng hay sai.

### 17.5. Proof assistant và khoảng cách từ mã tới sản phẩm

Một **proof assistant** cho phép mô tả định lý, chương trình hoặc hệ suy diễn và kiểm tra máy móc những bước chứng minh hợp lệ.

Dù có bằng chứng hình thức, vẫn cần quan tâm:

- Đặc tả có **diễn đạt đúng yêu cầu nghiệp vụ** không?
- Mã chạy thực tế có **trùng với mã đã chứng minh** hoặc là kết quả của một quy trình dịch đáng tin không?
- Các thư viện, trình biên dịch, môi trường chạy và thành phần ngoài mô hình có giả định nào?
- Phép toán thực có phải số nguyên lý tưởng, số dấu phẩy động hay bit-vector có tràn số?

Đây thường được gọi là vấn đề **khoảng cách giữa mô hình và hiện thực (model–implementation gap)**. Một bằng chứng đúng không sửa được một đặc tả bị viết sai.

## 18. Chương trình đồng thời: bằng chứng phụ thuộc lịch chạy

Một hàm tuần tự có thể vượt mọi unit test nhưng vẫn sai khi hai yêu cầu chạy song song.

Giả sử biến `count` dùng chung và mỗi yêu cầu tăng nó một lần:

~~~text
Ban đầu count = 0

Luồng A đọc count -> 0
Luồng B đọc count -> 0
Luồng A ghi count = 1
Luồng B ghi count = 1

Hai lần tăng đã thực hiện, nhưng count chỉ bằng 1.
~~~

Nếu đặc tả yêu cầu `count` bằng tổng số lần tăng đã hoàn tất, đây là một **lost update**.

### 18.1. Kiểm thử đồng thời có giới hạn

Một test cho hai yêu cầu cùng chạy có thể phát hiện lỗi trên một lịch xen kẽ nhất định. Nhưng nhiều lần test “Pass” không chứng minh mọi lịch xen kẽ đều an toàn:

- Bộ lập lịch có thể gần như luôn chọn cùng một thứ tự.
- Lỗi chỉ xuất hiện khi tải cao hoặc trên kiến trúc CPU khác.
- Race condition có thể biến mất khi thêm log/debugger.

Để tăng cơ hội phát hiện, có thể dùng stress testing, công cụ phát hiện race, bộ lập lịch có kiểm soát hoặc mô hình hóa những lịch xen kẽ quan trọng.

### 18.2. Phân tích tĩnh và chứng minh đồng thời

Một bộ phân tích có thể tìm những đường truy cập cùng biến mà thiếu quan hệ đồng bộ; một hệ thống kiểu có thể yêu cầu dữ liệu chia sẻ phải có quyền sở hữu hoặc khóa phù hợp.

Chứng minh đồng thời có thể yêu cầu **bất biến tài nguyên**, quy tắc về **tính nguyên tử (atomicity)** hoặc một quan hệ tuyến tính hóa thao tác (**linearizability**). Những khái niệm này phức tạp hơn chứng minh tuần tự vì mọi bước trung gian có thể bị quan sát hoặc xen kẽ.

### 18.3. Giao dịch cơ sở dữ liệu: ranh giới được bảo đảm ở đâu?

Trong hệ thống học tập, hai tác vụ có thể đồng thời ghi tiến độ, cấp chứng chỉ hoặc điều chỉnh lượt thi. Việc duy trì bất biến như:

\[
Issued(s)\Rightarrow
CompletedRequired(s)\land PassedExam(s)
\]

cần xem xét **tất cả đường cập nhật**, mức cô lập và những trạng thái được phép quan sát.

Một giao dịch nguyên tử có thể bảo đảm một nhóm cập nhật cục bộ **cùng thành công hoặc cùng bị hủy**, nhưng các lỗi nghiệp vụ, điều kiện tranh chấp hoặc việc cập nhật nhiều dịch vụ vẫn cần thiết kế riêng.

Kiểm thử tích hợp kiểm chứng một số tình huống thật; phân tích tĩnh kiểm tra một số luồng mã; mô hình hóa/chứng minh giúp phát biểu các bất biến cần duy trì qua mọi chuyển trạng thái **trong phạm vi đã mô hình hóa**.

## 19. Bảo mật: kiểm thử, phân tích taint và chứng minh kiểm soát quyền

Bảo mật là ví dụ rõ cho việc mỗi bằng chứng có một phạm vi.

### 19.1. Kiểm thử an toàn của một API

Yêu cầu: người học chỉ xem được điểm của chính mình.

Kiểm thử có thể thử:

- Tài khoản A xem điểm của A: thành công.
- Tài khoản A truy cập mã bài nộp của B: bị từ chối.
- Người dùng chưa đăng nhập: bị từ chối.
- Đường dẫn API khác hoặc phiên bản cũ: vẫn thực thi quy tắc.
- Yêu cầu đồng thời hoặc cache: không lộ kết quả trái quyền.

Các ca này là bằng chứng hành vi cho **những ngữ cảnh được kiểm tra**, nhưng không tự bao phủ mọi đường truy cập.

### 19.2. Phân tích taint

Phân tích taint theo dõi dữ liệu từ **nguồn không tin cậy (source)** đến **điểm nhạy cảm (sink)**.

Ví dụ, tham số do người dùng nhập đi trực tiếp vào một câu truy vấn SQL được ghép chuỗi:

~~~python
# Minh họa kiểu thiết kế không an toàn; không dùng trong sản phẩm.
query = "SELECT * FROM students WHERE student_id = " + user_input
~~~

Một công cụ phân tích taint có thể cảnh báo luồng dữ liệu từ `user_input` tới câu lệnh SQL chưa được bảo vệ theo chính sách.

Thay vì ghép dữ liệu trực tiếp vào chuỗi lệnh, nên dùng **truy vấn có tham số** do thư viện DB hỗ trợ, kết hợp kiểm tra quyền truy cập và kiểu dữ liệu:

~~~python
# Cú pháp placeholder phụ thuộc driver cơ sở dữ liệu.
cursor.execute(
    "SELECT * FROM students WHERE student_id = ?",
    (student_id,),
)
~~~

Sử dụng tham số hóa giúp tách **dữ liệu** khỏi **cấu trúc câu lệnh** theo cách driver hỗ trợ, nhưng không tự chứng minh API có kiểm tra **quyền sở hữu bản ghi**. Một truy vấn được tham số hóa vẫn có thể trả về thông tin của người khác nếu điều kiện phân quyền sai.

### 19.3. Cần nhiều thuộc tính độc lập

Một hệ thống an toàn có thể cần chứng minh hoặc kiểm tra đồng thời:

- Không có injection trên những đường dữ liệu nhạy cảm.
- Mọi truy vấn cần quyền đều kiểm tra đúng chủ sở hữu.
- Không lộ dữ liệu trong log và cache.
- Xác thực và phân quyền được thực thi ở mọi điểm vào.
- Cấu hình môi trường không mở quyền sai.

**Một loại kiểm tra thành công không bao phủ những thuộc tính khác.**

## 20. Bảng so sánh sâu: bằng chứng, giới hạn và cách diễn giải

| Câu hỏi | Kiểm thử động | Chứng minh hình thức | Phân tích tĩnh |
| --- | --- | --- | --- |
| Có phải thực thi mã? | Có, trên các ca thử | Không nhất thiết | Thông thường không chạy với các ca đầu vào thực |
| Có thể tìm một lỗi cụ thể? | Có, qua test thất bại | Có thể qua phản ví dụ hoặc lỗi nghĩa vụ chứng minh | Có thể, qua phân tích đường đi và cảnh báo |
| Có thể xác nhận mọi đầu vào? | Có nếu duyệt hết một miền hữu hạn với oracle đáng tin; thường không | Có, trong mô hình/đặc tả và giả định đã chứng minh | Có thể cho **một số thuộc tính**, nếu công cụ sound và đủ mạnh |
| Phụ thuộc đặc tả? | Có, qua test oracle | Rất trực tiếp, là mệnh đề cần chứng minh | Tùy loại phân tích; nhiều công cụ cần quy tắc hoặc đặc tả |
| Có thể bỏ sót lỗi? | Có, do thiếu ca thử hoặc oracle | Chứng minh có thể không bao phủ loại lỗi, giả định hoặc mã triển khai | Có thể, tùy mục tiêu và bảo đảm của công cụ |
| Có thể báo lỗi giả? | Một test oracle sai có thể gây thất bại không có lỗi thật | Phản ví dụ từ mô hình trừu tượng có thể giả đối với thực thi | Có, đặc biệt khi xấp xỉ bảo thủ |
| Chi phí nổi bật | Tạo và chạy test, dữ liệu, môi trường | Xây đặc tả, bất biến, nghĩa vụ chứng minh | Phân tích luồng, độ chính xác, chạy solver |
| Phù hợp nhất cho | Hành vi thực tế và hồi quy | Thuộc tính đòi bảo đảm tổng quát | Phát hiện sớm lỗi có mẫu hoặc bảo đảm tính chất cụ thể |

Bảng này không phải thứ hạng “phương pháp nào tốt nhất”. **Phương pháp phù hợp phụ thuộc loại rủi ro và điều cần chứng minh.**

### 20.1. Ba câu kết luận có mức độ mạnh khác nhau

**Kết luận dựa trên test:**

> “Phiên bản 1.2 đã vượt 2.000 ca kiểm thử trên Python 3.x trong môi trường thử nghiệm; không ghi nhận lỗi theo các oracle đã cài đặt.”

**Kết luận dựa trên chứng minh:**

> “Với tiền điều kiện danh sách hữu hạn đã sắp xếp không giảm, thuật toán lower bound trả vị trí đầu tiên có giá trị ≥`x` và kết thúc theo mô hình số nguyên Python được giả định.”

**Kết luận dựa trên phân tích tĩnh:**

> “Bộ phân tích phiên bản X không phát hiện truy cập ngoài biên trong những đường mã được mô hình hóa” hoặc “đã chứng minh không truy cập ngoài biên trong phạm vi kiểm tra”, **tùy chính xác bảo đảm của công cụ**.

Cả ba đều có ích, nhưng **không được thay bằng câu chung “hệ thống đã được chứng minh an toàn 100%”**.

## 21. Kết hợp bằng chứng trong một quy trình phát triển thực tế

Một quy trình hiệu quả không chọn duy nhất “test”, “proof” hay “static analysis”. Nó chọn **bộ kỹ thuật bổ sung nhau** theo độ quan trọng của tính chất.

### 21.1. Bắt đầu bằng rủi ro và đặc tả

Giả sử xây một dịch vụ cấp chứng chỉ. Đầu tiên xác định:

- **Thuộc tính chức năng:** chứng chỉ chỉ được cấp khi hoàn tất các bài bắt buộc và đạt kỳ thi.
- **Thuộc tính dữ liệu:** một lượt cấp chứng chỉ được ghi nhận nhất quán, không ghi trùng khi yêu cầu được gửi lại.
- **Thuộc tính quyền:** người học không thể tự cấp chứng chỉ cho tài khoản khác.
- **Thuộc tính vận hành:** API trả trạng thái rõ ràng nếu gặp lỗi kết nối, tranh chấp hoặc timeout.

Mỗi yêu cầu có **phạm vi chứng cứ riêng**. Chẳng hạn, chứng minh hàm `eligible(student)` trả về đúng Boolean không chứng minh giao dịch ghi chứng chỉ tránh được hai yêu cầu đồng thời.

### 21.2. Xây một ma trận bằng chứng

| Yêu cầu | Kiểm thử phù hợp | Chứng minh/lập luận | Phân tích tĩnh phù hợp |
| --- | --- | --- | --- |
| Điểm phải từ 0 đến 10 | Biên −1, 0, 10, 11; sai kiểu | Hợp đồng `0≤score≤10` | Kiểm tra kiểu, phân tích khoảng trong các đường xử lý |
| Trả đúng lower bound | Ca rỗng, trùng, không tìm thấy; oracle tuyến tính | Bất biến phân hoạch, biến thiên `hi−lo` | Kiểm tra kiểu/chỉ số; nghĩa vụ điều kiện sau nếu có đặc tả |
| Không cấp chứng chỉ sai | Test kịch bản chưa hoàn tất bài, chưa đạt thi | Bất biến trạng thái `Issued⇒Eligible` | Phân tích luồng cấp chứng chỉ, đường gọi thiếu kiểm tra |
| Không nhân đôi giao dịch | Test yêu cầu lặp lại và đồng thời | Lập luận về giao dịch, idempotency, ràng buộc dữ liệu | Phân tích vùng dùng chung, đường cập nhật không nhất quán |
| Không lộ điểm người khác | API test với hai tài khoản khác nhau | Bất biến phân quyền trên các đường truy cập | Taint/path analysis nếu hỗ trợ; kiểm tra cách dùng API |
| Đáp ứng tải dự kiến | Load test, profile, theo dõi độ trễ | Phân tích độ phức tạp và giới hạn tài nguyên | Tìm vòng lặp đáng ngờ, rò rỉ tài nguyên ở một số đường |

Không có một hàng kiểm thử “Pass” nào mặc nhiên chứng minh tất cả các hàng còn lại.

### 21.3. Một chu trình làm việc có thể áp dụng

1. **Viết yêu cầu và điều kiện trước/sau** đủ cụ thể để biết kết quả đúng là gì.
2. **Chọn ví dụ biên, ví dụ lỗi và thuộc tính** để hình thành bộ test.
3. **Thiết kế thuật toán** với bất biến hoặc lập luận đúng đắn; nếu là thành phần rủi ro cao, xem xét bằng chứng hình thức sâu hơn.
4. **Tổ chức phân tích tĩnh sớm**, bắt lỗi kiểu, luồng dữ liệu, nguồn không tin cậy và các điều kiện có thể chứng minh.
5. **Viết unit test** cho những quy tắc nghiệp vụ và thuật toán độc lập.
6. **Viết integration test** cho cơ sở dữ liệu, API, hàng đợi và những đường lỗi thực tế.
7. **Dùng property-based/fuzzing** khi miền dữ liệu đa dạng hoặc có parser, định dạng đầu vào phức tạp.
8. **Đối chiếu công cụ với đặc tả**, sửa lỗi thật và kiểm tra cảnh báo giả; không vô hiệu hóa cảnh báo chỉ để báo cáo đẹp.
9. **Chạy hồi quy khi mã đổi**; theo dõi phiên bản mã, môi trường và giả định.
10. **Ghi rõ giới hạn của bằng chứng** trong tài liệu giao hàng và giám sát khi hệ thống đã triển khai.

### 21.4. Đưa vào CI nhưng không nhầm tự động hóa với bảo đảm tuyệt đối

Một pipeline tích hợp liên tục (CI) có thể:

~~~text
Thay đổi mã / Pull Request
          |
          v
Kiểm tra cú pháp, định dạng, kiểu
          |
          v
Static analysis theo bộ quy tắc đã chọn
          |
          v
Unit tests + property tests
          |
          v
Integration tests với DB/API giả lập hoặc thử nghiệm
          |
          v
Kiểm tra bảo mật, hiệu năng chọn lọc
          |
          v
Báo cáo kết quả, quyết định phát hành
~~~

CI giúp **chạy lặp lại cùng quy trình**, phát hiện hồi quy sớm và lưu vết, nhưng không tự biến những bước kiểm tra có phạm vi hữu hạn thành một chứng minh tổng quát.

## 22. Quản lý chất lượng bằng chứng: những câu hỏi cần lưu trong báo cáo

Một kết quả `PASS` chỉ hữu ích nếu người đọc biết **PASS nghĩa là gì**.

Với kiểm thử, nên lưu:

- Phiên bản/commit của mã.
- Danh sách test và phiên bản oracle hoặc tiêu chuẩn mong đợi.
- Dữ liệu sinh, seed ngẫu nhiên nếu có.
- Phiên bản runtime, cấu hình, hệ điều hành và các phụ thuộc quan trọng.
- Số ca đã chạy, số thất bại và những ca bị bỏ qua.
- Điều kiện môi trường đối với test cần mạng, cơ sở dữ liệu, thời gian hoặc tác vụ nền.

Với phân tích tĩnh, nên lưu:

- Tên và phiên bản công cụ.
- Cấu hình quy tắc, phạm vi tệp đã quét.
- Những giả định, thư viện tóm tắt và cấu hình ngôn ngữ.
- Cảnh báo đã xử lý, bị bỏ qua và lý do.
- Ý nghĩa chính xác của kết luận như `SAFE`, `UNKNOWN`, `NOT_CHECKED`.

Với chứng minh hình thức, nên lưu:

- Phát biểu định lý, điều kiện trước/sau và môi trường mô hình.
- Giả định về kiểu số, thời gian, bộ nhớ, song song và thành phần bên ngoài.
- Những định lý hoặc thư viện được tin cậy.
- Liên hệ giữa mã được chứng minh và bản triển khai.
- Nghĩa vụ chưa chứng minh, nếu có.

### 22.1. Hệ thống sống thay đổi sau khi kiểm tra

Đặc tả, mã, thư viện, trình biên dịch, cấu hình cơ sở dữ liệu và môi trường chạy có thể thay đổi. Một chứng minh, báo cáo phân tích tĩnh hay bộ test chạy hôm qua không nhất thiết bao trùm phiên bản đã triển khai hôm nay.

Khi có thay đổi, hãy xem **giả định nào bị ảnh hưởng** và chạy lại những bằng chứng tương ứng. Việc lưu vết đầu vào và phiên bản là điều kiện để **tái lập kết quả**.

## 23. Bài tập vận dụng có đáp án và giải thích

### Bài 1. Một triệu test đều Pass

**Đề:** Một hàm tính tổng trên danh sách số nguyên chạy đúng một triệu test ngẫu nhiên. Có thể khẳng định hàm đúng với mọi danh sách số nguyên không?

**Đáp án:** Không. Số danh sách có thể có độ dài bất kỳ là vô hạn; một triệu lần chạy chỉ kiểm tra các đầu vào và trạng thái thực thi đã quan sát. Kết quả là **bằng chứng thực nghiệm mạnh hơn vài ca thử**, nhưng chưa chứng minh phổ quát. Có thể dùng bất biến tổng tiền tố để chứng minh trong mô hình phù hợp.

### Bài 2. 100% line coverage

**Đề:** Unit test cho hàm `a/b` chạy qua toàn bộ dòng mã nhưng chỉ dùng `b=2`. Báo cáo 100% line coverage nói lên điều gì?

**Đáp án:** Các dòng mã đã được thực thi trong ca thử, không chứng minh hành vi đúng khi `b=0` hay các giá trị khác. Cần xem đặc tả xử lý chia cho 0 và bổ sung test phù hợp.

### Bài 3. Bất biến và điều kiện kết thúc

**Đề:** Với vòng:

~~~python
i = 0
while i < len(a):
    i += 1
~~~

Hãy đề xuất bất biến và đại lượng chứng minh dừng.

**Đáp án:** Bất biến `0≤i≤len(a)`, giả sử danh sách không bị thay đổi độ dài. Biến thiên `V=len(a)−i` là số nguyên không âm ở đầu vòng, giảm một đơn vị sau mỗi bước. Khi dừng, `i=len(a)`.

Bất biến này chứng minh **ranh giới chỉ số** và cùng biến thiên chứng minh dừng; nó không tự chứng minh bất kỳ kết quả tổng hợp nào nếu vòng lặp còn thực hiện tính toán khác.

### Bài 4. Kết luận từ lỗi lower bound

**Đề:** Một mutation thay `hi=mid` bằng `hi=mid−1`. Test với `[1,3]`, `x=3` thất bại. Kết luận nào được phép?

**Đáp án:** Có một **phản ví dụ cụ thể** cho tính đúng tổng quát của bản mutation. Cũng có thể kiểm tra việc mất bất biến “mọi vị trí từ `hi` trở đi ≥`x`”. Không thể từ thất bại này kết luận rằng **mọi chương trình có kiểu đúng đều sai** hoặc bộ kiểm tra kiểu phải phát hiện lỗi.

### Bài 5. Static analyzer báo possible error

**Đề:** Một static analyzer sound cho việc xác nhận không truy cập ngoài biên báo `POSSIBLE_ERROR`. Có thể kết luận chắc chắn có lỗi thật không?

**Đáp án:** Chưa. Kết quả có thể là **cảnh báo giả** do mô hình trừu tượng bao trên các trạng thái thực và mất quan hệ giữa biến. Cần xem đường dẫn báo lỗi, thử tái hiện hoặc bổ sung chứng minh/đặc tả. Nếu công cụ báo `SAFE` với các giả định đã bảo đảm, kết luận an toàn mới có ý nghĩa mạnh hơn.

### Bài 6. SMT trả UNKNOWN

**Đề:** Một công cụ dùng SMT không chứng minh được một nghĩa vụ và trả `UNKNOWN`. Mệnh đề cần chứng minh có sai không?

**Đáp án:** Không thể suy ra. `UNKNOWN` chỉ có nghĩa bộ giải chưa xác định được kết quả trong phạm vi hỗ trợ/tài nguyên/cấu hình đã dùng. Muốn bác bỏ phải có một mô hình phản ví dụ hợp lệ hoặc một lập luận khác.

### Bài 7. Model checker không tìm lỗi trong 20 bước

**Đề:** Bounded model checker không tìm thấy phản ví dụ với độ dài tối đa 20 bước. Có thể nói hệ thống không bao giờ có trạng thái lỗi?

**Đáp án:** Chưa. Kết quả chỉ loại trừ phản ví dụ trong **giới hạn 20 bước** của mô hình. Có thể có lỗi ở bước 21 hoặc muộn hơn. Chỉ khi có chứng minh giới hạn 20 đã bao phủ đủ mọi hành vi cần xét mới được suy ra tính chất toàn phần.

### Bài 8. Đã chứng minh hàm nhưng ứng dụng vẫn sai

**Đề:** Một hàm tìm kiếm nhị phân được chứng minh đúng khi mảng đã sắp xếp, nhưng dịch vụ thường gọi nó với mảng chưa sắp xếp. Điều gì sai?

**Đáp án:** **Điều kiện trước không được đáp ứng.** Chứng minh vẫn có thể đúng trong mô hình của nó, nhưng không áp dụng cho những lời gọi vi phạm điều kiện trước. Phải bảo đảm dữ liệu được sắp xếp hoặc dùng thuật toán khác phù hợp.

### Bài 9. Hai luồng cập nhật biến đếm

**Đề:** Một hàm `count += 1` chạy đúng trong unit test tuần tự. Khi hai luồng chạy, cuối cùng mất một lần tăng. Bằng chứng nào còn thiếu?

**Đáp án:** Chưa có bằng chứng cho **tất cả lịch xen kẽ đồng thời**. Cần ràng buộc đồng bộ, phép toán nguyên tử hoặc mô hình hóa truy cập chia sẻ; bổ sung test đồng thời và công cụ phân tích nếu phù hợp.

### Bài 10. Truy vấn SQL tham số hóa

**Đề:** Đã thay ghép chuỗi SQL bằng câu lệnh có tham số. Có thể kết luận API không lộ dữ liệu tài khoản khác không?

**Đáp án:** Không. Tham số hóa xử lý một loại rủi ro injection, nhưng **phân quyền bản ghi** là thuộc tính khác. Cần xác thực người dùng và kiểm tra đúng quyền trên mọi đường truy cập.

### Bài 11. Ba trạng thái của bộ kiểm chứng

**Đề:** Với một thuộc tính an toàn, công cụ trả `SAFE`, `BUG` hoặc `UNKNOWN`. Vì sao `UNKNOWN` không nên tự đổi thành `BUG` để hệ thống “an toàn hơn”?

**Đáp án:** `UNKNOWN` có nghĩa **chưa đủ bằng chứng**. Khi cần ưu tiên an toàn, quy trình phát hành có thể **chặn deploy** nếu còn UNKNOWN, nhưng không nên báo sai rằng đã tìm thấy lỗi thật. Phân biệt **chính sách quyết định phát hành** với **kết luận khoa học về chương trình**.

### Bài 12. Test đầy đủ một hàm có ba bit đầu vào

**Đề:** Một hàm thuần xác định nhận đúng ba bit, không đọc thời gian, tệp, mạng hay trạng thái toàn cục. Nếu đã thử cả tám giá trị và so với một bảng chân lý đúng, có thể kết luận gì?

**Đáp án:** Với giả định hàm thuần, xác định, môi trường nhất quán và bảng chân lý đúng, việc thử cả `2^3=8` đầu vào là **kiểm chứng đầy đủ trên miền hữu hạn ấy**. Kết luận không tự mở rộng sang kiểu dữ liệu, phiên bản hoặc trạng thái ẩn chưa được xét.

## 24. Checklist lựa chọn và diễn giải bằng chứng

Khi sắp công bố “chương trình đúng”, hãy tự hỏi:

1. **Đúng cái gì?** Kết quả, bất biến, bảo mật, tính kết thúc, hiệu năng hay trạng thái dữ liệu?
2. **Đúng trong miền đầu vào nào?** Rỗng, dữ liệu lỗi, giá trị biên, trường hợp đồng thời có nằm trong miền không?
3. **Đặc tả có nói rõ mọi giả định không?**
4. **Test oracle dựa trên nguồn nào?** Có độc lập với code cần kiểm tra không?
5. **Coverage đo dòng/nhánh nào?** Có hiểu rằng coverage không đo tính đúng không?
6. **Kiểm thử thuộc tính có xét cả điều kiện cần và đủ không?**
7. **Các test thất bại cho biết phản ví dụ nào?** Có tái lập được không?
8. **Bất biến có đúng ban đầu, được duy trì và suy ra hậu điều kiện không?**
9. **Đã chứng minh kết thúc hay mới chỉ chứng minh đúng đắn từng phần?**
10. **Bộ phân tích tĩnh có bảo đảm soundness cho thuộc tính đang xét không?**
11. **Cảnh báo là lỗi thật, cảnh báo khả dĩ hay trạng thái chưa biết?**
12. **Model checker có giới hạn số bước/trạng thái không?**
13. **Mã đã chứng minh có trùng phiên bản đang triển khai không?**
14. **Số nguyên, số thực, tràn số, ngoại lệ, song song và dữ liệu ngoài được mô hình hóa ra sao?**
15. **Tôi có đang dùng một kết quả yếu để tuyên bố một kết quả mạnh hơn không?**

Một tuyên bố đáng tin cậy có dạng:

> “Với [miền đầu vào], [phiên bản mã] và [giả định/mô hình], [phương pháp] đã xác nhận [thuộc tính cụ thể], còn [những phần khác] chưa được bao phủ.”

Cách diễn đạt đó không làm giảm giá trị của bằng chứng; nó giúp người khác **sử dụng bằng chứng đúng phạm vi**.

## 25. Tổng kết: ba phương pháp tạo ba lớp tin cậy bổ sung

**Kiểm thử** cho thấy chương trình **đã hoạt động ra sao** trên những đầu vào và trạng thái cụ thể. Một test thất bại có thể là phản ví dụ rất mạnh; một tập test thành công lớn vẫn cần được diễn giải theo phạm vi đã chạy.

**Chứng minh** cho thấy **vì sao một tính chất đúng** với toàn bộ miền đầu vào theo một đặc tả và mô hình rõ ràng. Bất biến, quy tắc suy diễn và chứng minh kết thúc có thể mang lại bảo đảm mạnh, nhưng chỉ khi giả định và liên hệ với mã triển khai được tôn trọng.

**Phân tích tĩnh** giúp suy luận hoặc phát hiện khả năng lỗi mà không cần chạy chương trình trên từng đầu vào. Nó có thể chứng minh một số thuộc tính, phát hiện nhiều dạng lỗi sớm, nhưng kết quả phụ thuộc phạm vi, độ chính xác và bảo đảm của công cụ; `UNKNOWN` không phải `SAFE` hay `BUG`.

Trong thực hành khoa học máy tính, **độ đúng không đến từ tên của công cụ**, mà đến từ một chuỗi suy luận rõ: *đặc tả đúng → giả định được đáp ứng → bằng chứng phù hợp → kết luận không vượt quá bằng chứng*. Kết hợp kiểm thử, chứng minh và phân tích tĩnh giúp người phát triển hiểu sâu thuật toán, bảo vệ các bất biến dữ liệu, phát hiện hồi quy và xây dựng hệ thống đáng tin cậy hơn.


