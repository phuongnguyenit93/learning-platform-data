# Hàm biến thiên và chứng minh vòng lặp dừng

Một vòng lặp có thể thực hiện đúng thao tác ở mỗi lượt nhưng vẫn không bao giờ hoàn thành. Chẳng hạn, chương trình liên tục giảm một biến trong khi điều kiện lặp yêu cầu biến đó nhỏ hơn một giới hạn có thể chạy mãi. Vì vậy, chứng minh một thuật toán đúng cần có hai phần: chứng minh kết quả thỏa đặc tả khi thuật toán kết thúc và chứng minh thuật toán thực sự kết thúc trên mọi đầu vào hợp lệ.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng các công cụ toán học và thực nghiệm. Bất biến vòng lặp giúp lập luận về tính đúng; **hàm biến thiên** giúp lập luận về tính kết thúc. Hai công cụ thường được dùng cùng nhau để chứng minh tính đúng toàn phần của một vòng lặp.

Sau bài học này, bạn có thể:

- Giải thích vì sao việc biến điều kiện lặp cuối cùng trở thành sai cần được chứng minh.
- Xây dựng hàm biến thiên có giá trị trong một tập hợp có thứ tự tốt.
- Chứng minh hàm biến thiên giảm nghiêm ngặt sau mỗi lượt lặp và không thể giảm vô hạn.
- Dùng hàm biến thiên để chứng minh các vòng lặp đếm, tìm kiếm, thuật toán Euclid và vòng lặp lồng nhau kết thúc.
- Nhận biết các lập luận kết thúc sai do bỏ sót nhánh, dùng đại lượng không bị chặn dưới hoặc bỏ qua khả năng thân vòng lặp không kết thúc.
- Phân biệt chứng minh kết thúc với phân tích số lượt lặp và độ phức tạp thời gian.

## 1. Vì sao phải chứng minh vòng lặp dừng?

Một vòng lặp thường có dạng:

    while condition(state):
        body(state)

Trong đó state là trạng thái của chương trình tại thời điểm kiểm tra điều kiện. Nếu điều kiện sai ngay từ đầu, thân vòng lặp không chạy và vòng lặp kết thúc sau 0 lượt. Nếu điều kiện đúng, thân vòng lặp được thực hiện rồi chương trình quay lại kiểm tra điều kiện.

Để chứng minh vòng lặp kết thúc, ta phải loại trừ khả năng quá trình này lặp lại vô hạn. Việc một biến thay đổi sau mỗi lượt chưa đủ. Biến có thể tăng mãi, giảm mãi, dao động giữa hai giá trị hoặc thay đổi theo cách không làm vòng lặp tiến gần trạng thái dừng.

Ví dụ:

    i = 0
    while i < n:
        i = i - 1

Nếu n lớn hơn 0, điều kiện ban đầu đúng. Sau mỗi lượt, i giảm nên i vẫn nhỏ hơn n. Vòng lặp không kết thúc. Nhận xét “i luôn thay đổi” không giúp chứng minh kết thúc; ta cần một đại lượng có hướng tiến triển được kiểm soát.

### 1.1. Kết thúc khác với kết quả đúng

Xét hai thuộc tính:

- **Tính kết thúc:** thuật toán hoàn thành sau hữu hạn bước.
- **Tính đúng từng phần:** nếu thuật toán kết thúc trên đầu vào thỏa điều kiện trước, kết quả khi kết thúc thỏa điều kiện sau.

Một thuật toán có thể có tính đúng từng phần nhưng không kết thúc. Chẳng hạn, một vòng lặp không bao giờ trả về kết quả không tạo ra đầu ra sai, nhưng cũng không hoàn thành nhiệm vụ.

**Tính đúng toàn phần** kết hợp hai thuộc tính: thuật toán kết thúc trên mọi đầu vào hợp lệ và kết quả trả về thỏa đặc tả. Khi chứng minh một chương trình có vòng lặp, ta thường cần chứng minh cả bất biến vòng lặp lẫn hàm biến thiên.

### 1.2. Điều kiện trước và miền đầu vào

Một chứng minh kết thúc luôn gắn với điều kiện trước. Ví dụ, vòng lặp đếm từ 0 đến n có thể kết thúc khi n là số nguyên hữu hạn, nhưng một chương trình cài đặt bằng kiểu số nguyên hữu hạn còn phải xử lý giới hạn biểu diễn và tràn số.

Hãy ghi rõ:

