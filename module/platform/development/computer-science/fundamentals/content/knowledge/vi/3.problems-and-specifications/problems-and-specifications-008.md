# Phân biệt yêu cầu bắt buộc với lựa chọn thiết kế

Khi giải một bài toán khoa học máy tính, có hai câu hỏi dễ bị trộn lẫn:

1. **Hệ thống bắt buộc phải làm được gì, và dưới những điều kiện nào?**
2. **Ta sẽ xây dựng hệ thống theo cách nào để đạt được những điều đó?**

Câu hỏi thứ nhất thuộc về **yêu cầu và đặc tả** (*requirements and specification*); câu hỏi thứ hai thuộc về **thiết kế và triển khai** (*design and implementation*). Nếu coi một phương án triển khai là yêu cầu bắt buộc, nhóm có thể tự giới hạn những lời giải tốt hơn. Ngược lại, nếu coi một ràng buộc thực sự bắt buộc là ý thích có thể thay đổi, chương trình có nguy cơ sai chức năng, mất dữ liệu hoặc không đáp ứng hợp đồng.

Phân biệt hai lớp này là một kỹ năng cơ bản của **tư duy tính toán**: xác định điều gì cần đúng trước, rồi chọn thuật toán, cấu trúc dữ liệu, ngôn ngữ lập trình, cơ sở dữ liệu, hệ điều hành và cách kết nối các thành phần để hiện thực hóa điều đó.

## 1. Cùng một bài toán, nhiều lời giải hợp lệ

Giả sử một nền tảng học tập cho phép người dùng đăng ký một lớp có giới hạn số chỗ. Người phụ trách nghiệp vụ nói:

> “Chỉ cho đăng ký khi lớp còn chỗ; mỗi học viên chỉ được đăng ký một lần; sau khi đăng ký thành công phải xem được trạng thái của mình.”

Đây là các kỳ vọng về **hành vi quan sát được** và **tính nhất quán dữ liệu**. Nhiều cách triển khai khác nhau có thể đáp ứng chúng:

- Dùng cơ sở dữ liệu quan hệ với giao dịch và ràng buộc duy nhất.
- Dùng một dịch vụ điều phối đăng ký theo hàng đợi và lưu kết quả bền vững.
- Dùng cơ chế cập nhật có điều kiện trên một hệ lưu trữ hỗ trợ thao tác nguyên tử phù hợp.

Không thể kết luận ngay cách nào tốt nhất nếu chưa biết quy mô, độ trễ cho phép, môi trường triển khai, các ràng buộc công nghệ và khả năng chịu lỗi cần đạt. Điểm chung là **mọi thiết kế hợp lệ đều phải giữ được yêu cầu đã xác nhận**.

So sánh hai phát biểu:

| Phát biểu | Phân loại ban đầu | Lý do |
| --- | --- | --- |
| “Không được có số lượt đăng ký lớn hơn sức chứa lớp.” | Yêu cầu bắt buộc về tính đúng | Phát biểu điều kiện kết quả phải thỏa. |
| “Mỗi học viên chỉ có một đăng ký hiệu lực cho cùng lớp.” | Yêu cầu bắt buộc về nghiệp vụ | Xác định điều được phép xảy ra. |
| “Dùng PostgreSQL để lưu đăng ký.” | Lựa chọn thiết kế **nếu chưa có ràng buộc từ bên ngoài** | Chỉ định một công nghệ cụ thể. |
| “Sử dụng giao dịch để cập nhật số chỗ và bản ghi đăng ký.” | Giải pháp thiết kế hướng tới tính nguyên tử | Nêu cơ chế đạt yêu cầu; có thể trở thành ràng buộc kỹ thuật đã được phê duyệt. |
| “Sau yêu cầu hợp lệ, phản hồi trong tối đa 500 ms ở phân vị 95 khi tải nằm trong mức đã quy định.” | Yêu cầu chất lượng **nếu đã được thống nhất** | Có chỉ tiêu kiểm tra được và ảnh hưởng trải nghiệm. |
| “Dùng Redis cache để nhanh hơn.” | Lựa chọn thiết kế | Cache chỉ là một trong nhiều cách cải thiện hiệu năng. |

**Không phải mọi câu có tên công nghệ đều là lựa chọn tùy ý.** Nếu hợp đồng tích hợp buộc dùng một giao thức, tiêu chuẩn hoặc môi trường nhất định, đó có thể là một **ràng buộc bắt buộc** của bài toán. Cần kiểm tra **nguồn của yêu cầu** thay vì phân loại chỉ theo từ ngữ.

## 2. Phân biệt yêu cầu, ràng buộc, giả định và quyết định thiết kế

Trong một bài toán thực tế, có ít nhất năm loại thông tin nên được ghi riêng:

| Loại | Trả lời câu hỏi | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| **Yêu cầu bắt buộc** | Điều gì phải đúng để lời giải được chấp nhận? | Không nhận thêm đăng ký khi hết chỗ. | Kiểm chứng bằng tiêu chí chấp nhận. |
| **Ràng buộc** | Phương án phải tuân thủ giới hạn nào? | Phải tích hợp với API hiện có của nhà trường. | Loại những thiết kế vi phạm giới hạn. |
| **Mục tiêu ưu tiên** | Nếu có nhiều thiết kế hợp lệ, muốn tối ưu điều gì? | Giảm thời gian phản hồi, chi phí vận hành hoặc công sức bảo trì. | So sánh các phương án theo thước đo. |
| **Giả định** | Ta đang coi điều gì là đúng nhưng chưa xác minh? | Mỗi lớp chỉ có vài chục yêu cầu đăng ký mỗi phút. | Ghi rõ, xác thực hoặc đánh giá rủi ro nếu giả định sai. |
| **Quyết định thiết kế** | Chọn cách cụ thể nào để đáp ứng yêu cầu? | Lưu dữ liệu trong các bảng quan hệ có khóa duy nhất. | Nêu lý do, đánh đổi và cách kiểm tra. |

### 2.1. Yêu cầu chức năng và yêu cầu chất lượng

**Yêu cầu chức năng** (*functional requirement*) mô tả hành vi dịch vụ phải cung cấp, chẳng hạn:

- Người đã xác thực có thể gửi yêu cầu đăng ký lớp.
- Hệ thống trả trạng thái thành công hoặc lý do từ chối xác định.
- Người dùng có thể xem những lớp đã đăng ký.

**Yêu cầu phi chức năng** hoặc **yêu cầu chất lượng** mô tả các thuộc tính và điều kiện hoạt động, chẳng hạn:

- Độ trễ phản hồi trong một ngưỡng và điều kiện tải xác định.
- Khả năng phục hồi sau sự cố ở mức được quy định.
- Chỉ người có quyền thích hợp được xem hoặc sửa dữ liệu đăng ký.
- Dữ liệu phải được lưu bền vững sau khi trả kết quả thành công, theo phạm vi sự cố được xác định.

Không nên hiểu “phi chức năng” là “không quan trọng” hoặc “có thì tốt”. Một yêu cầu chất lượng **có thể là điều kiện bắt buộc**, giống như chức năng. Chất lượng chỉ có ý nghĩa kiểm chứng khi nói rõ phép đo và hoàn cảnh thực hiện.

### 2.2. Có yêu cầu nào tự nó là “bắt buộc tuyệt đối” không?

Tính bắt buộc luôn gắn với **phạm vi và thỏa thuận cụ thể**. Chẳng hạn, “phải hoạt động khi mất mạng” có thể bắt buộc với một ứng dụng học ngoại tuyến nhưng không phải mọi nền tảng học tập đều có yêu cầu đó.

Các nguồn phổ biến làm một ràng buộc trở nên bắt buộc gồm:

- Mục tiêu nghiệp vụ đã được thống nhất và chấp nhận.
- Hợp đồng, quy trình tổ chức hoặc yêu cầu tích hợp bên ngoài.
- Các quy tắc pháp lý, bảo mật, quyền truy cập áp dụng cho phạm vi thực tế.
- Giới hạn vật lý, tài nguyên hoặc đặc tính môi trường không thể bỏ qua.
- Một quyết định kiến trúc đã được phê duyệt và áp dụng cho dự án.

Người thiết kế cần biết **ai xác nhận** và **tiêu chí nào chứng minh** yêu cầu được đáp ứng. Không nên tự bổ sung một quy tắc vào đặc tả rồi coi nó là ràng buộc chính thức khi chưa có cơ sở.

### 2.3. Tại sao một “giải pháp” có thể trở thành ràng buộc?

Giả sử ban đầu nhóm có thể chọn bất kỳ hệ quản trị cơ sở dữ liệu nào. Khi đó, “dùng PostgreSQL” là một **phương án thiết kế**. Nếu dự án sau đó ký hợp đồng tích hợp và chỉ được triển khai trên hạ tầng đã cấp phép với PostgreSQL, lựa chọn trước đây trở thành **ràng buộc dự án**.

Điều này không thay đổi quy luật logic: nguồn ràng buộc mới đã thu hẹp tập phương án hợp lệ. Vì vậy, hồ sơ yêu cầu cần lưu **nguồn, trạng thái phê duyệt và lịch sử thay đổi**.

## 3. Mô hình toán học: yêu cầu tạo ra tập nghiệm hợp lệ

Ta có thể xem mỗi thiết kế hoặc triển khai khả thi là một phần tử \(d\) trong tập ứng viên \(D\). Những yêu cầu bắt buộc tương ứng với các mệnh đề \(R_1(d),R_2(d),\ldots,R_k(d)\).

Tập thiết kế hợp lệ là:

\[
D_{\text{hợp lệ}}=\{d\in D\mid R_1(d)\land R_2(d)\land\cdots\land R_k(d)\}.
\]

Chỉ sau khi tìm được phương án thuộc tập này, ta mới so sánh chi phí, tốc độ hoặc mức độ dễ bảo trì bằng một hàm mục tiêu, ví dụ:

\[
\min_{d\in D_{\text{hợp lệ}}}\operatorname{Cost}(d).
\]

Mô hình này giúp phân biệt:

- **Ràng buộc cứng** (*hard constraint*): vi phạm thì phương án bị loại.
- **Mục tiêu mềm** (*soft objective*): có thể cân bằng với những mục tiêu khác sau khi đã đáp ứng ràng buộc cứng.
- **Giả định mô hình**: điều được coi là đúng khi suy luận; nếu sai, kết luận có thể không còn phù hợp.

Ví dụ, một thuật toán có thể nhanh hơn nhưng trả sai khi dữ liệu trùng mã. Nếu đặc tả yêu cầu xử lý đúng trường hợp trùng, thuật toán đó không hợp lệ, dù điểm hiệu năng tốt đến đâu.

### 3.1. Bất biến biểu diễn một phần yêu cầu

Với lớp có sức chứa \(C\), số đăng ký hiệu lực \(B\) và số chỗ còn lại \(A\), đặc tả có thể quy định:

\[
C=A+B,\qquad 0\leq A\leq C,\qquad 0\leq B\leq C.
\]

Đây là các **bất biến**: những tính chất phải giữ ở mọi trạng thái đã cam kết là hợp lệ.

Khi đăng ký thành công, chuyển trạng thái mong muốn là:

\[
(A,B)\longrightarrow(A-1,B+1)\quad\text{khi }A>0.
\]

Nếu không còn chỗ, phép chuyển không được thực hiện và phải trả kết quả từ chối phù hợp. Đặc tả ở mức này không bắt buộc chọn khóa hàng trong cơ sở dữ liệu, hàng đợi hay một công cụ đồng bộ cụ thể; đó là phần thiết kế để giữ bất biến trước các yêu cầu đồng thời.

### 3.2. Giới hạn của mô hình trừu tượng

Các ký hiệu trên giả sử rằng số chỗ và số lượt đăng ký có thể được quan sát như một **trạng thái nhất quán**. Trong thực tế, dữ liệu có thể nằm ở nhiều bảng hoặc dịch vụ. Nếu hệ thống lưu \(A\) và \(B\) riêng rẽ, việc đảm bảo chuyển trạng thái nguyên tử là trách nhiệm của thiết kế.

Mô hình giúp phát biểu điều cần đúng, còn kiến thức về **hệ điều hành, giao dịch cơ sở dữ liệu, mạng và lỗi tiến trình** giúp tìm cách bảo đảm điều đó.

## 4. Từ một lời nói mơ hồ đến một đặc tả kiểm chứng được

Người dùng thường mô tả nhu cầu ở mức ý định:

> “Tôi muốn tìm khóa học nhanh, đăng ký dễ và không bị đăng ký trùng.”

Đây là điểm xuất phát tốt để khám phá bài toán, nhưng chưa đủ để viết tiêu chí kiểm thử. Ta cần làm rõ hành vi, điều kiện và kết quả mong đợi.

### 4.1. Chuyển phát biểu thành yêu cầu

