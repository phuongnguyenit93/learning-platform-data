# Ràng buộc chức năng, tài nguyên, thời gian và môi trường thực thi

Một bài toán tin học không chỉ yêu cầu “tìm ra đáp án”. Lời giải còn phải **đúng với quy tắc nghiệp vụ**, **dùng tài nguyên trong giới hạn**, **đáp ứng tốc độ hoặc thời hạn cần thiết** và **chạy được ở môi trường thực tế**. Cùng một thuật toán có thể là lựa chọn tốt trên máy cá nhân nhưng không phù hợp trên thiết bị ít bộ nhớ; một chương trình cho ra kết quả đúng nhưng phản hồi sau 30 giây có thể không đáp ứng yêu cầu của dịch vụ trực tuyến.

Trong khoa học máy tính, việc xác định các ràng buộc là bước nối giữa **phát biểu bài toán**, **đặc tả có thể kiểm chứng**, **lựa chọn thuật toán/cấu trúc dữ liệu** và **thiết kế chương trình vận hành thực tế**. Bài này phân biệt bốn nhóm ràng buộc và trình bày cách viết, phân tích, kiểm thử và xử lý mâu thuẫn giữa chúng.

## 1. Từ phát biểu bài toán đến đặc tả có thể kiểm chứng

Xét yêu cầu: “Xây dựng chức năng đăng ký lớp học cho sinh viên, chạy nhanh và không bị lỗi khi nhiều người truy cập.”

Phát biểu này cho biết hướng giải quyết nhưng chưa đủ để lập trình và kiểm thử. “Đăng ký” có nghĩa gì nếu lớp đã đầy? Có cho đăng ký trùng không? “Nhanh” là bao nhiêu mili giây? “Nhiều người” là bao nhiêu yêu cầu mỗi giây? Chạy trên máy chủ nào, có cơ sở dữ liệu hay không?

Một **đặc tả (specification)** giúp làm rõ:

- **Đầu vào:** Dữ liệu, định dạng, miền giá trị, độ lớn và nguồn dữ liệu.
- **Đầu ra:** Kết quả, mã trạng thái, thay đổi trạng thái hệ thống và tác dụng phụ được phép.
- **Điều kiện và bất biến:** Điều phải đúng trước, trong hoặc sau khi xử lý.
- **Các giới hạn:** Nguồn lực được cấp, thời gian cho phép và môi trường được hỗ trợ.
- **Cách nghiệm thu:** Trường hợp kiểm thử hoặc phép đo cho biết yêu cầu đã được đáp ứng hay chưa.

Một cách viết gọn:

> **Bài toán = đầu vào + đầu ra + quy tắc đúng đắn + các ràng buộc + tiêu chí nghiệm thu.**

Đặc tả không nhất thiết là một tài liệu dài. Một bài toán thuật toán có thể chỉ cần vài dòng xác định kích thước đầu vào, kết quả, giới hạn thời gian và bộ nhớ. Một dịch vụ có nhiều người dùng có thể cần hợp đồng API, quy tắc dữ liệu, mô hình tải, môi trường triển khai và phương án xử lý lỗi.

### 1.1. Bốn nhóm ràng buộc chính

| Nhóm | Trả lời câu hỏi | Ví dụ cụ thể | Cách kiểm chứng điển hình |
| --- | --- | --- | --- |
| **Chức năng** | Hệ thống phải làm gì và điều gì không được vi phạm? | Không ghi hai lượt đăng ký cho cùng sinh viên trong cùng lớp; không vượt quá số chỗ | Kiểm thử đầu vào/đầu ra, bất biến dữ liệu, kiểm thử đồng thời |
| **Tài nguyên** | Có thể tiêu thụ bao nhiêu CPU, RAM, dung lượng, kết nối, băng thông? | Một tiến trình ứng dụng dùng tối đa 512 MiB RAM | Đo tài nguyên trong tải quy định, thử giới hạn và quan sát |
| **Thời gian** | Phải hoàn tất hoặc phản hồi trước khi nào, dưới tải nào? | 95% yêu cầu đăng ký phản hồi trong 250 ms ở mức 100 yêu cầu/giây | Đo độ trễ, thông lượng, deadline và tỷ lệ lỗi |
| **Môi trường thực thi** | Chương trình phải chạy trong điều kiện phần cứng, phần mềm, mạng, quyền và dữ liệu nào? | Linux x86-64, Python 3.12, PostgreSQL 16, mạng riêng giữa ứng dụng và DB | Kiểm thử tương thích, triển khai và chạy trên môi trường mục tiêu |

Các nhóm có **quan hệ chặt chẽ**. Giới hạn RAM ảnh hưởng cấu trúc dữ liệu; giới hạn độ trễ ảnh hưởng chiến lược truy vấn; hệ quản trị cơ sở dữ liệu ảnh hưởng cách đảm bảo giao dịch đồng thời. Việc phân loại giúp suy luận và phân công, nhưng một yêu cầu có thể thuộc nhiều góc nhìn. Ví dụ “không mất đăng ký đã xác nhận khi máy chủ khởi động lại” vừa là yêu cầu đúng đắn về trạng thái bền vững, vừa phụ thuộc cơ chế lưu trữ và môi trường vận hành.

### 1.2. Phân biệt yêu cầu, ràng buộc, giả định và mục tiêu

- **Yêu cầu:** Điều cần đáp ứng để giải bài toán, chẳng hạn “cho phép hủy đăng ký trước hạn”.
- **Ràng buộc:** Điều kiện giới hạn hoặc bắt buộc khi giải, chẳng hạn “không vượt quá 60 chỗ” hoặc “chỉ được dùng 512 MiB RAM”. Một yêu cầu cũng có thể được diễn đạt thành ràng buộc.
- **Giả định:** Điều tạm coi là đúng, chẳng hạn “mỗi yêu cầu đến từ người dùng đã xác thực”. Giả định phải được ghi rõ và xác nhận; nếu sai, lời giải có thể không đúng.
- **Mục tiêu tối ưu:** Điều muốn làm tốt hơn, chẳng hạn “giảm chi phí vận hành” hoặc “giảm độ trễ trung bình”. Mục tiêu tối ưu có thể phải nhường chỗ cho các ràng buộc bắt buộc.

Không nên thay điều kiện nghiệm thu bằng tính từ mơ hồ như “nhanh”, “ổn định”, “ít tài nguyên”, “tương thích mọi nền tảng”. Chúng phải được làm rõ bằng đơn vị, phạm vi, dữ liệu và phương pháp đo.

## 2. Ràng buộc chức năng: xác định điều gì được coi là đúng

**Ràng buộc chức năng** mô tả hành vi được phép, đầu ra mong đợi và các điều kiện hệ thống không được vi phạm. Chúng thường xuất phát từ quy tắc nghiệp vụ, cấu trúc dữ liệu và hợp đồng giao tiếp giữa các thành phần.

Với chức năng đăng ký lớp học, ta cần xác định tối thiểu:

1. Mỗi lớp có mã định danh và sức chứa là số nguyên không âm.
2. Mỗi sinh viên có mã định danh hợp lệ và chỉ được đăng ký một lần cho mỗi lớp.
3. Không nhận thêm đăng ký khi lớp đã đủ chỗ.
4. Đăng ký hợp lệ làm tăng số lượt đăng ký đang hoạt động đúng một đơn vị.
5. Yêu cầu không hợp lệ hoặc bị từ chối không làm thay đổi trạng thái đăng ký.
6. Hai yêu cầu đồng thời phải được xử lý sao cho các quy tắc trên vẫn đúng.
7. Hệ thống trả mã kết quả đủ rõ để bên gọi biết đã đăng ký, đã đăng ký trước đó, hết chỗ hay dữ liệu không hợp lệ.

### 2.1. Tiền điều kiện, hậu điều kiện và bất biến

Để mô tả chính xác, đặt:

- \(C\): sức chứa của một lớp, là số nguyên không âm.
- \(S\): tập mã sinh viên đang đăng ký lớp đó.
- \(x\): mã sinh viên gửi yêu cầu đăng ký.
- \(S'\): tập mã sau khi yêu cầu hoàn tất.

**Tiền điều kiện (precondition)** là điều cần đúng khi áp dụng một thao tác đã định nghĩa, ví dụ lớp tồn tại, mã lớp hợp lệ và người yêu cầu đã được xác thực, có quyền đăng ký. Khi đầu vào không đáp ứng tiền điều kiện, hợp đồng phải xác định phản hồi; không nên để chương trình tự phát sinh trạng thái không rõ ràng.

**Bất biến (invariant)** là điều phải luôn giữ đúng tại các thời điểm có thể quan sát theo mô hình giao dịch:

\[
0 \leq |S| \leq C.
\]

Vì \(S\) là một tập hợp, một mã sinh viên không thể xuất hiện hai lần trong *mô hình*. Khi triển khai bằng bảng cơ sở dữ liệu, ta cần ràng buộc duy nhất tương ứng; chỉ viết “dữ liệu là tập hợp” trong tài liệu không tự ngăn được bản ghi trùng.

**Hậu điều kiện (postcondition)** mô tả trạng thái sau thao tác:

- Nếu \(x\notin S\) và \(|S|<C\), kết quả là **ENROLLED**, với \(S'=S\cup\{x\}\).
- Nếu \(x\in S\), kết quả là **ALREADY_ENROLLED**, với \(S'=S\).
- Nếu \(x\notin S\) và \(|S|=C\), kết quả là **FULL**, với \(S'=S\).
- Nếu yêu cầu không hợp lệ hoặc không được phép, kết quả là lỗi tương ứng, với \(S'=S\).

Một chi tiết quan trọng là thứ tự kiểm tra: xác thực và phân quyền phải được xử lý trước khi tiết lộ thông tin nhạy cảm; điều kiện “đã đăng ký” có thể được kiểm tra trước “lớp đầy” nếu hợp đồng quy định yêu cầu lặp lại trả **ALREADY_ENROLLED**. Tập hợp ví dụ ở trên giả định chỉ xét đăng ký đang hoạt động; nếu có trạng thái chờ, đã hủy, đã chuyển lớp, cần đặc tả thêm.

### 2.2. Các trường hợp biên dễ bị bỏ sót

| Trường hợp | Câu hỏi đặc tả phải trả lời |
| --- | --- |
| Sức chứa bằng 0 | Có luôn từ chối đăng ký mới không? |
| Lớp còn đúng một chỗ | Ai được nhận nếu có hai yêu cầu đồng thời? |
| Sinh viên gửi lại yêu cầu do mất mạng | Có tạo thêm bản ghi hay tăng số lượng hai lần không? |
| Mã sinh viên có chữ thường, khoảng trắng hoặc Unicode lạ | Bị từ chối hay được chuẩn hóa theo quy tắc nào? |
| Lớp bị xóa trong khi đang đăng ký | Phản hồi và trạng thái giao dịch được xử lý thế nào? |
| Yêu cầu thất bại sau khi ghi một phần | Có hoàn tác được không, kết quả trả về có chính xác không? |
| Người dùng không có quyền | Có lộ thông tin lớp hoặc danh sách sinh viên không? |

Những tình huống này làm rõ rằng đặc tả chức năng cần xét **đầu vào, trạng thái, lỗi và tính đồng thời**, không chỉ một kịch bản thành công.

### 2.3. Mô hình hóa bằng hàm thuần trước khi xét lưu trữ

Để học và kiểm chứng quy tắc cơ bản, có thể viết một hàm Python không thay đổi tập đầu vào:

~~~python
import re

def decide_enrollment(
    student_id: str,
    enrolled_ids: set[str],
    capacity: int,
) -> str:
    """Chỉ quyết định trạng thái, không ghi dữ liệu."""
    if capacity < 0:
        raise ValueError("Sức chứa phải không âm")

    if not isinstance(student_id, str) or not re.fullmatch(
        r"SV[0-9]{6}", student_id
    ):
        return "INVALID_ID"

    if student_id in enrolled_ids:
        return "ALREADY_ENROLLED"

    if len(enrolled_ids) >= capacity:
        return "FULL"

    return "CAN_ENROLL"


members = {"SV000001", "SV000002"}

assert decide_enrollment("SV000003", members, 3) == "CAN_ENROLL"
assert decide_enrollment("SV000002", members, 3) == "ALREADY_ENROLLED"
assert decide_enrollment("SV000003", members, 2) == "FULL"
assert decide_enrollment("abc", members, 3) == "INVALID_ID"
assert members == {"SV000001", "SV000002"}  # Không thay đổi dữ liệu.
~~~

Ở đây, định dạng SV và sáu chữ số ASCII là **một giả định minh họa** cho đầu vào. Mã thực tế của tổ chức có thể dùng quy tắc khác. Hàm cũng **không thực hiện xác thực, không ghi DB và không bảo đảm an toàn khi hai yêu cầu đồng thời**. Nó chỉ thể hiện phần quyết định có thể kiểm thử đơn lẻ. Điều này giúp phân biệt giữa mô hình chức năng và chương trình hoàn chỉnh.

## 3. Ràng buộc tài nguyên: giới hạn chi phí tính toán và lưu trữ

Một giải pháp đúng về mặt logic vẫn có thể thất bại nếu yêu cầu nhiều tài nguyên hơn môi trường cho phép. Các loại tài nguyên thường gặp gồm:

| Tài nguyên | Đơn vị/đại lượng có thể đo | Ví dụ ràng buộc |
| --- | --- | --- |
| Bộ nhớ chính (RAM) | MiB, GiB, bộ nhớ cực đại mỗi tiến trình | Tiến trình xử lý không vượt 512 MiB RAM |
| CPU | Số lõi/vCPU, thời gian CPU, mức sử dụng | Có một vCPU dành cho tiến trình ứng dụng |
| Lưu trữ | Dung lượng byte, số lượng bản ghi, tốc độ I/O | Chỉ lưu tệp tạm tổng cộng tối đa 2 GiB |
| Mạng | Dung lượng truyền, thông lượng, số kết nối, giới hạn gói tin | Mỗi yêu cầu chỉ có payload tối đa 1 MiB |
| Kết nối và tác vụ đồng thời | Số kết nối DB, luồng, tiến trình, hàng đợi | Nhóm kết nối DB có tối đa 20 kết nối |
| Dịch vụ bên ngoài | Giới hạn số lần gọi API, quota | Tối đa 50 lần gọi API/giây |

Không phải mọi tài nguyên đều có cùng đơn vị. **MB** thường được hiểu là \(10^6\) byte, còn **MiB** bằng \(2^{20}\) byte; ghi rõ đơn vị để tránh sai lệch. “RAM tối đa 512 MiB” cũng cần xác định áp dụng cho một tiến trình, một container hay toàn hệ thống, và đo theo chỉ số nào.

### 3.1. Phân tích độ phức tạp trước khi đo thực tế

Trong khoa học máy tính, thường dùng:

- **Độ phức tạp thời gian** \(T(n)\): lượng công việc tính toán theo kích thước đầu vào \(n\).
- **Độ phức tạp không gian** \(M(n)\): bộ nhớ phụ hoặc tổng bộ nhớ, tùy quy ước phân tích; phải nói rõ.
- **Big-O:** Cách mô tả cận trên về tốc độ tăng theo \(n\), thường bỏ qua hằng số và các hạng tăng chậm hơn khi xét quy mô lớn.

Ví dụ, tìm một mã trong mảng chưa sắp xếp thường cần \(O(n)\) phép so sánh ở trường hợp xấu. Nếu tạo một tập hợp dựa trên bảng băm, việc xây tập hợp thường có chi phí kỳ vọng \(O(n)\) và dùng \(O(n)\) bộ nhớ phụ; mỗi lần kiểm tra thành viên thường \(O(1)\) trung bình, nhưng không được coi là bảo đảm tuyệt đối trong mọi trường hợp.

Nếu kiểm tra \(q\) lần trên cùng dữ liệu, mô hình chi phí đơn giản là:

\[
T_{\text{quét}}(n,q)=O(qn), \qquad
T_{\text{băm}}(n,q)=O(n+q)\ \text{trung bình}.
\]

Với \(q\) nhỏ, tạo cấu trúc bổ sung có thể không đáng. Với \(q\) lớn, đánh đổi thêm RAM để giảm công tìm kiếm thường hợp lý. Đây là ví dụ **ràng buộc tài nguyên tương tác với quyết định chọn thuật toán**.

### 3.2. Độ phức tạp không thay thế phép đo

Hai thuật toán cùng \(O(n)\) vẫn có thể khác nhau lớn về hằng số, cách truy cập bộ nhớ, hiệu ứng cache và chi phí gọi hàm. Một chương trình dùng 100.000 phần tử không thể lấy “100.000 × kích thước dữ liệu thô” làm ước lượng RAM cuối cùng nếu mỗi phần tử còn có metadata, con trỏ, bảng băm và chi phí bộ cấp phát.

Một quy trình hợp lý:

1. Ước tính kích thước đầu vào hiện tại và mức tăng dự kiến.
2. Phân tích \(T(n)\), \(M(n)\) và tài nguyên của từng thành phần.
3. Đo trên dữ liệu đại diện: cả trường hợp bình thường và trường hợp lớn/bất lợi.
4. Theo dõi **mức đỉnh**, không chỉ mức trung bình; ví dụ RAM tăng đột ngột khi đọc toàn bộ tệp vào bộ nhớ.
5. Dành biên độ an toàn cho runtime, thư viện, kết nối, hệ điều hành và biến động tải.

**Ví dụ nhập dữ liệu:** Nếu được cấp 256 MiB RAM mà tệp CSV có thể dài 1 GiB, cách đọc toàn bộ tệp rồi mới xử lý có nguy cơ vượt giới hạn. Đọc từng dòng hoặc theo lô cho phép giảm bộ nhớ phụ, với điều kiện thuật toán xử lý phù hợp. Tuy nhiên, nếu phải sắp xếp toàn bộ dữ liệu, có thể cần sắp xếp ngoài bộ nhớ (external sort), tệp tạm và nhiều lượt I/O; lúc đó dung lượng đĩa và thời gian cũng trở thành ràng buộc.

### 3.3. Tài nguyên có tính cạnh tranh

Trên máy chủ, một tiến trình có thể chia sẻ CPU, đĩa và mạng với các tiến trình khác. Tăng số luồng không có nghĩa thông lượng luôn tăng: khóa đồng bộ, tranh chấp tài nguyên, số kết nối DB giới hạn và chuyển đổi ngữ cảnh có thể làm hệ thống chậm hơn.

Với ứng dụng đăng ký lớp, số kết nối DB tối đa 20 là một ràng buộc cần tính đến khi đặt mục tiêu 100 yêu cầu/giây. Nếu mỗi giao dịch giữ kết nối quá lâu, hàng đợi sẽ tăng dù CPU ứng dụng còn trống. Giải pháp phải xem xét tài nguyên **toàn đường đi**, không chỉ một đoạn mã.

## 4. Ràng buộc thời gian: khi nào và nhanh đến mức nào?

“Thời gian” trong đặc tả có thể chỉ nhiều khái niệm khác nhau. Cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Thời gian chạy thuật toán | Lượng công tính toán, thường mô tả bằng \(T(n)\) | Quét danh sách \(O(n)\) |
| Độ trễ (latency) | Thời gian từ lúc nhận một yêu cầu đến lúc có kết quả theo điểm đo được chọn | Yêu cầu API hoàn tất trong 250 ms |
| Thông lượng (throughput) | Số yêu cầu hoặc lượng dữ liệu hoàn tất trong một đơn vị thời gian | 100 yêu cầu/giây |
| Deadline | Hạn phải hoàn tất tính từ sự kiện hoặc mốc thời gian quy định | Phản hồi điều khiển trong 20 ms |
| Timeout | Khoảng chờ tối đa trước khi coi một thao tác đã quá hạn chờ | Dừng chờ dịch vụ bên ngoài sau 2 giây |
| Thời hạn nghiệp vụ | Mốc thời gian theo quy định hệ thống | Đóng đăng ký lúc 23:59 theo múi giờ được xác định |

**Độ phức tạp** và **độ trễ** không đồng nghĩa. \(O(n\log n)\) không cho biết chính xác số mili giây; độ trễ thực còn gồm hàng đợi, hệ điều hành, truy cập bộ nhớ, đĩa, mạng, dịch vụ phụ thuộc và tải hệ thống.

### 4.1. Viết mục tiêu thời gian đo được

Yêu cầu “API phải nhanh” chưa đủ. Một đặc tả có thể viết:

> Trong bài kiểm thử tải kéo dài 10 phút với 100 yêu cầu đăng ký/giây và tập dữ liệu đại diện, **ít nhất 95% yêu cầu hoàn tất trong 250 ms** tính tại cổng API từ lúc nhận đủ yêu cầu đến khi gửi xong phản hồi; tỷ lệ phản hồi lỗi do hệ thống không vượt 0,1%.

Ví dụ này cần được bổ sung chi tiết tải, phần trăm thao tác đăng ký thành công, trùng, hết chỗ, cấu hình môi trường và cách đo. Các giá trị ở đây là **mục tiêu giả định để minh họa**, không phải chuẩn chung cho mọi dịch vụ.

Tại sao dùng phân vị? Nếu 99 yêu cầu mất 50 ms và một yêu cầu mất 10 giây, thời gian trung bình có thể che khuất trải nghiệm tệ của một số người dùng. Phân vị **p95** là ngưỡng mà khoảng 95% quan sát có độ trễ bằng hoặc thấp hơn, theo cách tính phân vị đã chọn. **p99** làm nổi bật phần đuôi trễ hơn nhưng cần đủ số mẫu để đo ổn định. Cần xác định đo tại client hay server và có bao gồm thời gian xếp hàng hay không.

### 4.2. Giới hạn mềm và giới hạn cứng

- **Thời gian mềm (soft deadline):** Trễ hạn làm giảm chất lượng dịch vụ nhưng không nhất thiết khiến kết quả hoàn toàn vô giá trị; ví dụ trang tìm kiếm phản hồi chậm.
- **Thời gian cứng (hard deadline):** Trễ hạn được xem là thất bại về yêu cầu hệ thống; thường gặp ở một số hệ thống điều khiển thời gian thực.

Một yêu cầu deadline cứng cần phân tích **thời gian thực thi tệ nhất**, khả năng lập lịch, gián đoạn và môi trường hỗ trợ bảo đảm thời gian. Không thể chỉ đo thời gian trung bình trên laptop rồi kết luận đáp ứng deadline cứng. Một hệ điều hành đa dụng, các thao tác mạng và dịch vụ đám mây có biến động khó dự đoán; yêu cầu thời gian thực nghiêm ngặt cần kiến trúc và kiểm chứng thích hợp.

### 4.3. Timeout, retry và trùng lặp

Nếu ứng dụng gửi yêu cầu đăng ký nhưng bị timeout, điều đó **không chứng minh** giao dịch đã thất bại. Máy chủ có thể đã ghi nhận đăng ký nhưng phản hồi bị mất trên đường mạng. Gửi lại vô điều kiện có thể tạo kết quả trùng hoặc sai nếu dịch vụ không được thiết kế để xử lý lặp.

Vì vậy, đặc tả có thể yêu cầu **khóa định danh yêu cầu (idempotency key)** hoặc cơ chế tương đương để nhận biết các lần gửi lại cùng thao tác. Phía server phải lưu và kiểm tra khóa theo quy tắc nhất quán, không chỉ dựa vào khả năng client nhớ trạng thái. Mặt khác, tự động retry không giới hạn có thể làm hệ thống quá tải; cần giới hạn số lần, khoảng lùi chờ và điều kiện được phép retry.

### 4.4. Đặt ngân sách thời gian theo thành phần

Giả sử mục tiêu phản hồi phía server là 250 ms. Có thể phân tích:

~~~text
Nhận, xác thực và phân quyền    25 ms
Chờ kết nối / chờ hàng đợi      35 ms
Truy vấn và giao dịch DB        120 ms
Xử lý nghiệp vụ                20 ms
Tạo và gửi phản hồi            20 ms
Biên độ dự phòng               30 ms
--------------------------------------
Tổng ngân sách                250 ms
~~~

Đây là **bản phân bổ minh họa để điều tra và thiết kế**, không bảo đảm thực tế. Các bước có thể chồng lấn, có biến động và không nhất thiết đạt phân vị tương ứng với tổng thể. Phải đo độ trễ đầu-cuối dưới tải quy định. Nếu một truy vấn DB thường kéo dài hơn ngân sách, lựa chọn thuật toán, chỉ mục, giao dịch và cấu hình hạ tầng đều cần xem lại.

## 5. Ràng buộc môi trường thực thi: chương trình chạy ở đâu và phụ thuộc vào gì?

**Môi trường thực thi** là tập điều kiện mà chương trình phụ thuộc để hoạt động đúng. Một chương trình có thể qua hết kiểm thử trên máy phát triển nhưng lỗi sau triển khai vì hệ điều hành, phiên bản thư viện, kiểu dữ liệu, quyền truy cập hoặc đặc tính mạng khác nhau.

### 5.1. Các lớp của môi trường

| Lớp | Điều cần mô tả | Lỗi thường gặp nếu bỏ sót |
| --- | --- | --- |
| Phần cứng / kiến trúc | CPU, x86-64/ARM64, bộ nhớ, thiết bị chuyên dụng | Phụ thuộc mã máy hoặc lệnh không được hỗ trợ |
| Hệ điều hành | Linux/Windows, phiên bản, tiến trình, hệ tệp, quyền | Sai đường dẫn; phân biệt chữ hoa/thường khác nhau; không đủ quyền ghi |
| Runtime và công cụ | Python/JVM/Node, phiên bản, gói thư viện | API bị thay đổi; dependency không tương thích |
| Cơ sở dữ liệu | DBMS, phiên bản, schema, chỉ mục, giao dịch, collation | Truy vấn khác hành vi; lỗi mã hóa; race condition |
| Mạng và giao thức | DNS, TLS, proxy, tường lửa, cổng, timeout | Không kết nối được, chứng chỉ lỗi, dịch vụ ngoài bị chặn |
| Cấu hình triển khai | Biến môi trường, secrets, địa chỉ dịch vụ, vùng triển khai | Kết nối nhầm nơi, lộ thông tin, thiếu tham số |
| Dữ liệu / ngôn ngữ | UTF-8, chuẩn hóa Unicode, locale, timezone, đơn vị | So sánh chuỗi sai, nhầm thời điểm, lỗi số thập phân |
| Giới hạn nền tảng | Container, bộ nhớ, chính sách khởi động, filesystem | Tiến trình bị dừng, không có đĩa ghi bền, khởi động chậm |

Ví dụ hai tệp **Student.csv** và **student.csv** có thể được hệ tệp xem là hai tên khác nhau hoặc tương đương tùy môi trường. Phần mềm không nên dựa vào quy tắc tên tệp chưa được xác nhận. Tương tự, thời gian “ngày 01/04 lúc 00:00” thiếu múi giờ có thể gây sai hạn đăng ký khi người dùng và máy chủ ở các vùng khác nhau.

### 5.2. Ví dụ hợp đồng môi trường

Đối với dịch vụ đăng ký lớp học minh họa:

~~~text
Hệ điều hành máy chủ ứng dụng: Linux x86-64
Runtime: Python 3.12
Cơ sở dữ liệu: PostgreSQL 16
Mã hóa văn bản: UTF-8
Thời gian lưu trữ: UTC; múi giờ hiển thị theo người dùng
Kết nối ứng dụng - DB: trong mạng được kiểm soát
Quyền: tài khoản ứng dụng chỉ có quyền DB cần thiết
Tài nguyên: 1 vCPU và tối đa 512 MiB RAM cho mỗi instance ứng dụng
Lưu trữ bền: dữ liệu đăng ký nằm ở DB, không dựa vào RAM của instance
~~~

Các phiên bản và thông số trên chỉ là **ví dụ của một môi trường mục tiêu giả định**. Khi xây dựng sản phẩm thực, phải xác định rõ nền tảng mà tổ chức thực sự cấp. Cũng cần phân biệt môi trường **phát triển**, **kiểm thử** và **sản xuất**; một tính năng “chạy trên máy tôi” chưa có nghĩa đáp ứng môi trường đích.

### 5.3. Các phụ thuộc ẩn cần kiểm soát

- **Đồng hồ:** Dùng thời gian có múi giờ cho các mốc nghiệp vụ, cân nhắc đồng hồ đơn điệu cho đo khoảng thời gian; không giả định đồng hồ các máy đồng bộ hoàn hảo.
- **Lưu trữ:** Dữ liệu trong RAM hay ổ tạm container có thể mất khi tiến trình/instance khởi động lại; yêu cầu lưu bền phải có giải pháp phù hợp.
- **Mã hóa và so sánh:** Unicode có nhiều cách biểu diễn ký tự trông giống nhau; quy tắc chuẩn hóa và so sánh cần thống nhất với yêu cầu nghiệp vụ.
- **Đồng thời:** Hai tiến trình độc lập không chia sẻ một khóa trong bộ nhớ; nếu cần bảo toàn bất biến toàn hệ thống, phải dùng cơ chế đồng bộ thích hợp với nơi lưu trạng thái.
- **Bảo mật:** Giả định “máy chủ trong mạng nội bộ thì được tin cậy” có thể làm thiếu xác thực và phân quyền. Các ranh giới tin cậy cần được định nghĩa.
- **Tương thích:** Khóa phiên bản thư viện hoặc xác định khoảng phiên bản hỗ trợ và kiểm tra tương thích khi cập nhật.

## 6. Một đặc tả hoàn chỉnh: dịch vụ đăng ký lớp học

Sau khi phân loại các ràng buộc, ta có thể viết một bản đặc tả ngắn với các mục có thể nghiệm thu.

### 6.1. Mô tả và phạm vi

**Mục đích:** Cho phép sinh viên đã xác thực đăng ký một lớp đang mở, hiển thị kết quả rõ ràng và giữ số lượt đăng ký đang hoạt động trong giới hạn sức chứa.

**Trong phạm vi:** Gửi yêu cầu đăng ký, kiểm tra trạng thái và chống ghi nhận trùng trong một lớp.

**Ngoài phạm vi của ví dụ:** Thanh toán, xếp hàng chờ, học phí, ưu tiên sinh viên và đăng ký nhiều lớp theo lô. Đưa phạm vi ra ngoài không có nghĩa các yêu cầu ấy không quan trọng; chúng cần đặc tả riêng nếu xuất hiện trong hệ thống thực.

### 6.2. Bảng yêu cầu có tiêu chí nghiệm thu

| ID | Nhóm | Phát biểu yêu cầu | Tiêu chí nghiệm thu |
| --- | --- | --- | --- |
| F-01 | Chức năng | Sinh viên hợp lệ được đăng ký lớp đang mở khi còn chỗ | Trả **ENROLLED**, có đúng một bản ghi đăng ký đang hoạt động |
| F-02 | Chức năng | Mỗi cặp (class_id, student_id) có tối đa một đăng ký đang hoạt động | Thử yêu cầu lặp và đồng thời; không xuất hiện bản ghi trùng |
| F-03 | Chức năng | Số lượt đăng ký đang hoạt động không vượt sức chứa | Với lớp còn một chỗ, hai yêu cầu đồng thời không làm vượt chỗ |
| F-04 | Chức năng | Lỗi đầu vào hoặc thiếu quyền không ghi dữ liệu | Trả mã lỗi phù hợp; đối chiếu trạng thái trước/sau bằng nhau |
| R-01 | Tài nguyên | Mỗi instance ứng dụng không dùng quá 512 MiB RAM | Theo dõi đỉnh RAM trong bài thử tải và thử trường hợp biên quy định |
| R-02 | Tài nguyên | Mỗi instance có tối đa 20 kết nối DB | Đo số kết nối đang mở trong suốt bài thử |
| T-01 | Thời gian | p95 độ trễ API không quá 250 ms tại 100 yêu cầu/giây | Thử tải 10 phút trên môi trường và dữ liệu đã mô tả; xác nhận cách đo |
| T-02 | Thời gian | Yêu cầu xử lý chậm có cơ chế timeout đã định nghĩa | Thử tình huống DB không phản hồi; không ghi nhận sai trạng thái |
| E-01 | Môi trường | Triển khai trên Linux x86-64 và Python 3.12 | Chạy kiểm thử tích hợp và khởi động dịch vụ trong môi trường đích |
| E-02 | Môi trường | Dữ liệu được lưu bền trong PostgreSQL 16 | Sau khi khởi động lại instance ứng dụng, dữ liệu đã xác nhận vẫn truy xuất được |

Những giá trị ở bảng là **bộ yêu cầu mẫu**, được chọn để minh họa cách đặc tả. Để nghiệm thu trong dự án thật, cần chốt thêm tỷ lệ loại yêu cầu, kích thước cơ sở dữ liệu, cấu hình DB, tỷ lệ lỗi được tính, điểm đo, cách thống kê RAM và cách tạo tải đồng thời.

### 6.3. Hợp đồng yêu cầu và phản hồi

Ví dụ về thông điệp ứng dụng:

~~~json
{
  "class_id": "CS101-A",
  "student_id": "SV000123",
  "request_id": "req-8c42d"
}
~~~

Kết quả thành công minh họa:

~~~json
{
  "status": "ENROLLED",
  "class_id": "CS101-A",
  "student_id": "SV000123"
}
~~~

Hợp đồng phải quy định cách ánh xạ trạng thái nghiệp vụ sang mã HTTP (nếu dùng HTTP), dữ liệu nào bắt buộc, cách xác thực, khả năng truy vết và quy tắc xử lý lại cùng **request_id**. Không nên ngầm cho rằng **student_id** trong body là bằng chứng người gửi có quyền thao tác trên mã ấy; server phải xác định danh tính từ cơ chế xác thực đáng tin cậy.

### 6.4. Bảo toàn bất biến khi đăng ký đồng thời

Mã xử lý đơn giản dưới đây **không đủ** khi có hai yêu cầu đồng thời:

~~~text
Nếu số chỗ còn lại > 0:
    Thêm một bản ghi đăng ký
~~~

Hai tiến trình có thể cùng quan sát “còn một chỗ”, rồi cả hai đều ghi đăng ký. Đây là trường hợp **race condition**: logic kiểm tra đúng khi chạy riêng lẻ, nhưng toàn hệ thống vẫn vi phạm bất biến.

Một chiến lược triển khai có thể dùng **giao dịch cơ sở dữ liệu**:

~~~text
BEGIN TRANSACTION

1. Xác thực quyền truy cập ở tầng thích hợp.
2. Khóa bản ghi lớp cần đăng ký trong phạm vi giao dịch.
3. Kiểm tra bản ghi đăng ký trùng dựa trên khóa duy nhất.
4. Nếu đã đăng ký: trả kết quả nhất quán, không tăng số chỗ.
5. Nếu đã đủ chỗ: từ chối, không ghi thay đổi.
6. Nếu còn chỗ: tạo đăng ký và cập nhật số chỗ đã dùng.
7. COMMIT tất cả thay đổi liên quan.

Nếu xảy ra lỗi: ROLLBACK và trả trạng thái phù hợp.
~~~

Thiết kế chi tiết còn phải quy định mức cô lập giao dịch, các ràng buộc DB, thứ tự khóa, cách retry và idempotency. Nếu mọi đường ghi cùng một lớp đều khóa và cập nhật cùng bản ghi theo giao thức nhất quán, các giao dịch sẽ được tuần tự hóa ở điểm quan trọng. Ràng buộc duy nhất ở DB giúp bảo vệ khỏi lỗi hoặc đường ghi khác. Không nên chỉ dựa vào khóa trong một instance ứng dụng vì có thể tồn tại nhiều instance.

### 6.5. Nối yêu cầu với phép kiểm chứng

Một bảng **truy vết (traceability)** giúp đảm bảo không có ràng buộc nào bị bỏ quên:

~~~text
F-03 (không vượt sức chứa)
    -> Bất biến |S| <= C
    -> Giao dịch đồng bộ + ràng buộc DB
    -> Kiểm thử đồng thời trên lớp còn 1 chỗ
    -> Kiểm tra dữ liệu sau khi hoàn tất các yêu cầu

T-01 (p95 <= 250 ms ở 100 req/s)
    -> Độ trễ API end-to-end ở điểm đo quy định
    -> Thiết kế DB, nhóm kết nối và kiểm soát tải
    -> Bài kiểm thử tải 10 phút, tập dữ liệu đại diện
    -> Báo cáo phân vị, thông lượng và lỗi

E-02 (lưu bền trong DB)
    -> Không phụ thuộc RAM của instance
    -> Lưu và xác nhận transaction
    -> Khởi động lại instance, truy vấn đăng ký
    -> Đối chiếu kết quả trước/sau khởi động
~~~

**Nghiệm thu đúng chức năng không thay thế kiểm thử tải**, và kiểm thử tải đạt không chứng minh chức năng chính xác. Mỗi ràng buộc cần một bằng chứng tương ứng; đôi khi một phép thử phục vụ nhiều yêu cầu.

## 7. Ràng buộc làm thay đổi lựa chọn thuật toán và cấu trúc dữ liệu

Cách giải tối ưu phụ thuộc vào ràng buộc, không chỉ vào phát biểu “tìm”, “sắp xếp” hoặc “đếm”.

| Bài toán | Điều kiện thay đổi | Lựa chọn có thể hợp lý | Đánh đổi cần kiểm tra |
| --- | --- | --- | --- |
| Kiểm tra mã tồn tại | Tra cứu ít, dữ liệu nhỏ | Duyệt danh sách | Không cần tạo cấu trúc phụ |
| Kiểm tra mã tồn tại | Tra cứu lặp lại rất nhiều, có RAM | Tập hợp/bảng băm trong bộ nhớ | Tốn thêm bộ nhớ; cần cập nhật nhất quán |
| Tra cứu mã trong DB | Dữ liệu lớn, nhiều yêu cầu | Khóa/chỉ mục thích hợp | Tốn dung lượng, tăng chi phí ghi |
| Xử lý tệp lớn | RAM nhỏ hơn kích thước tệp | Đọc streaming hoặc chia lô | Có thể khó xử lý phép toán cần dữ liệu toàn cục |
| Sắp xếp dữ liệu khổng lồ | Không chứa hết trong RAM | Sắp xếp ngoài bộ nhớ | Tốn I/O, tệp tạm và thời gian |
| Phản hồi API ít độ trễ | Truy vấn nhiều dịch vụ phụ thuộc | Cache hoặc thay đổi đường truy vấn khi phù hợp | Dữ liệu cũ, tính nhất quán và chi phí làm mới |
| Đăng ký chỗ giới hạn | Nhiều yêu cầu đồng thời | Giao dịch và cơ chế kiểm soát đồng thời | Tranh chấp khóa, hàng đợi và thông lượng |

Ví dụ một bảng băm có kiểm tra thành viên \(O(1)\) trung bình nhưng không tự động đáp ứng yêu cầu “không vượt quá 512 MiB”. Tập hợp các mã lưu trong RAM còn có thể bị phân tán giữa nhiều instance; nếu dữ liệu là trạng thái nghiệp vụ cần lưu bền và đồng bộ, DB hoặc kho trạng thái chia sẻ với cơ chế nhất quán thích hợp có thể cần thiết.

Lựa chọn kỹ thuật vì vậy phải dựa trên **mô hình thao tác, kích thước, nguồn lực, độ đồng thời, tính đúng và môi trường**, chứ không thể chỉ xếp hạng bằng một ký hiệu Big-O.

## 8. Xử lý xung đột giữa các ràng buộc

Ràng buộc có thể cạnh tranh trực tiếp. Ví dụ:

- Muốn độ trễ thấp có thể dùng cache nhiều hơn, nhưng cần RAM và cơ chế nhất quán.
- Muốn tiết kiệm RAM có thể xử lý streaming, nhưng một số phép toán phải đọc nhiều lượt và dùng thêm I/O.
- Muốn ghi dữ liệu chắc chắn có thể cần giao dịch hoặc đồng bộ lưu trữ, làm tăng độ trễ.
- Muốn chạy trên nhiều phiên bản runtime có thể phải giới hạn tính năng hoặc bổ sung kiểm thử tương thích.
- Muốn chịu tải lớn có thể thêm instance ứng dụng, nhưng khi đó xử lý đồng thời và trạng thái chia sẻ phải được thiết kế kỹ.

Khi gặp xung đột, có thể làm theo thứ tự:

1. **Phân loại yêu cầu bắt buộc và mục tiêu có thể tối ưu:** Không được làm mất dữ liệu có thể quan trọng hơn giảm thêm vài mili giây.
2. **Làm rõ giới hạn:** “RAM tối đa 512 MiB” áp dụng cho instance hay cả hệ thống? “250 ms” đo p95 hay mỗi yêu cầu?
3. **Ước lượng và đo:** Phân tích độ phức tạp, tạo nguyên mẫu nhỏ, benchmark với dữ liệu và cấu hình đại diện.
4. **Đề xuất phương án có đánh đổi định lượng:** Ví dụ phương án A tiết kiệm RAM nhưng tăng I/O; phương án B nhanh hơn nhưng cần nâng tài nguyên.
5. **Thống nhất điều chỉnh chính thức khi yêu cầu bất khả thi:** Nếu hai giới hạn không thể đồng thời đạt, cần báo rõ số liệu và xin thay đổi đặc tả có kiểm soát; không âm thầm bỏ qua một giới hạn.
6. **Kiểm thử lại toàn bộ điều kiện bị ảnh hưởng:** Một tối ưu tốc độ có thể làm sai tính nhất quán hoặc gây lỗi khi hệ thống hết bộ nhớ.

### 8.1. Ví dụ bài toán có giới hạn không khả thi

Giả sử có yêu cầu “đọc 5 GiB dữ liệu từ một ổ lưu trữ có thông lượng tối đa 100 MiB/s và trả kết quả hoàn chỉnh trong 1 giây”, trong khi bài toán buộc phải đọc toàn bộ 5 GiB qua chính ổ ấy. Chỉ riêng thời gian truyền dữ liệu lý tưởng đã ít nhất khoảng:

\[
\frac{5\times 1024\ \text{MiB}}{100\ \text{MiB/s}}
= 51{,}2\ \text{giây}.
\]

Trong các giả định đó, mục tiêu 1 giây là không khả thi; tối ưu mã nguồn không vượt qua được cận dưới do I/O. Muốn thay đổi kết luận phải thay đổi một giả định hoặc thiết kế, chẳng hạn tiền xử lý/chỉ mục, cache từ trước, chỉ đọc phần dữ liệu cần thiết hoặc hạ tầng có thông lượng cao hơn. Đây là lý do đặc tả cần lượng hóa cả đầu vào và giới hạn tài nguyên.

## 9. Phương pháp thu thập và viết ràng buộc trước khi lập trình

### Bước 1 — Xác định bài toán và đối tượng sử dụng

Nêu ai sử dụng, họ muốn hoàn thành điều gì, dữ liệu đến từ đâu và điều gì được coi là kết quả đúng. Tách chức năng bắt buộc khỏi tính năng mong muốn.

### Bước 2 — Ghi miền dữ liệu và trường hợp biên

Chốt kiểu dữ liệu, định dạng, số lượng phần tử lớn nhất, khả năng trùng, rỗng, sai kiểu, dữ liệu bất thường và quy tắc cập nhật trạng thái. Nếu có thời gian hoặc tiền tệ, ghi rõ múi giờ và đơn vị.

### Bước 3 — Viết quy tắc đúng đắn

Dùng ví dụ cụ thể, bảng quyết định, tiền điều kiện, hậu điều kiện và bất biến. Với quy tắc nghiệp vụ quan trọng, kiểm tra các trường hợp đồng thời, retry và lỗi từng phần.

### Bước 4 — Lượng hóa ngân sách tài nguyên và thời gian

Xác định bộ nhớ, CPU, lưu trữ, mạng, giới hạn kết nối, thông lượng, độ trễ, deadline và thời gian xử lý tệ nhất nếu cần. Nêu rõ giới hạn áp dụng ở cấp tiến trình, container, máy hay toàn dịch vụ.

### Bước 5 — Đóng khung môi trường thực thi

Liệt kê hệ điều hành, kiến trúc CPU, runtime, thư viện, DB, mạng, cấu hình, quyền và cơ chế lưu trữ. Chỉ định môi trường kiểm thử tương ứng. Phân biệt các điều kiện **bắt buộc** với các **giả định đang chờ xác nhận**.

### Bước 6 — Chọn mô hình/thuật toán rồi kiểm chứng

So sánh cấu trúc dữ liệu và độ phức tạp theo quy mô dự kiến; thử bằng dữ liệu đại diện. Kiểm thử chức năng, đo tài nguyên/độ trễ và kiểm tra tương thích trên môi trường đích. Ghi lại các giả định và giới hạn còn chưa xác định.

### 9.1. Mẫu đặc tả tái sử dụng

~~~text
Tên bài toán:
Mục tiêu/người dùng:
Trong phạm vi / ngoài phạm vi:

Đầu vào:
- Kiểu, định dạng, miền giá trị:
- Số lượng/tốc độ dữ liệu:
- Trường hợp rỗng/sai/trùng:

Đầu ra:
- Kết quả mong đợi:
- Trạng thái/lỗi và tác dụng phụ:

Ràng buộc chức năng:
- Tiền điều kiện:
- Hậu điều kiện:
- Bất biến:
- Đồng thời/retry/lỗi từng phần:

Ràng buộc tài nguyên:
- RAM/CPU/lưu trữ/mạng/kết nối:
- Cấp áp dụng và cách đo:

Ràng buộc thời gian:
- Độ trễ/thông lượng/deadline/timeout:
- Mô hình tải, thời gian đo, phân vị:

Môi trường thực thi:
- OS/kiến trúc/runtime/DB/giao thức:
- Cấu hình, quyền, encoding, timezone:

Giả định cần xác nhận:
Tiêu chí nghiệm thu và phép kiểm thử:
Các đánh đổi hoặc rủi ro còn mở:
~~~

Điểm quyết định nằm ở chỗ **mỗi câu phải trả lời được bằng quan sát, kiểm thử hoặc bằng chứng logic**. Câu “hệ thống phải ổn định” cần biến thành phép đo cụ thể; câu “không vượt sức chứa” cần được kiểm chứng ngay cả khi nhiều yêu cầu đến cùng lúc.

## 10. Các lỗi phổ biến khi đặc tả ràng buộc

**1. Chỉ mô tả đường đi thành công.** Nếu đặc tả chỉ nói “đăng ký thành công khi còn chỗ”, người triển khai có thể bỏ sót dữ liệu sai, yêu cầu lặp, hết chỗ, thiếu quyền và hai yêu cầu đồng thời.

**2. Dùng đơn vị không rõ.** “Tối đa 500 MB” không cho biết dùng MB hay MiB, tính RAM của tiến trình hay máy chủ. “Xử lý dưới 2 giây” cũng thiếu điểm bắt đầu/kết thúc và điều kiện tải.

**3. Suy hiệu năng chỉ từ Big-O.** Big-O mô tả xu hướng tăng, chưa kể hằng số, bộ nhớ, mạng, đĩa và phân phối đầu vào thực tế.

**4. Đo trên môi trường không tương ứng.** Laptop nhiều RAM hoặc DB trống không phản ánh máy chủ 512 MiB cùng cơ sở dữ liệu nhiều bản ghi, kết nối hạn chế và tải đồng thời.

**5. Nhầm timeout với thất bại giao dịch.** Người gọi hết thời gian chờ không có nghĩa server chưa ghi dữ liệu. Nếu retry không có cơ chế nhận biết yêu cầu cũ, trạng thái có thể bị lặp hoặc không nhất quán.

**6. Chỉ khóa dữ liệu trong bộ nhớ của một tiến trình.** Khi ứng dụng có nhiều instance, các khóa độc lập không phối hợp với nhau. Bất biến toàn cục cần được bảo vệ tại điểm lưu trạng thái chung hoặc bằng giao thức đồng bộ thích hợp.

**7. Xem giả định là sự thật đã kiểm chứng.** “Mọi mã sinh viên đều hợp lệ”, “mạng luôn có” hay “cơ sở dữ liệu không bao giờ chậm” đều là các giả định nguy hiểm nếu không có cơ chế kiểm tra và xử lý thất bại.

**8. Biến mục tiêu thành cam kết tuyệt đối không thể đo.** “Không bao giờ xảy ra lỗi” hoặc “chạy nhanh nhất” khó kiểm chứng; thay bằng điều kiện rõ, mục tiêu định lượng và hành vi khi hệ thống vượt giới hạn.

## 11. Bài tập tự luyện có hướng dẫn

### Bài tập 1 — Phân loại và làm rõ

Cho các phát biểu sau:

A. Mỗi tài khoản chỉ được sở hữu tối đa ba phiên đăng nhập đang hoạt động.

B. Bộ nhớ của tiến trình không vượt 128 MiB.

C. Khi 1.000 người dùng đồng thời tra cứu, 99% truy vấn hoàn thành trong 1 giây.

D. Chương trình phải chạy trên thiết bị ARM64 với Linux và không được ghi lên hệ tệp chỉ đọc.

E. Nếu mã sản phẩm không tồn tại, API trả mã lỗi xác định và không tạo đơn hàng.

**Gợi ý đáp án:** A và E thuộc ràng buộc chức năng; B thuộc tài nguyên; C thuộc thời gian (kèm điều kiện tải); D thuộc môi trường thực thi. Riêng D cũng đặt ràng buộc cách sử dụng tài nguyên lưu trữ. Với C, cần bổ sung cách sinh tải, kích thước dữ liệu, điểm đo và thời gian kiểm thử để thành tiêu chí nghiệm thu đầy đủ.

### Bài tập 2 — Chọn thuật toán theo giới hạn

Một hệ thống cần tìm sự tồn tại của mã trong \(n=1.000.000\) mã, với \(q=2.000.000\) lượt tra cứu. Có hai phương án:

- Phương án A: mỗi lần quét tuyến tính toàn bộ danh sách, chi phí trường hợp xấu \(O(n)\) mỗi lần.
- Phương án B: xây bảng băm \(O(n)\) trung bình, sau đó tra cứu \(O(1)\) trung bình mỗi lần, nhưng cần thêm bộ nhớ.

**Câu hỏi:** Phương án nào có xu hướng phù hợp nếu RAM đủ? Nếu giới hạn RAM quá nhỏ để giữ bảng băm thì sao?

**Gợi ý:** Với nhiều lượt tra cứu, B có xu hướng giảm tổng chi phí từ \(O(nq)\) xuống \(O(n+q)\) trung bình. Nhưng giới hạn RAM có thể làm B không triển khai được; khi đó cần cân nhắc dữ liệu được sắp xếp, chỉ mục trên đĩa, tra cứu theo lô hoặc giải pháp lưu trữ khác. Không quyết định chỉ bằng Big-O mà thiếu phép đo và đặc tính dữ liệu.

### Bài tập 3 — Phát hiện lỗ hổng trong đặc tả

Đặc tả ban đầu: “Nếu lớp có chỗ thì thêm sinh viên vào danh sách và trả thành công.”

**Hãy bổ sung ít nhất năm trường hợp cần làm rõ.**

**Gợi ý:** Mã không hợp lệ, người dùng không có quyền, đăng ký trùng, lớp vừa đầy khi hai yêu cầu đồng thời, dữ liệu ghi thất bại, timeout rồi retry, lớp đã đóng, lớp có sức chứa 0. Mỗi trường hợp nên có mã kết quả và quy định trạng thái dữ liệu sau xử lý.

### Bài tập 4 — Phân tích hạn chế vật lý

Một chương trình phải xử lý toàn bộ 2 GiB dữ liệu lưu trên đĩa. Ổ đĩa đọc tuần tự tối đa 200 MiB/s; giả sử bắt buộc phải đọc toàn bộ dữ liệu qua ổ đĩa ấy. Chỉ riêng truyền dữ liệu cần ít nhất bao nhiêu thời gian trong điều kiện lý tưởng?

\[
\frac{2\times1024}{200}=10{,}24\text{ giây}.
\]

**Nhận xét:** Nếu đặc tả yêu cầu hoàn thành trong 5 giây, thuật toán chỉ tối ưu CPU chưa đủ. Cần xem lại giả định “phải đọc toàn bộ”, thay đổi cách lưu/truy cập hoặc thương lượng lại giới hạn. Con số là cận dưới lý tưởng của thao tác đọc, chưa kể xử lý và chi phí khác.

### Bài tập 5 — Viết một đặc tả ngắn

Hãy đặc tả chức năng “tải lên tệp ảnh hồ sơ” với các điều kiện: chỉ người sở hữu tài khoản được thay ảnh; kích thước tối đa 5 MiB; phản hồi nhận yêu cầu trong 2 giây với điều kiện mạng đã quy định; lưu trên hệ thống cho phép khởi động lại dịch vụ mà không mất ảnh.

Hãy viết rõ: định dạng cho phép, cách kiểm tra nội dung tệp thay vì chỉ tên mở rộng, thao tác khi tệp quá lớn, giới hạn bộ nhớ trong lúc xử lý, thời điểm trả kết quả “đã lưu”, cấu hình lưu trữ bền, quyền đọc/ghi, điểm đo 2 giây và cách kiểm thử sau khởi động lại. Đây là một bài tập buộc người học kết hợp cả bốn nhóm ràng buộc.

## 12. Tóm tắt kiến thức cốt lõi

Khi đứng trước một yêu cầu phần mềm hay bài toán thuật toán, hãy hỏi theo thứ tự:

1. **Đúng là gì?** Xác định đầu vào, đầu ra, quy tắc chức năng, bất biến và trường hợp lỗi.
2. **Được dùng bao nhiêu?** Xác định RAM, CPU, lưu trữ, mạng và tài nguyên dùng chung.
3. **Phải nhanh đến đâu hoặc xong trước khi nào?** Xác định độ trễ, thông lượng, deadline, timeout, điều kiện tải và cách đo.
4. **Phải chạy trong điều kiện gì?** Xác định phần cứng, hệ điều hành, runtime, cơ sở dữ liệu, mạng, quyền, mã hóa và cấu hình.
5. **Lấy bằng chứng ở đâu?** Liên kết mỗi ràng buộc với kiểm thử chức năng, phân tích thuật toán, phép đo hiệu năng hoặc kiểm thử môi trường.

**Đặc tả tốt là đặc tả giúp phân biệt rõ giải pháp nào đáp ứng và giải pháp nào không đáp ứng.** Từ tư duy tính toán và logic, người học diễn đạt điều kiện đúng đắn; từ thuật toán và cấu trúc dữ liệu, người học ước lượng chi phí; từ hệ điều hành, mạng và cơ sở dữ liệu, người học hiểu những giới hạn khi chương trình đi vào thực tế. Viết rõ ràng cả bốn nhóm ràng buộc trước khi hiện thực sẽ giảm tranh cãi về yêu cầu, giúp chọn giải pháp hợp lý và tạo nền tảng cho kiểm chứng có hệ thống.