- Kiểu và miền giá trị của biến điều khiển.
- Điều kiện ban đầu.
- Điều kiện lặp.
- Những cập nhật có thể xảy ra trong mỗi lượt.
- Những giả định về dữ liệu hoặc môi trường mà vòng lặp phụ thuộc.

Nếu đầu vào nằm ngoài miền đã công bố, kết luận kết thúc có thể không còn đúng.

## 2. Hàm biến thiên là gì?

**Hàm biến thiên** (*loop variant*, còn gọi là hàm xếp hạng trong một số tài liệu) là một hàm gán cho trạng thái vòng lặp một giá trị thuộc một tập hợp có thứ tự tốt. Ta chọn hàm sao cho mỗi lần vòng lặp tiếp tục, giá trị đó giảm nghiêm ngặt.

Với các vòng lặp thông thường, tập giá trị hay dùng nhất là số tự nhiên:

    V(state) thuộc {0, 1, 2, 3, ...}

Một hàm biến thiên hữu ích cần đáp ứng ba yêu cầu:

1. **Xác định được:** tại mỗi trạng thái có thể đến ở đầu một lượt lặp, ta tính được giá trị V.
2. **Bị chặn dưới theo một thứ tự tốt:** giá trị không thể giảm mãi mà vẫn còn một giá trị hợp lệ. Với số tự nhiên, cận dưới thường là 0.
3. **Giảm nghiêm ngặt khi vòng lặp tiếp tục:** nếu thân vòng lặp hoàn tất và chương trình quay lại kiểm tra điều kiện, giá trị mới phải nhỏ hơn giá trị trước đó.

Nếu V là số tự nhiên và giảm ít nhất 1 sau mỗi lượt, vòng lặp không thể có vô hạn lượt. Sau không quá V ban đầu lượt giảm, không thể còn một lượt tiếp tục mà vẫn giữ V trong số tự nhiên.

### 2.1. Vì sao phải dùng một tập hợp có thứ tự tốt?

Tập hợp có thứ tự tốt là tập hợp được sắp thứ tự sao cho mọi tập con không rỗng đều có phần tử nhỏ nhất. Tính chất quan trọng ở đây là không tồn tại một dãy vô hạn giảm nghiêm ngặt trong tập hợp đó.

Các số tự nhiên với thứ tự thông thường có tính chất này:

    8 > 7 > 6 > 5 > 4 > 3 > 2 > 1 > 0

Không thể tiếp tục tạo ra một dãy số tự nhiên giảm nghiêm ngặt vô hạn.

Ngược lại, chỉ yêu cầu một đại lượng giảm nhưng không chọn miền giá trị phù hợp có thể không đủ. Trong các số thực dương, ta có dãy:

    1 > 1/2 > 1/4 > 1/8 > 1/16 > ...

Dãy này giảm nghiêm ngặt vô hạn mà không chạm 0. Vì vậy, chứng minh “mỗi lượt giá trị thực giảm” không tự nó chứng minh vòng lặp kết thúc. Ta cần miền giá trị có tính chất không có chuỗi giảm vô hạn, hoặc cần bổ sung một lập luận khác đủ mạnh.

### 2.2. Mệnh đề kết thúc cơ bản

Xét một vòng lặp với các trạng thái tại đầu mỗi lượt. Giả sử:

- Hàm V được xác định trên mọi trạng thái đầu lượt có thể đạt tới.
- V nhận giá trị trong tập số tự nhiên.
- Mỗi lượt lặp mà thân vòng lặp hoàn tất và quay lại đầu vòng lặp đều làm V giảm nghiêm ngặt.
- Mỗi lần thực hiện thân vòng lặp đều tự hoàn thành sau hữu hạn bước.

Khi đó vòng lặp kết thúc.

**Lập luận:** Giả sử ngược lại vòng lặp chạy vô hạn. Khi đó ta có một trạng thái đầu lượt cho mỗi lượt, và các giá trị V tạo thành một dãy số tự nhiên giảm nghiêm ngặt vô hạn. Nhưng không tồn tại dãy như vậy trong số tự nhiên. Đây là mâu thuẫn, nên vòng lặp phải kết thúc.

Điều kiện về thời gian hoàn thành của thân vòng lặp rất quan trọng. Hàm biến thiên chỉ kiểm soát việc chuyển từ đầu lượt này sang đầu lượt tiếp theo. Nếu bản thân một lượt bị treo trong một lời gọi hàm hoặc một vòng lặp con không kết thúc, chương trình vẫn có thể không hoàn thành.

### 2.3. Cách chọn hàm biến thiên