| Phát biểu mơ hồ | Cần làm rõ | Ví dụ đặc tả sau khi thống nhất |
| --- | --- | --- |
| “Tìm nhanh” | Tải bao nhiêu, dữ liệu lớn thế nào, đo tại đâu? | Với 100 yêu cầu/giây, dữ liệu 200.000 khóa học và môi trường kiểm thử được chỉ định, phân vị 95 thời gian phản hồi API tìm kiếm không quá 400 ms. |
| “Đăng ký dễ” | Các bước thao tác và thông báo nào? | Người dùng đã đăng nhập có thể gửi yêu cầu đăng ký từ trang chi tiết lớp và nhận trạng thái kết quả bằng thông báo rõ ràng. |
| “Không trùng” | Trùng theo khóa nào và trong phạm vi nào? | Không tồn tại hai bản ghi đăng ký **hiệu lực** cho cùng cặp (người học, lớp). |
| “An toàn” | Trước mối đe dọa gì, ai có quyền gì? | Người dùng chỉ được đọc đăng ký của mình, trừ khi được cấp quyền quản trị phù hợp. |
| “Không mất dữ liệu” | Mức độ bền vững cần đạt trong các loại sự cố nào? | Sau khi trả thành công, trạng thái đăng ký phải được duy trì qua việc khởi động lại tiến trình ứng dụng, với cơ chế lưu trữ đã được xác định. |

Các số 100 yêu cầu/giây, 200.000 khóa học, 400 ms là **ví dụ giả định để minh họa cách viết tiêu chí**, không phải mức chuẩn áp dụng chung. Nhóm phải đo và xác nhận theo nhu cầu thật.

### 4.2. Khung viết yêu cầu

Một yêu cầu có thể được ghi theo mẫu:

~~~text
Mã yêu cầu:
Nguồn và người xác nhận:
Phạm vi/đối tượng:
Điều kiện trước:
Tác nhân và sự kiện kích hoạt:
Hành vi bắt buộc:
Kết quả và trạng thái sau:
Ngoại lệ/trường hợp biên:
Tiêu chí chấp nhận:
Mức ưu tiên và trạng thái phê duyệt:
~~~

Ví dụ minh họa:

~~~text
ID: ENR-01
Nguồn: Chủ sở hữu nghiệp vụ đăng ký lớp
Đầu vào: user_id, class_id của yêu cầu hợp lệ
Tiền điều kiện: Người dùng đã xác thực và được phép đăng ký
Quy tắc: Chỉ chấp nhận nếu lớp còn chỗ và người dùng chưa
         có đăng ký hiệu lực cho lớp đó
Hậu điều kiện khi thành công:
  - Có đúng một đăng ký hiệu lực cho cặp (user_id, class_id)
  - Số đăng ký hiệu lực không vượt quá sức chứa lớp
Hậu điều kiện khi từ chối:
  - Không làm tăng số đăng ký hiệu lực
Tiêu chí chấp nhận:
  - Đăng ký lần đầu khi còn chỗ thành công
  - Khi hết chỗ thì từ chối
  - Gửi lại cùng yêu cầu không tạo bản ghi hiệu lực thứ hai
  - Hai yêu cầu cạnh tranh chỗ cuối cùng không làm vượt sức chứa
~~~

Mẫu này mô tả **đặc tính bên ngoài và tính nhất quán**. Nó chưa quyết định dùng database engine nào, API framework nào hoặc dùng hàng đợi hay khóa.

### 4.3. Tiền điều kiện, hậu điều kiện và bất biến

Ba khái niệm có vai trò khác nhau:

- **Tiền điều kiện** (*precondition*): điều phải đúng trước một thao tác được xét theo hợp đồng.
- **Hậu điều kiện** (*postcondition*): điều được bảo đảm sau khi thao tác kết thúc theo một loại kết quả xác định.
- **Bất biến** (*invariant*): tính chất phải đúng trên mọi trạng thái hợp lệ của hệ thống hoặc trong một phạm vi thuật toán.

Chẳng hạn, “người dùng đã xác thực” có thể là tiền điều kiện của chức năng đăng ký; “sau thành công có một đăng ký hiệu lực” là hậu điều kiện; “không vượt sức chứa” là bất biến của hệ thống.

Cần đặc tả **cách xử lý khi tiền điều kiện không thỏa** nếu sự kiện có thể xảy ra từ bên ngoài. Ví dụ: người chưa đăng nhập gửi yêu cầu phải nhận phản hồi từ chối phù hợp, thay vì để chương trình xảy ra lỗi không kiểm soát.

## 5. Cùng một đặc tả, các lựa chọn thuật toán khác nhau

Xét yêu cầu tìm khóa học theo **mã chính xác**:

> Cho tập khóa học và mã \(x\), hệ thống phải trả khóa học tương ứng nếu tồn tại, hoặc trạng thái không tìm thấy. Mã khóa học là duy nhất trong phạm vi xác định.

Một số phương án:

| Phương án | Điều kiện phù hợp | Chi phí tra cứu mô hình hóa | Đánh đổi |
| --- | --- | --- | --- |
| Duyệt tuần tự danh sách | Dữ liệu nhỏ hoặc rất ít truy vấn | \(O(n)\) trường hợp xấu nhất | Đơn giản, không cần cấu trúc bổ sung. |
| Tìm nhị phân trên mảng đã sắp | Dữ liệu có thứ tự theo mã và truy cập chỉ số hiệu quả | \(O(\log n)\) | Phải bảo đảm thứ tự, cập nhật mảng có thể tốn chi phí. |
| Bảng băm theo mã | Tra cứu chính xác thường xuyên | Trung bình/kỳ vọng thường \(O(1)\) | Dùng thêm bộ nhớ, cần xử lý va chạm; trường hợp xấu có thể chậm hơn. |
| Truy vấn cơ sở dữ liệu với chỉ mục thích hợp | Dữ liệu lưu trong hệ quản trị CSDL | Phụ thuộc loại chỉ mục, kế hoạch truy vấn và I/O | Có chi phí mạng, giao dịch, tối ưu truy vấn. |

Các độ phức tạp trên phụ thuộc giả định về mô hình chi phí và cấu trúc dữ liệu. **Yêu cầu tìm đúng** không đồng nghĩa với **yêu cầu dùng tìm nhị phân**. Nếu hệ thống phải hỗ trợ tìm gần đúng, tìm có dấu/không dấu hoặc xếp hạng theo mức phù hợp, đặc tả đã khác và phương án chọn cũng có thể khác.