Hãy chọn đại lượng đo phần công việc còn lại, thay vì chỉ chọn một biến đang thay đổi. Một số lựa chọn thường gặp:

| Dạng bài toán | Hàm biến thiên có thể dùng |
|---|---|
| Đếm đến một giới hạn n | Số bước còn lại, chẳng hạn n - i |
| Thu hẹp một đoạn tìm kiếm | Độ dài đoạn, chẳng hạn right - left |
| Chia đôi kích thước bài toán | Kích thước hiện tại n |
| Thuật toán Euclid | Số dư hoặc số chia hiện tại |
| Duyệt một tập hữu hạn | Số phần tử chưa xử lý |
| Vòng lặp có nhiều giai đoạn | Bộ các số tự nhiên theo thứ tự từ điển |

Không có quy tắc bắt buộc rằng hàm biến thiên phải là biến điều khiển của vòng lặp. Nó có thể là biểu thức kết hợp nhiều biến, độ dài một đoạn, số phần tử còn lại hoặc một đại lượng toán học khác.

## 3. Quy trình chứng minh vòng lặp kết thúc

Một chứng minh rõ ràng có thể được xây dựng theo các bước sau.

### Bước 1: Xác định điểm kiểm tra vòng lặp

Xác định trạng thái tại thời điểm điều kiện lặp được kiểm tra. Hàm biến thiên phải được tính nhất quán tại các điểm này. Nếu chương trình có lệnh continue, điểm quay lại điều kiện vẫn là cuối lượt đối với chứng minh.

### Bước 2: Chọn đại lượng đo tiến độ

Hãy hỏi: nếu vòng lặp chạy thêm một lượt, phần công việc còn lại giảm đi theo cách nào? Ví dụ, một đoạn tìm kiếm ngắn hơn, một bộ đếm tiến gần giới hạn, hoặc một tập các phần tử chưa xử lý nhỏ đi.

### Bước 3: Chứng minh miền giá trị và cận dưới

Nêu rõ V thuộc tập nào. Nếu dùng số tự nhiên, chứng minh V luôn là số nguyên không âm tại mọi trạng thái đầu lượt có thể đạt tới.

Không chỉ kiểm tra giá trị ban đầu. Cần chứng minh cập nhật của mọi nhánh không làm V trở thành số âm hoặc ra khỏi miền đã chọn.

### Bước 4: Chứng minh giảm nghiêm ngặt trên mọi nhánh tiếp tục

Phân tích từng nhánh có thể quay lại đầu vòng lặp. Với mỗi nhánh, chứng minh:

    V(state_after) < V(state_before)

Nếu một nhánh có thể lặp lại mà V không giảm, chứng minh chưa hoàn chỉnh. Một nhánh thoát bằng break, return hoặc kết thúc chương trình không cần quay lại đầu vòng lặp; tuy nhiên, bản thân đường thực thi đó cũng phải hoàn thành sau hữu hạn bước.

### Bước 5: Xác nhận thân vòng lặp tự kết thúc

Nếu thân vòng lặp gọi một thủ tục khác hoặc chứa vòng lặp lồng nhau, cần chứng minh các phần đó cũng kết thúc. Không thể suy ra thân vòng lặp hoàn thành chỉ từ việc hàm biến thiên của vòng lặp bên ngoài giảm.

### Bước 6: Kết luận bằng tính thứ tự tốt

Khi V là số tự nhiên và giảm nghiêm ngặt sau mỗi lượt tiếp tục, không thể có vô hạn lượt. Do đó vòng lặp kết thúc.

### Bước 7: Tách riêng chứng minh tính đúng

Sau khi chứng minh kết thúc, dùng bất biến vòng lặp hoặc lập luận khác để chứng minh kết quả thỏa đặc tả. Hàm biến thiên chứng minh chương trình dừng; nó không tự chứng minh chương trình trả kết quả đúng.

## 4. Ví dụ 1: Vòng lặp đếm đến giới hạn

Xét thuật toán:

    i = 0
    while i < n:
        process(i)
        i = i + 1

Giả sử n là số nguyên không âm hữu hạn, process(i) kết thúc sau hữu hạn bước với mọi i hợp lệ và không làm thay đổi các biến điều khiển i, n.

Chọn hàm biến thiên:

    V(i) = n - i

**Miền giá trị:** Khi điều kiện vòng lặp đúng, i < n nên n - i là số nguyên dương. Vì vậy V thuộc tập số tự nhiên.

**Mức giảm:** Sau mỗi lượt, i mới bằng i cũ + 1:

    V(i mới) = n - (i + 1)
             = n - i - 1
             = V(i cũ) - 1