### 5.1. Ví dụ hai hàm đạt cùng một hợp đồng

Giả sử đầu vào là một danh sách số nguyên **đã sắp xếp không giảm**, yêu cầu tìm vị trí xuất hiện đầu tiên của \(x\), trả \(-1\) nếu không có.

~~~python
def first_linear(values, target):
    for i, value in enumerate(values):
        if value == target:
            return i
    return -1


def first_binary(sorted_values, target):
    lo, hi = 0, len(sorted_values)
    while lo < hi:
        mid = lo + (hi - lo) // 2
        if sorted_values[mid] < target:
            lo = mid + 1
        else:
            hi = mid
    if lo < len(sorted_values) and sorted_values[lo] == target:
        return lo
    return -1


cases = [
    ([], 7, -1),
    ([2], 2, 0),
    ([2, 4, 4, 9], 4, 1),
    ([2, 4, 4, 9], 5, -1),
    ([2, 4, 4, 9], 9, 3),
]
for data, target, expected in cases:
    assert first_linear(data, target) == expected
    assert first_binary(data, target) == expected
~~~

**Đặc tả** yêu cầu kết quả đúng cho danh sách đầu vào hợp lệ. **Thiết kế** khác nhau ở cách tìm: duyệt tuần tự hay thu hẹp khoảng. Nếu bài toán cho phép danh sách chưa sắp xếp thì hàm tìm nhị phân không còn đáp ứng đặc tả nếu không thêm bước sắp xếp hoặc thay đổi cách xử lý.

### 5.2. Lưu ý về mục tiêu hiệu năng

Không thể chọn thuật toán chỉ nhìn vào ký hiệu \(O\) rồi kết luận toàn bộ yêu cầu tốc độ đã được đáp ứng. Một API tìm kiếm còn có thời gian truyền mạng, xác thực, truy vấn dữ liệu, tuần tự hóa phản hồi và hiển thị. Nếu yêu cầu chất lượng quy định độ trễ đầu cuối, cần đo **đầu cuối** ở điều kiện tải đã định.

Một thiết kế có thuật toán tốt nhưng tạo nhiều lần gọi cơ sở dữ liệu qua mạng có thể chậm hơn thiết kế dùng truy vấn theo lô. Vì vậy, phương án triển khai phải được đánh giá trong **mô hình hệ thống thực**.

## 6. Ràng buộc kỹ thuật: khi cách làm thực sự là điều bắt buộc

Không phải yêu cầu nào cũng thuần túy mô tả đầu ra. Một số hạn chế **đầu vào hoặc môi trường** trực tiếp thu hẹp cách giải:

| Ràng buộc có nguồn xác định | Hệ quả thiết kế |
| --- | --- |
| Phải chạy trên thiết bị có RAM giới hạn theo cấu hình đã công bố | Cần xét mức bộ nhớ đỉnh và cách cấp phát. |
| Phải tương thích với API và định dạng dữ liệu của hệ thống hiện có | Phải tuân thủ hợp đồng giao tiếp đã thống nhất. |
| Phải vận hành khi tạm thời không có mạng | Cần xác định dữ liệu có sẵn ngoại tuyến, đồng bộ và xử lý xung đột. |
| Dữ liệu phải được mã hóa khi truyền theo chính sách đã áp dụng | Giao thức và quản lý khóa là phần bắt buộc của giải pháp. |
| Một số thao tác phải hoàn tất trong giới hạn thời gian cứng của thiết bị | Cần phân tích thời gian thực, lịch thực thi và trường hợp xấu nhất. |

Ví dụ, một ứng dụng chỉ yêu cầu “mã bài học tra cứu đúng” thì dùng bảng băm hay tìm nhị phân là lựa chọn. Nếu thiết bị không có bộ nhớ đủ để giữ bảng băm cỡ lớn, giới hạn RAM trở thành ràng buộc có thể loại phương án đó.

Khi có xung đột giữa các yêu cầu đã được nêu, không nên âm thầm chọn bỏ một điều kiện. Cần nhận diện rằng **tập nghiệm có thể rỗng**, làm rõ quyền ưu tiên và xin quyết định điều chỉnh phạm vi, mức phục vụ hoặc nguồn lực từ người chịu trách nhiệm.

### 6.1. Tránh “thiết kế sớm” trong ngôn ngữ yêu cầu

So sánh hai cách diễn đạt:

- “Hệ thống phải gửi email qua một hàng đợi RabbitMQ để phản hồi nhanh.”
- “Thao tác đăng ký phải trả kết quả cho người dùng trong ngưỡng đã xác nhận; việc gửi email xác nhận có thể hoàn thành bất đồng bộ trong thời hạn đã quy định.”

Câu đầu đã gắn cứng một sản phẩm cụ thể mà không chứng minh đó là ràng buộc từ bên ngoài. Câu sau mô tả hành vi và ranh giới thời gian, để ngỏ khả năng dùng hàng đợi khác, dịch vụ gửi email theo sự kiện hoặc một cơ chế phù hợp. Nếu dự án thật sự **bắt buộc** dùng RabbitMQ vì môi trường đã được phê duyệt, cần ghi thành ràng buộc riêng cùng nguồn xác nhận.

## 7. Tình huống thực tế: bảo vệ chỗ cuối cùng khi nhiều người đăng ký

Đây là ví dụ rõ nhất cho khác biệt giữa **đặc tả đúng** và **thuật toán có vẻ đúng khi chạy một mình**.

### 7.1. Yêu cầu và bất biến

Giả sử lớp có \(C=30\) chỗ. Hệ thống phải đảm bảo số đăng ký hiệu lực \(B\) luôn thỏa:

\[
0\le B\le C.
\]

Hệ thống cũng không được tạo hai đăng ký hiệu lực cho cùng cặp (người học, lớp).

Đây là các quy tắc bắt buộc của tình huống. Cách xử lý cạnh tranh cùng lúc là bài toán thiết kế.

### 7.2. Vì sao cách kiểm tra rồi cập nhật có thể sai?

Một triển khai ngây thơ:

~~~text
request_register(user, class):
    seats = read_remaining_seats(class)
    if seats <= 0:
        return "hết chỗ"
    save_remaining_seats(class, seats - 1)
    insert_enrollment(user, class)
    return "thành công"
~~~

Nếu chỉ còn 1 chỗ, hai yêu cầu A và B có thể cùng đọc \(seats=1\). Cả hai đều qua điều kiện, rồi cả hai cùng ghi nhận đăng ký thành công. Mặc dù từng yêu cầu có vẻ tuân theo logic “kiểm tra trước khi giảm”, trạng thái cuối có thể có **hai đăng ký cho một chỗ**.