V giảm đúng 1 sau mỗi lượt. V ban đầu bằng n và không âm khi điều kiện lặp đúng. Do đó vòng lặp có tối đa n lượt và kết thúc.

Nếu n bằng 0, điều kiện i < n sai ngay từ đầu. Vòng lặp kết thúc với 0 lượt; không cần thực hiện bước giảm nào.

**Điểm cần phân biệt:** Chứng minh trên cho biết vòng lặp kết thúc. Để chứng minh thuật toán xử lý đúng các chỉ số, ta còn cần lập luận rằng mỗi giá trị i trong khoảng từ 0 đến n - 1 được xử lý đúng một lần và không có giá trị ngoài khoảng đó được xử lý.

## 5. Ví dụ 2: Tìm kiếm nhị phân trên một đoạn thu hẹp

Xét phiên bản tìm vị trí đầu tiên có giá trị lớn hơn hoặc bằng x trong mảng A đã sắp xếp không giảm. Dùng đoạn nửa kín [lo, hi):

    lo = 0
    hi = n

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if A[mid] < x:
            lo = mid + 1
        else:
            hi = mid

Khi vòng lặp dừng, lo bằng hi. Nếu cần tìm x, ta kiểm tra thêm phần tử ở vị trí lo khi chỉ số này còn nằm trong mảng.

Chọn hàm biến thiên:

    V(lo, hi) = hi - lo

**Miền giá trị:** Ban đầu 0 ≤ lo ≤ hi ≤ n. Hai cập nhật đều giữ quan hệ này, nên V luôn là số nguyên không âm.

**Mức giảm:** Khi điều kiện lo < hi đúng, độ dài đoạn ít nhất là 1. Ta có:

    mid = lo + floor((hi - lo) / 2)

Do đó lo ≤ mid < hi.

Có hai trường hợp:

- Nếu A[mid] < x, cập nhật lo = mid + 1. Độ dài mới là hi - (mid + 1), nhỏ hơn hi - lo vì mid ≥ lo.
- Nếu A[mid] ≥ x, cập nhật hi = mid. Độ dài mới là mid - lo, nhỏ hơn hi - lo vì mid < hi.

Trong cả hai trường hợp, V giảm nghiêm ngặt và vẫn không âm. Vòng lặp kết thúc.

Ở đây, hàm biến thiên là độ dài vùng tìm kiếm, không phải giá trị của A[mid]. Giá trị phần tử có thể tăng hoặc giảm tùy dữ liệu; điều ta cần chứng minh là vùng tìm kiếm luôn nhỏ đi.

**Tính đúng cần chứng minh riêng:** Với mảng đã sắp xếp, có thể dùng bất biến: mọi chỉ số i < lo đều có A[i] < x, và mọi chỉ số i ≥ hi đều có A[i] ≥ x. Hai cập nhật duy trì bất biến này. Khi lo = hi, ta xác định được vị trí đầu tiên có thể chứa giá trị lớn hơn hoặc bằng x; nếu lo < n và A[lo] = x thì đó là vị trí xuất hiện đầu tiên, nếu không thì x không có trong mảng. Hàm biến thiên không chứng minh bất biến này; nó chỉ bảo đảm vòng lặp không chạy mãi.

## 6. Ví dụ 3: Thuật toán Euclid tìm ước chung lớn nhất

Thuật toán Euclid dùng phép chia có dư:

    while b != 0:
        r = a % b
        a = b
        b = r

Giả sử a và b là số nguyên không âm, và phép chia có dư được xác định với b dương. Nếu b bằng 0 ngay từ đầu, vòng lặp không chạy.

Khi điều kiện b khác 0 đúng, b là số nguyên dương. Chọn hàm biến thiên:

    V(a, b) = b

Theo tính chất phép chia có dư:

    0 <= a % b < b

Sau một lượt, giá trị b mới là r = a % b. Vì vậy:

    V(a mới, b mới) = r < b = V(a cũ, b cũ)

V là số nguyên không âm và giảm nghiêm ngặt ở mỗi lượt. Vòng lặp phải kết thúc khi b bằng 0.

Lưu ý rằng giá trị a mới có thể lớn hơn hoặc nhỏ hơn a cũ; điều đó không ảnh hưởng đến chứng minh. Ta chỉ cần một đại lượng đủ để chứng minh tiến trình không thể kéo dài vô hạn.

Chứng minh này chỉ thiết lập tính kết thúc. Để chứng minh thuật toán trả về ước chung lớn nhất, cần thêm tính chất gcd(a, b) = gcd(b, a mod b), tức mỗi bước giữ nguyên ước chung lớn nhất. Kết hợp bất biến đó với điều kiện dừng b = 0 mới cho kết quả cần thiết.

## 7. Vòng lặp lồng nhau và hàm biến thiên nhiều thành phần

Với vòng lặp lồng nhau, một lượt của vòng ngoài có thể thực hiện nhiều lượt của vòng trong. Ta cần chứng minh vòng trong kết thúc trước, rồi chứng minh vòng ngoài tiến triển.

Xét:

    i = 0
    while i < n:
        j = 0
        while j < m:
            process(i, j)
            j = j + 1
        i = i + 1

Giả sử n, m là số nguyên không âm hữu hạn và mỗi lần gọi process(i, j) kết thúc.

**Vòng trong:** Khi i cố định, chọn:

    V_inner(j) = m - j

Nếu j < m, V_inner là số nguyên dương. Mỗi lượt tăng j lên 1 nên V_inner giảm đúng 1. Vòng trong kết thúc sau tối đa m lượt.

**Vòng ngoài:** Sau khi vòng trong kết thúc, lệnh i = i + 1 được thực hiện. Chọn:

    V_outer(i) = n - i

Khi điều kiện i < n đúng, V_outer là số nguyên dương. Sau một lượt ngoài hoàn chỉnh, i tăng 1 nên V_outer giảm 1. Vì vòng trong đã được chứng minh kết thúc, mỗi lượt ngoài hoàn chỉnh cũng kết thúc. Vòng ngoài do đó kết thúc.

Nếu n và m đều dương, tổng số lần gọi process là n nhân m, nên số lượt thân trong là O(nm). Hàm biến thiên giúp chứng minh kết thúc; việc đếm số lần gọi giúp phân tích thời gian.

### 7.1. Khi một biến được đặt lại

Có những vòng lặp mà một biến giảm trong một giai đoạn rồi được đặt lại ở giai đoạn kế tiếp. Khi đó, chỉ nhìn biến thứ hai sẽ thấy nó tăng trở lại và không còn là hàm biến thiên cho toàn bộ tiến trình.

Ta có thể dùng một bộ gồm nhiều thành phần, sắp theo thứ tự từ điển. Ví dụ, xét trạng thái hai số nguyên không âm i, j:

    while i > 0 or j > 0:
        if j > 0:
            j = j - 1
        else:
            i = i - 1
            j = M

Giả sử M là hằng số nguyên không âm. Chọn bộ biến thiên:

    V(i, j) = (i, j)

So sánh hai bộ theo thứ tự từ điển: bộ thứ nhất nhỏ hơn nếu thành phần đầu nhỏ hơn; nếu thành phần đầu bằng nhau thì so sánh thành phần thứ hai.

- Nếu j > 0, i giữ nguyên và j giảm 1. Bộ biến thiên giảm.
- Nếu j = 0, điều kiện vòng lặp cho biết i > 0. Lệnh làm i giảm 1; j có thể tăng lên M, nhưng thành phần đầu đã giảm nên bộ mới nhỏ hơn theo thứ tự từ điển.

Cả hai thành phần đều thuộc số tự nhiên. Thứ tự từ điển trên một bộ hữu hạn các số tự nhiên là thứ tự tốt, nên không thể có chuỗi bộ giảm nghiêm ngặt vô hạn. Vòng lặp kết thúc.

Cách làm này hữu ích khi thuật toán có nhiều giai đoạn hoặc bộ đếm trong được khởi tạo lại. Thành phần ưu tiên cao hơn phải giảm khi chuyển sang giai đoạn sau; các thành phần phía sau được phép tăng khi thành phần ưu tiên cao hơn giảm.

## 8. Duyệt một cấu trúc hữu hạn

Một số vòng lặp không có biến đếm rõ ràng. Ta vẫn có thể chứng minh kết thúc bằng cách đo số đối tượng chưa xử lý.

Giả sử một thuật toán xử lý mỗi đỉnh trong tập đỉnh có thể đi tới từ đỉnh bắt đầu, và mỗi đỉnh chỉ được đưa vào hàng đợi một lần. Đặt:

    V = số đỉnh có thể đi tới nhưng chưa được xử lý