Đó là **race condition**: kết quả phụ thuộc vào thứ tự xen kẽ của các thao tác. Lỗi xuất hiện khi đặc tả giả định một bước cập nhật nhất quán, còn triển khai lại tách thành nhiều thao tác không được bảo vệ.

### 7.3. Một lựa chọn thiết kế: giao dịch và cập nhật có điều kiện

Nếu dùng cơ sở dữ liệu quan hệ có khả năng giao dịch và xử lý khóa/đồng thời phù hợp, có thể dùng mẫu:

~~~sql
BEGIN;

UPDATE class_sessions
SET remaining_seats = remaining_seats - 1
WHERE id = :class_id
  AND remaining_seats > 0;

-- Nếu số dòng cập nhật = 1:
--   INSERT bản ghi đăng ký hiệu lực cho (user_id, class_id)
--   COMMIT khi INSERT thành công và mọi điều kiện được đáp ứng.
-- Nếu không cập nhật được, INSERT lỗi hoặc có ràng buộc bị vi phạm:
--   ROLLBACK và trả kết quả tương ứng.
~~~

Đây là **mẫu minh họa**, không phải đoạn SQL có thể sao chép nguyên xi cho mọi hệ quản trị. Cú pháp tham số, cách đọc số dòng bị ảnh hưởng, khóa, mức cô lập và xử lý lỗi phải tương thích với hệ CSDL thực tế. Cần một ràng buộc duy nhất phù hợp để chống đăng ký trùng; nếu chỉ đăng ký hiệu lực được xét là trùng, quy tắc duy nhất cần phản ánh đúng trạng thái hiệu lực đó.

Trong hệ thống hỗ trợ tính nguyên tử cần thiết, cập nhật có điều kiện giúp bảo vệ thao tác giữ chỗ; đặt giảm chỗ và tạo đăng ký trong **cùng giao dịch** giúp tránh một bước thành công còn bước kia thất bại.

### 7.4. Một lựa chọn khác: tuần tự hóa yêu cầu

Một thiết kế khác có thể đưa các yêu cầu đăng ký của cùng lớp vào một chuỗi xử lý tuần tự do một bộ điều phối quản lý. Đơn vị xử lý giữ trạng thái nhất quán và quyết định lần lượt từng đăng ký.

Phương án này cũng phải giải quyết:

- Điều gì xảy ra khi tiến trình xử lý dừng giữa chừng?
- Yêu cầu được gửi lại sau timeout có tạo tác dụng phụ hai lần không?
- Trạng thái nào được lưu bền vững và lúc nào được xác nhận thành công?
- Nếu có nhiều bộ xử lý, ai đảm bảo cùng một lớp không bị xử lý mâu thuẫn?

Như vậy, **hàng đợi một mình không tự động bảo đảm tính đúng**. Cần có hợp đồng xử lý, tính bền vững, cơ chế chống lặp và chiến lược phối hợp thích hợp.

Hai cách thiết kế rất khác nhau, nhưng đều phải chứng minh được cùng bất biến \(B\le C\) và quy tắc không đăng ký trùng.

### 7.5. Yêu cầu cần được phân biệt với chính sách nghiệp vụ

“Không đăng ký trùng” cũng cần làm rõ:

- Học viên có được hủy rồi đăng ký lại không?
- Khi đăng ký thất bại, có lưu bản ghi lịch sử không?
- Một yêu cầu lặp lại phải trả thành công cũ hay lỗi “đã đăng ký”?
- Nếu khóa học có nhiều đợt mở lớp, khóa định danh trùng là theo khóa học hay theo từng lớp?

Những câu hỏi này thuộc **đặc tả nghiệp vụ**. Một thiết kế có thể rất an toàn về mặt giao dịch nhưng vẫn sai nếu nhóm hiểu nhầm phạm vi “một lần”.

## 8. Yêu cầu chất lượng không được biến thành khẩu hiệu

Phát biểu “hệ thống phải nhanh, an toàn, ổn định” chưa có cách kiểm chứng cụ thể. Muốn coi là yêu cầu bắt buộc, cần chỉ rõ **thước đo** và **điều kiện**.

### 8.1. Độ trễ và thông lượng

Một ví dụ có thể kiểm thử:

> Trong môi trường kiểm thử được xác định, với cơ sở dữ liệu có 200.000 khóa học và tải 100 yêu cầu/giây theo mô hình người dùng đã mô tả, ít nhất 95% yêu cầu tìm kiếm hợp lệ phải có thời gian phản hồi API không quá 400 ms; tỷ lệ lỗi máy chủ không vượt ngưỡng đã thống nhất.

Cần thống nhất cách lấy mẫu, thời gian đo, vị trí đặt thiết bị đo, tải tăng dần hay ổn định, dữ liệu nóng/lạnh trong cache và việc có tính lỗi vào phân bố độ trễ hay không. Nếu bỏ những chi tiết này, hai nhóm có thể đều báo “đạt” nhưng đo hai điều khác nhau.

Ngưỡng 400 ms là ví dụ giả định, không đại diện một chuẩn chung. Cần xác nhận với người chịu trách nhiệm về trải nghiệm, chi phí và điều kiện tải.

### 8.2. Tính sẵn sàng và bền vững

Hai khái niệm dễ bị đánh đồng:

- **Tính sẵn sàng (availability)**: dịch vụ có thể tiếp nhận và phục vụ yêu cầu trong khoảng thời gian quan sát theo một định nghĩa rõ ràng.
- **Tính bền vững dữ liệu (durability)**: dữ liệu đã cam kết còn tồn tại sau những loại sự cố được xác định.

Một hệ thống có thể còn chạy nhưng trả dữ liệu sai; cũng có thể bị gián đoạn tạm thời nhưng không mất các bản ghi đã lưu. Vì vậy, cần đặc tả từng thuộc tính riêng.

### 8.3. Bảo mật, riêng tư và quyền truy cập

“An toàn” nên được làm rõ thành các quy tắc có thể kiểm thử: ai được đọc hoặc sửa dữ liệu nào, yêu cầu xác thực ra sao, hành vi khi thiếu quyền là gì, dữ liệu nhạy cảm được truyền và lưu theo cơ chế nào trong phạm vi chính sách áp dụng.