Tập đỉnh là hữu hạn. Mỗi lượt lấy một đỉnh mới ra xử lý, nên số đỉnh chưa xử lý giảm ít nhất 1. Việc thêm các đỉnh lân cận mới vào hàng đợi không làm tăng số đỉnh chưa xử lý trong toàn bộ tập đỉnh có thể đi tới; nó chỉ thay đổi thứ tự xử lý. Vì vậy, sau hữu hạn lượt, không còn đỉnh nào cần xử lý và hàng đợi rỗng.

Trong một cài đặt duyệt đồ thị, cần bảo đảm mỗi đỉnh chỉ được đưa vào hàng đợi một lần, thường bằng cách đánh dấu đã thăm ngay khi đưa vào hàng đợi. Nếu có thể đưa một đỉnh vào hàng đợi vô hạn lần hoặc dữ liệu có vô hạn đỉnh, lập luận trên không còn áp dụng trực tiếp.

Ví dụ này cho thấy hàm biến thiên không nhất thiết phải là một biến số trong mã nguồn. Nó có thể là kích thước của một tập hợp được định nghĩa từ trạng thái thuật toán.

## 9. Các lỗi thường gặp khi chứng minh kết thúc

### 9.1. Chỉ nói một biến thay đổi

Một biến có thể thay đổi nhưng không tiến gần điều kiện dừng. Nó có thể tăng không giới hạn hoặc dao động. Cần chứng minh một đại lượng cụ thể giảm nghiêm ngặt trong một miền giá trị phù hợp.

### 9.2. Không chứng minh cận dưới

Nếu V giảm nhưng không có cận dưới, ta chưa loại trừ được chuỗi giảm vô hạn. Chẳng hạn, các số nguyên âm có thể giảm mãi. Hãy chứng minh V luôn thuộc số tự nhiên hoặc một tập hợp có thứ tự tốt khác.

### 9.3. Chỉ kiểm tra một nhánh

Nếu thân vòng lặp có nhiều nhánh, phải kiểm tra tất cả nhánh có thể quay lại đầu vòng lặp. Một nhánh không làm V giảm có thể tạo ra chuỗi thực thi vô hạn dù các nhánh khác luôn tiến triển.

### 9.4. Quên trường hợp biên

Cần xét điều kiện lặp sai ngay từ đầu, giá trị nhỏ nhất của biến và trường hợp chỉ còn một đơn vị công việc. Với tìm kiếm nhị phân, đoạn có độ dài 1 là trường hợp dễ làm sai công thức giữa và gây lặp lại cùng trạng thái.

### 9.5. Bỏ qua vòng lặp con hoặc lời gọi hàm

Nếu thân vòng lặp chứa một vòng lặp con không kết thúc, hàm biến thiên của vòng ngoài không thể chứng minh toàn bộ chương trình kết thúc. Hãy chứng minh từng phần lồng nhau hoặc dùng một bộ biến thiên phản ánh toàn bộ trạng thái điều khiển.

### 9.6. Dùng đại lượng thực giảm dần mà không có cận rời rạc

Một đại lượng dương giảm dần không nhất thiết chạm 0 sau hữu hạn bước. Dãy 1, 1/2, 1/4, ... là phản ví dụ. Nếu dùng số thực, cần chứng minh thêm một bước giảm tối thiểu cố định, một số bước hữu hạn hoặc một cấu trúc thứ tự tốt phù hợp.

### 9.7. Bỏ qua tràn số và ngữ nghĩa máy

Lập luận toán học có thể giả định số nguyên không giới hạn, trong khi chương trình chạy trên kiểu số nguyên có độ rộng cố định. Phép cộng có thể tràn, phép trừ có thể quay vòng hoặc gây lỗi tùy ngôn ngữ. Khi đó, giá trị trong chương trình không còn tuân theo phép tính toán học đã dùng trong chứng minh.

Ví dụ, một bộ đếm giảm từ 0 trên kiểu số nguyên không dấu có thể quay về giá trị rất lớn thay vì trở thành số âm. Nếu vòng lặp dựa vào việc bộ đếm chạm 0, cần kiểm tra điều kiện trước khi giảm và chứng minh theo đúng ngữ nghĩa kiểu dữ liệu.

### 9.8. Nhầm kết thúc với hiệu quả

Hàm biến thiên giảm nghiêm ngặt chứng minh không có vô hạn lượt, nhưng chưa chắc cho một cận thời gian hữu ích. Một vòng lặp có thể giảm V từ một giá trị rất lớn từng đơn vị một; nó chắc chắn kết thúc nhưng vẫn có thể rất chậm.

## 10. Từ hàm biến thiên đến cận số lượt lặp

Hàm biến thiên có thể cung cấp một cận trên số lượt lặp nếu ta biết mức giảm tối thiểu.

Giả sử:

- V ban đầu bằng V₀, là số nguyên không âm.
- Mỗi lượt làm V giảm ít nhất 1.
- V không thể nhỏ hơn 0.

Khi đó số lượt lặp không vượt quá V₀. Đây là cận trên đơn giản cho số lượt, chưa nhất thiết là cận chặt cho thời gian chạy.

Nếu mỗi lượt thực hiện nhiều thao tác, cần nhân số lượt với chi phí mỗi lượt hoặc phân tích chi phí từng lượt. Nếu chi phí mỗi lượt phụ thuộc dữ liệu, không thể mặc định mỗi lượt là O(1).

### 10.1. Ví dụ giảm một nửa

Xét:

    while n > 0:
        n = n // 2

Với n là số nguyên không âm, chọn V(n) = n. Khi n > 0:

    0 <= floor(n / 2) < n

V giảm nghiêm ngặt nên vòng lặp kết thúc. Nhưng cận V₀ = n chỉ cho biết số lượt không vượt quá n, chưa phản ánh chính xác tốc độ giảm.

Vì mỗi lượt chia đôi n, sau k lượt giá trị không vượt quá n ban đầu chia cho 2 mũ k, lấy phần nguyên theo quy tắc phép chia. Số lượt cần thiết có bậc O(log n). Như vậy, một hàm biến thiên có thể chứng minh kết thúc, còn phân tích tốc độ giảm giúp suy ra cận số lượt tốt hơn.

### 10.2. Hàm biến thiên và độ phức tạp thời gian

Cần phân biệt ba mức lập luận:

1. **Kết thúc:** không có chuỗi thực thi vô hạn.
2. **Cận số lượt:** có giới hạn số lần thân vòng lặp được thực hiện.
3. **Cận thời gian:** có giới hạn tổng chi phí các thao tác trong những lượt đó.

Một chứng minh kết thúc định tính có thể chỉ cho biết vòng lặp hữu hạn mà không cho cận thực dụng. Để phân tích hiệu quả, ta cần định lượng giá trị ban đầu, mức giảm, chi phí mỗi lượt và các chi phí chuẩn bị hoặc I/O có liên quan.

## 11. Liên hệ với đệ quy

Ý tưởng hàm biến thiên cũng dùng để chứng minh thủ tục đệ quy kết thúc. Thay vì đo trạng thái ở đầu vòng lặp, ta đo kích thước bài toán trong mỗi lời gọi.

Ví dụ, thủ tục tính giai thừa theo n có trường hợp cơ sở n = 0 và lời gọi tiếp theo dùng n - 1. Với n là số nguyên không âm, chọn V(n) = n. Mỗi lời gọi đệ quy làm V giảm 1 và cuối cùng đạt 0.

Với thuật toán đệ quy trên cây, kích thước cây con có thể là hàm biến thiên. Với thuật toán chia để trị, kích thước từng bài toán con thường nhỏ hơn bài toán hiện tại; tuy nhiên, nếu có nhiều nhánh đệ quy, cần chứng minh mọi nhánh đều kết thúc. Để phân tích thời gian, ta còn cần lập hệ thức truy hồi mô tả tổng chi phí của các lời gọi.

Không phải cứ đối số thay đổi là đệ quy sẽ kết thúc. Nếu một lời gọi tạo ra lời gọi mới với kích thước bằng hoặc lớn hơn mà không có cơ chế khác bảo đảm tiến triển, chuỗi gọi có thể vô hạn.

## 12. Bài tập tự kiểm tra

### Bài 1: Chọn hàm biến thiên

Vòng lặp có điều kiện i < n, bắt đầu từ i = 0 và mỗi lượt tăng i lên 2. Giả sử n là số nguyên không âm. Hãy chọn một hàm biến thiên và chứng minh vòng lặp kết thúc.

**Đáp án tham khảo:** Có thể chọn V(i) = max(0, n - i). Khi điều kiện i < n đúng, V dương. Mỗi lượt tăng i thêm 2, nên V giảm ít nhất 1 cho đến khi điều kiện sai. V luôn không âm và không thể giảm vô hạn.

### Bài 2: Phát hiện lập luận thiếu

Một người chứng minh vòng lặp kết thúc bằng câu: “Biến x giảm sau mỗi lượt, do đó vòng lặp dừng.” Vì sao lập luận này chưa đủ?