Chẳng hạn, “người học chỉ xem được đăng ký của mình” là yêu cầu; “đặt kiểm tra quyền ở một middleware cụ thể” là lựa chọn thiết kế, trừ khi cơ chế đó đã được quy định bởi môi trường hoặc kiến trúc chính thức.

## 9. Kiểm thử để xác minh yêu cầu, không phụ thuộc một cách triển khai

Một bộ kiểm thử tốt phải kiểm tra **hợp đồng hành vi** thay vì bám quá sâu vào chi tiết nội bộ dễ thay đổi.

### 9.1. Ví dụ kiểm thử chấp nhận

Với yêu cầu không vượt sức chứa:

| Mã | Bối cảnh | Hành động | Kết quả chấp nhận |
| --- | --- | --- | --- |
| AC-01 | Lớp còn 1 chỗ; người chưa đăng ký | Gửi yêu cầu hợp lệ | Đăng ký thành công; còn 0 chỗ. |
| AC-02 | Lớp còn 0 chỗ | Gửi yêu cầu hợp lệ | Từ chối; số đăng ký hiệu lực không tăng. |
| AC-03 | Người đã có đăng ký hiệu lực | Gửi lại yêu cầu | Không có đăng ký hiệu lực thứ hai. |
| AC-04 | Lớp còn 1 chỗ; hai người khác nhau | Gửi gần như đồng thời | Tối đa 1 yêu cầu thành công; tổng đăng ký không vượt sức chứa. |
| AC-05 | Có lỗi trong bước lưu dữ liệu | Gây lỗi kiểm soát trong môi trường kiểm thử | Không để trạng thái giảm chỗ mà thiếu đăng ký hiệu lực, hoặc ngược lại. |
| AC-06 | Một yêu cầu thành công nhưng phản hồi bị mất | Gửi lại theo quy tắc retry đã quy định | Trạng thái đăng ký vẫn nhất quán và không phát sinh bản ghi hiệu lực trùng. |

Các kiểm thử này có thể áp dụng dù hệ thống dùng SQL giao dịch, bộ điều phối đăng ký hay một kiến trúc khác.

### 9.2. Phân biệt xác minh và thẩm định

Trong kỹ thuật phần mềm, hai hoạt động liên quan nhưng khác mục tiêu:

- **Verification (xác minh):** thiết kế và chương trình có đáp ứng **đặc tả đã viết** không?
- **Validation (thẩm định):** đặc tả và kết quả có thực sự đáp ứng **nhu cầu đúng của người dùng và bối cảnh sử dụng** không?

Ví dụ, phần mềm có thể vượt qua tất cả kiểm thử cho yêu cầu “một học viên chỉ đăng ký một khóa học một lần”. Nhưng nếu nghiệp vụ thực tế cho phép người học tham gia nhiều **đợt mở lớp** của cùng khóa học, đặc tả ban đầu đã sai nhu cầu. Kiểm thử đạt không giải quyết được lỗi hiểu bài toán.

### 9.3. Unit test và kiểm thử hệ thống có phạm vi khác nhau

Một hàm thuần túy tính số chỗ trống có thể được kiểm thử theo các đầu vào riêng lẻ. Nhưng tính đúng khi có đồng thời nhiều yêu cầu cần **kiểm thử tích hợp hoặc hệ thống** với cơ chế giao dịch thực; unit test giả lập thường không phát hiện đầy đủ race condition.

Các yêu cầu về độ trễ cũng cần đo trong môi trường đủ đại diện, không thể suy ra chỉ từ việc một thuật toán có độ phức tạp \(O(\log n)\).

## 10. Truy vết từ nhu cầu đến kiểm thử và quyết định thiết kế

Một hệ thống có nhiều tính năng dễ làm mất dấu “tại sao đoạn mã này tồn tại”. Cách khắc phục là giữ **quan hệ truy vết** giữa yêu cầu, phương án triển khai và bằng chứng kiểm chứng.

Ví dụ:

| ID yêu cầu | Mệnh đề cần đúng | Quyết định thiết kế tham chiếu | Bằng chứng kiểm tra |
| --- | --- | --- | --- |
| ENR-01 | Không vượt sức chứa | Cập nhật có điều kiện và giao dịch | AC-01, AC-02, AC-04, AC-05 |
| ENR-02 | Không có đăng ký hiệu lực trùng | Ràng buộc duy nhất theo khóa nghiệp vụ | AC-03, AC-06 |
| SEARCH-01 | Tìm đúng theo mã khóa học | Chỉ mục theo mã, truy vấn có tham số | Unit test các mã tồn tại/không tồn tại |
| PERF-01 | Phản hồi trong ngưỡng tải đã xác định | Chỉ mục, truy vấn theo lô, cấu hình dịch vụ | Báo cáo đo tải theo kịch bản đã duyệt |

**Mỗi quyết định thiết kế có thể phục vụ nhiều yêu cầu**, và một yêu cầu có thể cần nhiều cơ chế phối hợp. Bảng truy vết giúp đánh giá tác động khi thay đổi: nếu chuyển cơ sở dữ liệu, không phải viết lại tất cả phát biểu nghiệp vụ; cần chứng minh rằng thiết kế mới vẫn đạt các yêu cầu liên quan.

### 10.1. Quyết định thiết kế nên ghi những gì?

Một ghi chú quyết định ngắn có thể gồm:

~~~text
Vấn đề:
  Cần chống đăng ký vượt sức chứa trong lúc có nhiều yêu cầu đồng thời.

Yêu cầu liên quan:
  ENR-01, ENR-02; thời gian phản hồi theo PERF-...

Phương án cân nhắc:
  A. Cập nhật có điều kiện trong giao dịch CSDL
  B. Bộ xử lý tuần tự theo lớp

Quyết định:
  Chọn A trong phạm vi hiện tại.

Giả định:
  CSDL hỗ trợ giao dịch/cơ chế đồng thời phù hợp.

Lý do:
  Hệ thống đang lưu mọi đăng ký trong cùng CSDL;
  giảm số thành phần cần vận hành.

Đánh đổi và rủi ro:
  Có thể tranh chấp khóa ở lớp rất đông người đăng ký;
  phải xử lý retry và ràng buộc duy nhất.

Cách chứng minh:
  Kiểm thử đồng thời, lỗi giao dịch, độ trễ và tính bền vững.
~~~

Ghi rõ quyết định như vậy giúp người bảo trì sau này thay cách làm mà vẫn biết **điều gì không được phép thay đổi**.

## 11. Một quy trình thực hành từ đặc tả tới thiết kế

Khi nhận một yêu cầu, có thể dùng tuần tự các bước sau.