**Đáp án tham khảo:** Chưa xác định miền giá trị và cận dưới của x. Nếu x là số nguyên có thể âm vô hạn trong mô hình toán học, nó có thể giảm mãi. Nếu x là số thực dương, nó có thể giảm theo dãy 1, 1/2, 1/4, ... mà không chạm 0. Cần một hàm biến thiên trên tập hợp có thứ tự tốt và chứng minh giảm nghiêm ngặt.

### Bài 3: Phân tích nhánh

Xét vòng lặp với i là số nguyên không âm:

    while i > 0:
        if condition:
            i = i - 1
        else:
            i = i

Vòng lặp có chắc chắn kết thúc không?

**Đáp án tham khảo:** Không. Chọn V(i) = i thì nhánh thứ nhất giảm V, nhưng nhánh thứ hai giữ nguyên V. Nếu condition luôn sai, vòng lặp không tiến triển và chạy vô hạn. Muốn chứng minh kết thúc, phải loại trừ đường thực thi lặp lại nhánh thứ hai vô hạn hoặc thay đổi thuật toán để mọi nhánh tiếp tục đều làm giảm hàm biến thiên.

### Bài 4: Vòng lặp lồng nhau

Một vòng lặp ngoài chạy i từ 0 đến n - 1. Mỗi lượt ngoài, vòng lặp trong chạy j từ 0 đến m - 1. Hãy nêu hai hàm biến thiên có thể dùng và cận số lần chạy thân trong.

**Đáp án tham khảo:** Với vòng trong, dùng V_inner = m - j; với vòng ngoài, dùng V_outer = n - i. Vòng trong có tối đa m lượt trong mỗi lượt ngoài; vòng ngoài có n lượt. Tổng số lượt thân trong là n nhân m, tức O(nm).

### Bài 5: Chứng minh kết thúc và phân tích thời gian

Vòng lặp liên tục chia n cho 2 lấy phần nguyên cho đến khi n bằng 0. Hàm V(n) = n chứng minh điều gì? Cần thêm lập luận nào để có cận O(log n)?

**Đáp án tham khảo:** V chứng minh kết thúc vì là số nguyên không âm và giảm nghiêm ngặt khi n > 0. Để có cận O(log n), cần dùng tính chất mỗi lượt giảm n ít nhất theo tỷ lệ một nửa; sau k lượt, n không vượt quá giá trị ban đầu chia cho 2 mũ k. Từ đó suy ra số lượt tỷ lệ với logarit của n ban đầu.

## 13. Kết nối với chứng minh tính đúng toàn phần

Khi chứng minh một vòng lặp giải đúng bài toán, hãy tổ chức lập luận thành hai phần riêng:

- **Bất biến vòng lặp:** xác định điều gì luôn đúng ở đầu mỗi lượt và vì sao khi vòng lặp dừng, điều đó dẫn đến kết quả cần thiết.
- **Hàm biến thiên:** xác định một đại lượng trong tập hợp có thứ tự tốt và chứng minh nó giảm nghiêm ngặt sau mỗi lượt tiếp tục.

Bất biến giải thích vì sao kết quả đúng. Hàm biến thiên giải thích vì sao quá trình không thể kéo dài vô hạn. Cả hai phải dựa trên điều kiện trước và mô hình thực thi đã nêu.

Khi chuyển từ chứng minh sang phân tích hiệu quả, hãy dùng thêm thông tin định lượng: giá trị ban đầu của hàm biến thiên, mức giảm tối thiểu, số thao tác trong mỗi lượt và chi phí truy cập dữ liệu. Một hàm biến thiên tốt có thể vừa làm rõ tiến độ vừa gợi ý cận số lượt, nhưng kết luận về độ phức tạp cần được chứng minh riêng.

## 14. Ghi nhớ

Một vòng lặp kết thúc khi không thể tiếp tục tạo ra vô hạn trạng thái đầu lượt. Hàm biến thiên giúp chứng minh điều đó bằng cách ánh xạ trạng thái vào một tập hợp có thứ tự tốt, thường là số tự nhiên, rồi chứng minh giá trị giảm nghiêm ngặt sau mỗi lượt tiếp tục.

Khi viết chứng minh, hãy chỉ rõ hàm, miền giá trị, cận dưới, mức giảm ở mọi nhánh và giả định rằng thân mỗi lượt tự hoàn thành. Sau đó mới kết luận vòng lặp kết thúc. Cuối cùng, kết hợp chứng minh kết thúc với bất biến vòng lặp để thiết lập tính đúng toàn phần; phân tích thêm mức giảm và chi phí từng lượt để đánh giá hiệu quả thực hiện.