### Bước 1 — Thu thập phát biểu ban đầu

Ghi lại nhu cầu bằng ngôn ngữ của người liên quan. Đừng vội tự đặt tên thư viện, thuật toán hoặc cơ sở dữ liệu. Nếu họ đã nêu tên công nghệ, hỏi **vì sao phải dùng**: đó là ràng buộc từ bên ngoài hay một gợi ý từ kinh nghiệm?

### Bước 2 — Xác định ranh giới bài toán

Làm rõ phạm vi, dữ liệu đầu vào, đầu ra, tác nhân, trường hợp biên và các phụ thuộc khác. Trong nền tảng học tập, “một lượt đăng ký” là cho khóa học, lớp học cụ thể hay một đợt mở lớp? “Đăng ký thành công” có bao gồm xác nhận thanh toán không?

### Bước 3 — Phân loại và xác nhận

Đặt mỗi ý vào nhóm yêu cầu chức năng, yêu cầu chất lượng, ràng buộc, mục tiêu ưu tiên, giả định hoặc đề xuất thiết kế. Với mỗi điều bắt buộc, cần có **nguồn xác nhận** và **tiêu chí kiểm chứng**. Đánh dấu thông tin còn chưa rõ, tránh lấp khoảng trống bằng suy đoán.

### Bước 4 — Viết đặc tả có thể kiểm chứng

Dùng tiền điều kiện, hậu điều kiện, bất biến và các kịch bản chấp nhận. Nếu có con số về hiệu năng, phải ghi cả tải, quy mô, môi trường và phương pháp đo. Nếu có dữ liệu đồng thời, cần mô tả hành vi khi hai yêu cầu tranh chấp và khi yêu cầu được gửi lại.

### Bước 5 — Xây dựng nhiều phương án thiết kế hợp lệ

Cân nhắc thuật toán, cấu trúc dữ liệu, API, lưu trữ và các cơ chế hệ thống. Loại phương án vi phạm yêu cầu cứng. Chỉ sau đó mới so sánh tốc độ, bộ nhớ, chi phí phát triển, vận hành và mức dễ mở rộng.

### Bước 6 — Ghi quyết định và bằng chứng

Ghi rõ phương án đã chọn, lý do, giả định, đánh đổi và kiểm thử đi kèm. Kiểm tra lại khi nhu cầu, tải, môi trường hoặc yêu cầu tích hợp thay đổi.

### Bước 7 — Phản hồi khi có mâu thuẫn hoặc không khả thi

Nếu hai yêu cầu bắt buộc mâu thuẫn, ví dụ “hoạt động đầy đủ khi hoàn toàn ngoại tuyến” và “mọi thao tác phải được cơ sở dữ liệu trung tâm xác nhận ngay trước khi thành công”, không nên lặng lẽ bỏ một điều kiện. Cần làm rõ ý nghĩa của “thành công”, mức nhất quán và hành vi trong lúc mất kết nối, sau đó thống nhất lại đặc tả.

## 12. Các bẫy tư duy thường gặp

### Bẫy 1. Nhầm một công cụ quen dùng với yêu cầu

“Nhóm ta luôn dùng Redis” chỉ nói về thói quen hoặc tiêu chuẩn nội bộ cần được kiểm tra nguồn. Nó không tự chứng minh rằng tính năng đăng ký **phải** dùng Redis.

**Cách sửa:** hỏi “nếu đổi công cụ, người dùng và hợp đồng có bị vi phạm không?”. Nếu không, khả năng cao đây là lựa chọn thiết kế.

### Bẫy 2. Chỉ xét luồng thành công

Một đặc tả “bấm đăng ký thì lưu thành công” bỏ sót lớp hết chỗ, người đăng ký trùng, mất mạng, timeout và hai yêu cầu cùng lúc.

**Cách sửa:** ghi cả trạng thái khi thất bại, điều kiện biên, bất biến và chính sách xử lý thử lại.

### Bẫy 3. Xem mọi mục tiêu tối ưu là điều bắt buộc

“Phản hồi càng nhanh càng tốt” là mục tiêu thiếu ngưỡng, có thể đánh đổi với chi phí. “Phân vị 95 không quá 400 ms ở điều kiện tải X” là ràng buộc chất lượng **nếu đã được chấp thuận**.

**Cách sửa:** làm rõ giới hạn phải đạt và những mục tiêu chỉ cần tối ưu trong phạm vi nguồn lực.

### Bẫy 4. Xem mọi điều nêu trong tài liệu là đúng vĩnh viễn

Yêu cầu có thể thay đổi; quyết định thiết kế từng hợp lý có thể không còn phù hợp khi lượng người dùng tăng hoặc môi trường hạ tầng đổi.

**Cách sửa:** giữ mã yêu cầu, người xác nhận, phiên bản, giả định và quan hệ truy vết tới kiểm thử.

### Bẫy 5. Kiểm thử triển khai thay vì kiểm thử hợp đồng

Nếu kiểm thử mặc định hệ thống “bắt buộc gọi hàm `lock_class()`” nhưng yêu cầu chỉ là không vượt sức chứa, bộ kiểm thử sẽ cản trở các thiết kế hợp lệ khác.

**Cách sửa:** kiểm thử mức chấp nhận nên kiểm tra trạng thái và hành vi có thể quan sát; kiểm thử cơ chế nội bộ đặt ở lớp phù hợp và gắn với quyết định kỹ thuật đã chọn.

### Bẫy 6. Quên chi phí để giữ ràng buộc ở nhiều máy

Một điều kiện đúng trong hàm Python đơn lẻ không có nghĩa là sẽ đúng khi nhiều tiến trình cùng cập nhật dữ liệu. Mạng có độ trễ và có thể thất bại; hệ điều hành có thể dừng tiến trình bất ngờ; cơ sở dữ liệu có các mức cô lập khác nhau.

**Cách sửa:** mô tả bất biến ở cấp hệ thống, kiểm tra giới hạn của cơ chế đồng bộ, giao dịch và hành vi khi retry.

## 13. Bài tập thực hành có đáp án phân tích

### Bài tập 1 — Phân loại phát biểu

Một nhóm phát triển hệ thống quản lý bài học ghi lại:

1. Mỗi bài học phải có mã định danh duy nhất.
2. Mã bài học được tra cứu bằng bảng băm.
3. Giao diện cần phản hồi trong ngưỡng đã xác nhận dưới mức tải kiểm thử.
4. Ứng dụng có thể dùng React hoặc Vue.
5. Dữ liệu phải tương thích với API do hệ thống đối tác quy định.
6. Số người dùng đồng thời dự kiến vào khoảng 200, chưa có số liệu đo.

**Gợi ý đáp án:** (1) yêu cầu về dữ liệu; (2) lựa chọn cấu trúc dữ liệu; (3) yêu cầu chất lượng nếu có mức đo cụ thể và đã được xác nhận; (4) tập lựa chọn thiết kế đang được cho phép; (5) ràng buộc tích hợp; (6) giả định phải kiểm chứng. Nếu React hoặc Vue là những công nghệ duy nhất được cho phép theo tiêu chuẩn đã phê duyệt, giới hạn này cũng trở thành ràng buộc.

### Bài tập 2 — Viết lại yêu cầu mơ hồ

Đề bài: “Hệ thống cần tìm được khóa học rất nhanh.” Hãy chỉ ra ít nhất bốn thông tin còn thiếu trước khi có thể kiểm thử.

**Gợi ý đáp án:** định nghĩa tìm theo mã hay từ khóa; số bản ghi; số yêu cầu đồng thời/giây; ngưỡng độ trễ; phân vị hoặc chỉ số đo; môi trường phần cứng; vị trí đo từ API hay giao diện; cách xử lý truy vấn không có kết quả. Không có các thông tin này, khó kết luận một giải pháp đã đáp ứng mục tiêu.

### Bài tập 3 — Yêu cầu hay giải pháp?

Đề bài: “Hệ thống không được mất đăng ký đã thông báo thành công khi tiến trình ứng dụng khởi động lại, nên phải dùng Kafka.”

**Gợi ý đáp án:** vế đầu là một yêu cầu về **độ bền dữ liệu trong phạm vi sự cố đã nêu**. Vế sau là một **đề xuất thiết kế** chưa có đủ lập luận: lưu giao dịch trên cơ sở dữ liệu bền vững hoặc cơ chế khác cũng có thể đáp ứng. Nếu kiến trúc hiện hữu buộc dùng Kafka, phải dẫn nguồn và ghi ràng buộc này tách biệt.

### Bài tập 4 — Phát hiện thiếu đặc tả

Đề bài: “Khi một học viên đã đăng ký, lần bấm nút tiếp theo phải báo đã đăng ký.” Hãy xem xét yêu cầu này khi học viên hủy rồi đăng ký lại, hoặc khi yêu cầu đầu tiên thành công nhưng phản hồi bị mất.

**Gợi ý đáp án:** cần định nghĩa đăng ký *hiệu lực*, trạng thái hủy, quy tắc thử lại và hậu điều kiện. “Báo đã đăng ký” là hành vi giao diện cụ thể; bất biến quan trọng hơn là **không tạo hai đăng ký hiệu lực trùng** và xử lý nhất quán các kết quả đã được cam kết.

### Bài tập 5 — Chọn phương án theo ràng buộc

Đề bài: tra cứu một mã trong danh sách nhỏ có 30 phần tử, rất ít thay đổi, mỗi phiên chỉ tra một lần. Có bắt buộc dùng bảng băm để đạt \(O(1)\) trung bình không?

**Gợi ý đáp án:** không. Nếu yêu cầu chỉ là trả kết quả đúng và mức độ trễ chấp nhận được, duyệt tuyến tính có thể đơn giản và đủ tốt. Tạo bảng băm phát sinh chi phí xây dựng và bộ nhớ; nếu số lần tra cứu tăng mạnh, việc đánh giá có thể đổi. Ký hiệu độ phức tạp không tự biến một lựa chọn thành yêu cầu bắt buộc.

### Bài tập 6 — Tìm mâu thuẫn

Đề bài: hai bộ phận cùng đưa ra yêu cầu “Đăng ký phải được xác nhận thành công ngay khi người dùng bấm nút, kể cả mất mạng” và “Không bao giờ được xác nhận thành công nếu máy chủ trung tâm chưa ghi nhận giao dịch”. Có thể thực hiện đồng thời theo nghĩa đen không?

**Gợi ý đáp án:** khi hoàn toàn không có kết nối và máy chủ chưa ghi nhận, hai phát biểu mâu thuẫn với nhau. Cần thỏa thuận lại cách biểu diễn kết quả, chẳng hạn trạng thái “đã ghi nhận yêu cầu tại thiết bị, chờ đồng bộ” khác với “đã đăng ký thành công trên hệ thống trung tâm”. Phân biệt các trạng thái nghiệp vụ là bước xác định đặc tả, trước khi chọn cơ chế đồng bộ.

## 14. Mẫu rà soát trước khi bắt đầu lập trình

Một bản rà soát nhỏ có thể dùng cho hầu hết bài toán:

~~~text
[ ] Tôi hiểu ai là người dùng và kết quả họ cần.
[ ] Tôi đã tách hành vi bắt buộc khỏi ý tưởng triển khai.
[ ] Các ràng buộc có nguồn và phạm vi áp dụng rõ ràng.
[ ] Các giả định chưa kiểm chứng được ghi riêng.
[ ] Tôi đã xác định đầu vào, đầu ra và trường hợp biên.
[ ] Các tiền điều kiện, hậu điều kiện, bất biến quan trọng đã rõ.
[ ] Yêu cầu chất lượng có điều kiện đo và tiêu chí đạt.
[ ] Tôi biết hành vi khi lỗi, timeout, retry và truy cập đồng thời.
[ ] Tôi có ít nhất một cách kiểm thử mỗi yêu cầu quan trọng.
[ ] Tôi đã cân nhắc hơn một thiết kế nếu còn nhiều lựa chọn.
[ ] Quyết định thiết kế có lý do, đánh đổi và liên hệ với yêu cầu.
~~~

**Câu hỏi xuyên suốt** của bài học là: *“Nếu thay thuật toán, ngôn ngữ lập trình, cơ sở dữ liệu hoặc cách kết nối hệ thống mà hành vi và các ràng buộc đã được xác nhận vẫn giữ nguyên, điều gì thực sự đã thay đổi?”*

Thông thường, thứ thay đổi là **lựa chọn thiết kế**; thứ cần được giữ ổn định là **đặc tả đã thống nhất**. Trong khoa học máy tính, phân biệt rõ hai lớp này giúp ta chọn lời giải có cơ sở, chứng minh tính đúng bằng logic và bất biến, đánh giá độ phức tạp của thuật toán và kiểm chứng hành vi của chương trình trên môi trường hệ điều hành, mạng, cơ sở dữ liệu ngoài đời thực.
