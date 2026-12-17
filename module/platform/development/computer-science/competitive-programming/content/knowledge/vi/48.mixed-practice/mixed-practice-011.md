# Hoàn thành virtual contest rồi tổng kết và upsolve toàn bộ bài

## 1. Mục tiêu của một vòng luyện hoàn chỉnh

Virtual contest là việc thi lại một bộ đề đã kết thúc, với đồng hồ và quy tắc được cố định trước khi bắt đầu. Người học chưa biết lời giải, tự chọn thứ tự làm bài và chỉ tính những lần nộp trong thời gian thi vào kết quả virtual.

Trong luyện lập trình thi đấu, một vòng luyện có ba sản phẩm khác nhau:

1. **Kết quả thi:** đã giải được gì trong giới hạn thời gian và bộ nhớ.
2. **Bản tổng kết:** vì sao mất điểm hoặc mất thời gian, có bằng chứng cụ thể.
3. **Bộ lời giải sau upsolve:** mọi bài đều có lời giải được chấp nhận, giải thích đúng đắn, phân tích độ phức tạp và ca kiểm thử.

Upsolve là giải tiếp sau giờ thi để lấp phần kiến thức hoặc kỹ năng còn thiếu. Trong bài này, “upsolve toàn bộ” bao gồm giải các bài chưa hoàn thành và rà soát các bài đã AC. Không được cộng những bài giải sau giờ vào thành tích virtual.

Sau bài học, bạn cần thực hiện được trọn chu trình:

> Chọn bộ đề → thi đủ thời lượng → đóng băng kết quả → tìm nguyên nhân → giải hết bộ đề → kiểm tra khả năng tự làm lại.

## 2. Chọn bộ đề và ghi hợp đồng luyện tập

Chọn một contest nguyên vẹn thay vì chỉ chọn các bài có chủ đề quen thuộc. Bộ đề nên có bài đủ dễ để bạn luyện tốc độ và bài khó hơn để tạo nhu cầu học mới. Tránh dùng một bộ đề mà phần lớn lời giải vượt quá nhiều kiến thức tiên quyết; upsolve toàn bộ có thể kéo dài đến mức không còn giữ được mạch học.

Trước khi thi, kiểm tra:

- Đề và hệ thống chấm vẫn truy cập được.
- Có thể đọc đầy đủ giới hạn, định dạng vào/ra và quy tắc tính điểm.
- Bạn chưa đọc lời giải hoặc xem mã của các bài.
- Có khoảng thời gian liên tục để thi đúng thời lượng đã chọn.
- Có thời gian sau buổi thi để tổng kết và hoàn tất các bài còn lại.

Nếu đã gặp một bài, ghi rõ mức độ quen thuộc. Kết quả vẫn có thể dùng để luyện, nhưng không nên đem so trực tiếp với một lần thi hoàn toàn mới.

Mẫu hợp đồng luyện tập:

| Mục | Ghi trước khi bắt đầu |
|---|---|
| Bộ đề | Tên hoặc mã contest và danh sách bài |
| Thời lượng | Theo contest gốc hoặc thời lượng tự chọn, ghi rõ nếu đã thay đổi |
| Giờ bắt đầu, giờ kết thúc | Mốc cố định, không kéo dài vì “sắp xong” |
| Môi trường | Ngôn ngữ, trình biên dịch, cách chạy thử |
| Tài liệu được dùng | Đúng quy định của lần luyện |
| Trợ giúp không dùng | Editorial, mã người khác, gợi ý, AI hoặc trao đổi lời giải nếu mô phỏng thi độc lập |
| Cách tính kết quả | Điểm/phạt theo quy tắc đã chọn; nếu không tái hiện được, chỉ báo số bài và thời gian |
| Quy tắc gián đoạn | Cách ghi nhận mất mạng, sự cố máy hoặc việc ngoài ý muốn |
| Kế hoạch sau thi | Thời điểm tổng kết và các phiên upsolve dự kiến |

Không mặc định mọi nền tảng đều cho phép cùng loại tài liệu hoặc có cùng công thức phạt. Nếu mục tiêu là mô phỏng một kỳ thi cụ thể, dùng đúng quy tắc của kỳ thi đó.

Nếu gặp gián đoạn nghiêm trọng, ghi thời điểm và ảnh hưởng. Có thể chuyển buổi đó thành luyện có đồng hồ, nhưng phải gắn nhãn đúng thay vì coi là một lần virtual tương đương bình thường.

## 3. Chuẩn bị đủ để luyện kỹ năng giải bài

Trước giờ bắt đầu, chuẩn bị trình biên dịch, mẫu chương trình tối thiểu và cách nhập dữ liệu thử. Không dành thời gian thi để cài công cụ hoặc tìm lại mẫu đọc dữ liệu.

Mỗi bài cần có bản ghi ngắn, không phải nhật ký dài:

~~~text
Bài:
Đã hiểu yêu cầu:
Ràng buộc quyết định thuật toán:
Ý tưởng / bất biến đang dùng:
Độ phức tạp dự kiến:
Ca biên cần thử:
Lần nộp: thời điểm, verdict, giả thuyết lỗi
Việc tiếp theo nếu quay lại:
~~~

Một dòng “WA vì code sai” không giúp ích cho tổng kết. Dòng “phút 33: WA; chưa xử lý nhóm có cùng giá trị; sẽ thử hai phần tử bằng nhau” có thể dẫn đến hành động.

Chuẩn bị cả cách lưu mã tại thời điểm kết thúc. Bạn cần phân biệt được mã nộp trong giờ và mã sửa khi upsolve.

## 4. Thi virtual: đọc, chọn, giải và đổi bài có chủ đích

### 4.1. Đọc lượt đầu để có bản đồ bộ đề

Dành một phần nhỏ thời gian đầu để đọc lướt tất cả bài. Với mỗi bài, ghi ba điều:

- Đầu ra cần tính chính xác là gì?
- Ràng buộc loại bỏ những độ phức tạp nào?
- Mình có hướng giải đủ rõ hay mới nhận ra vài từ khóa?

Chẳng hạn, nhận ra “đồ thị” chưa có nghĩa là đã có lời giải. Bạn còn phải biết cạnh có trọng số không, có trọng số âm không, cần đường đi ngắn nhất hay chỉ cần liên thông.

Không buộc phải làm theo thứ tự A, B, C. Ưu tiên bài có xác suất hoàn thành cao và chi phí thời gian hợp lý, dựa trên nội dung thực tế của đề.

### 4.2. Trước khi code, viết được lập luận cốt lõi

Trước khi triển khai, tự trả lời:

1. Trạng thái hoặc cấu trúc dữ liệu đang lưu thông tin gì?
2. Vì sao phép chuyển hoặc bước tham lam không bỏ sót lời giải?
3. Thuật toán có chạy được với dữ liệu lớn nhất không?
4. Biến nào có nguy cơ tràn số?
5. Có ca biên nào làm thay đổi cách xử lý?

Chỉ một vài câu hoặc một bất biến rõ ràng là đủ. Mục đích là chặn việc viết hàng chục dòng mã cho một ý tưởng chưa được kiểm chứng.

### 4.3. Dùng điểm kiểm tra tiến độ, không đổi bài theo cảm xúc

Sau một khoảng làm việc, hỏi: “Mình vừa tạo được tiến triển kiểm chứng được nào?”

Tiến triển có thể là tìm ra công thức, chứng minh được một bước, có bản vét cạn đúng, hoặc tìm được phản ví dụ cho ý tưởng cũ. Việc đổi tên biến hoặc đọc lại cùng một đoạn đề nhiều lần không phải tiến triển thuật toán.

Một quy tắc luyện thử là xem xét đổi bài sau khoảng 15–20 phút không có tiến triển. Đây không phải hạn cứng: một bài đã có thuật toán đúng và chỉ còn sửa lỗi nhỏ khác với một bài chưa tìm thấy mô hình.

Trước khi rời bài, ghi:

~~~text
Đã có: ...
Chưa chắc: ...
Ca làm hỏng ý tưởng hiện tại: ...
Nếu quay lại: thử ...
~~~

Bản ghi này giảm chi phí khởi động lại, đồng thời giúp phân biệt “đổi bài có chiến lược” với “bỏ cuộc vì khó”.

### 4.4. Sau một verdict không thành công

Dùng kết quả chấm như dữ kiện, không sửa mã ngẫu nhiên.

| Verdict | Việc kiểm tra đầu tiên |
|---|---|
| CE | Thông báo biên dịch, phiên bản ngôn ngữ, khai báo và cú pháp |
| WA | Hiểu đề, tính đúng đắn, ca biên, thứ tự cập nhật, tràn số |
| TLE | Độ phức tạp thực tế, vòng lặp ẩn, thao tác sao chép, số lần chạy mỗi test |
| MLE | Kích thước mảng, số trạng thái, đệ quy và dữ liệu lưu không cần thiết |
| RE | Truy cập ngoài biên, chia cho 0, con trỏ, độ sâu đệ quy |

Tên và cách phân loại verdict có thể khác giữa các hệ thống chấm. Chúng là hướng điều tra, không phải bằng chứng chắc chắn về nguyên nhân.

Với WA, hãy tìm một input làm mã hiện tại sai, xác định dòng lập luận bị phá vỡ, rồi mới sửa. Không liên tục nộp những thay đổi mà bạn không giải thích được.

### 4.5. Khi đồng hồ hết giờ

Dừng nộp theo chế độ virtual. Chụp lại hoặc ghi:

- Bài đã được chấp nhận trong giờ.
- Mọi lần nộp và thời điểm nộp.
- Trạng thái đang dở của từng bài.
- Mã nguồn tại giờ kết thúc.
- Những trợ giúp hoặc gián đoạn đã xảy ra.

Một bài hoàn thành ở phút 122 trong buổi 120 phút là kết quả upsolve, dù chỉ còn một lỗi rất nhỏ khi hết giờ. Giữ ranh giới này để số liệu luyện tập có ý nghĩa.

## 5. Tổng kết ngay khi trí nhớ còn rõ

Trước khi xem editorial, dành một phiên ngắn ghi lại cách mình đã suy nghĩ. Khi đã biết lời giải, bạn dễ tưởng rằng hướng đúng “rất hiển nhiên” và quên vì sao mình không tìm ra trong giờ.

### 5.1. Tách sự kiện, chẩn đoán và hành động

| Sự kiện quan sát được | Chẩn đoán cần kiểm chứng | Hành động cụ thể |
|---|---|---|
| Bài B có một lần WA trên nhóm giá trị bằng nhau | Điều kiện xử lý trường hợp bằng nhau bị sai | Tạo test có nhiều giá trị trùng, sửa điều kiện và giải thích lại |
| Bài C dành nhiều thời gian cho hai con trỏ | Đã ngầm giả sử phần tử không âm | Ghi dấu của dữ liệu khi đọc ràng buộc, thử phản ví dụ có số âm |
| Bài E chưa đọc kỹ trước giờ kết thúc | Đọc lướt bộ đề quá muộn hoặc sa lầy ở bài khác | Thêm một lượt đọc toàn bộ ngay đầu buổi sau |

Tránh kết luận “mình yếu tư duy” hoặc “cần code nhanh hơn” nếu không chỉ ra được hành vi cần đổi.

Một lỗi có thể có nhiều nguyên nhân. Ví dụ, chưa biết thuật toán là lỗ hổng kiến thức; dành 50 phút cho bài đó dù còn bài vừa sức là vấn đề chiến thuật khác. Ghi cả hai nhưng chọn một hành động ưu tiên.

### 5.2. Theo dõi ít chỉ số nhưng định nghĩa rõ

Một bảng theo dõi có thể gồm:

- Số bài giải độc lập trong giờ trên tổng số bài.
- Thời điểm có AC đầu tiên, nếu có.
- Số lần nộp không thành công trong giờ, ghi riêng từng verdict.
- Thời gian mắc kẹt không có tiến triển ở từng bài.
- Số bài cần gợi ý, cần editorial, hoặc cần xem mã.
- Số bài đã có lời giải sau thi.
- Số bài có thể tự làm lại mà không mở lời giải.

Nếu bộ đề có điểm không đồng đều, số bài AC không thay thế được điểm. Nếu không ghi thời gian làm việc đủ chính xác, dùng ước lượng và ghi là ước lượng; đừng suy ra thời gian làm bài chỉ từ khoảng cách giữa hai lần nộp.

So sánh tiến bộ qua nhiều buổi có độ khó và điều kiện tương tự. Một buổi giải ít bài hơn có thể do đề khó hơn, không tự động chứng minh bạn thụt lùi.

## 6. Lập bảng upsolve bao phủ toàn bộ bộ đề

Ngay sau tổng kết, mọi bài phải xuất hiện trong bảng, kể cả bài đã AC và bài chưa mở.

| Nhóm bài | Việc bắt buộc sau thi |
|---|---|
| Đã AC trong giờ | Đọc lại ý tưởng, chứng minh, kiểm tra độ phức tạp và một lỗi tiềm ẩn |
| Có ý tưởng nhưng WA/RE | Tái hiện lỗi, sửa nguyên nhân, kiểm tra hồi quy rồi lấy AC |
| Đúng ý tưởng nhưng TLE/MLE | Xác định nút thắt, thay đổi cách làm phù hợp và đo lại khi cần |
| Chưa tìm ra hướng | Tự thử có giới hạn, nhận gợi ý tăng dần, dựng lại lời giải |
| Chưa đọc hoặc chưa code | Đọc như bài mới, không bỏ khỏi kế hoạch |
| Thiếu kiến thức tiên quyết | Ghi rõ kiến thức cần học, học phần đó rồi quay lại bài |

Không đánh dấu hoàn thành bằng câu “đã đọc editorial”. Với mỗi bài, cần lưu đủ:

~~~text
Ý tưởng:
Vì sao đúng:
Độ phức tạp thời gian / bộ nhớ:
Mức trợ giúp đã dùng:
Lỗi hoặc phản ví dụ đã tìm:
Ca kiểm thử:
Trạng thái chấm:
Điều cần nhớ cho lần sau:
~~~

Một lộ trình hợp lý thường bắt đầu từ bài gần hoàn thành để chốt lỗi, tiếp đến bài vừa thiếu một ý tưởng, rồi đến bài cần học thuật toán mới. Tuy vậy, không để bài khó nhất ở trạng thái “để sau” vô thời hạn. Chia nó thành các việc cụ thể và gắn phiên học tiếp theo.

## 7. Dùng trợ giúp theo bậc, không học thuộc mã

Trước khi mở lời giải, viết lại yêu cầu và những hướng đã loại. Sau đó dùng lượng trợ giúp nhỏ nhất đủ để tiến lên:

1. **Tự thử:** làm ví dụ nhỏ, viết vét cạn, tìm bất biến hoặc phản ví dụ.
2. **Gợi ý ngắn:** chỉ xem tên cấu trúc hoặc quan sát chính.
3. **Ý tưởng editorial:** đọc đến bước đang thiếu rồi đóng lại.
4. **Chứng minh đầy đủ:** đối chiếu tại sao hướng đó đúng.
5. **Mã tham khảo:** chỉ xem khi cần hiểu cách triển khai mà bản mô tả chưa làm rõ.

Sau mỗi bậc, quay lại tự trình bày và code trước khi đọc sâu hơn. Nếu đã xem mã, ghi trung thực mức trợ giúp. Bài đó vẫn có giá trị học tập, nhưng chưa phải lời giải độc lập.

Có thể dành một khối 25–40 phút để tự thử trước gợi ý trong một phiên upsolve. Điều chỉnh theo độ khó và nền tảng của bạn. Không giữ một con số cứng đến mức ngồi lâu mà không tạo ra quan sát mới.

Với thuật toán hoàn toàn mới, học riêng định nghĩa, bất biến, độ phức tạp và một ví dụ nhỏ, rồi quay lại giải bài. Không cần hiểu toàn bộ một lĩnh vực trước khi tiến lên, nhưng phải hiểu những tính chất mà lời giải đang dựa vào.

## 8. Ví dụ kỹ thuật: biến một lần WA thành kiến thức có thể dùng lại

Phần này là tình huống minh họa tự tạo cho một bài C, không phải dữ liệu của một contest cụ thể.

### 8.1. Đề bài minh họa

Cho mảng số nguyên có dấu gồm N phần tử và số nguyên K. Đếm số đoạn con liên tiếp, không rỗng, có tổng đúng bằng K.

- 1 ≤ N ≤ 200000.
- |a[i]| ≤ 10^9.
- |K| ≤ 10^14.
- Dòng đầu gồm N và K.
- Dòng thứ hai gồm N số nguyên.
- In một số nguyên là số đoạn thỏa mãn.

Ví dụ:

~~~text
Input
4 0
1 -1 1 -1

Output
4
~~~

Bốn đoạn là [1..2], [1..4], [2..3] và [3..4], với chỉ số bắt đầu từ 1.

### 8.2. Chẩn đoán sai lầm trong giờ thi

Người giải dùng cửa sổ trượt và thu hẹp bên trái khi tổng lớn hơn K. Quy tắc này thường cần một tính đơn điệu phù hợp, nhưng số âm khiến tổng không còn tăng đều khi mở rộng cửa sổ.

Phản ví dụ:

~~~text
N = 2, K = 1
a = [2, -1]
~~~

Nếu bỏ phần tử 2 ngay khi thấy tổng 2 > 1, thuật toán sẽ không còn xét đoạn [2, -1], dù tổng của đoạn này đúng bằng 1.

Nguyên nhân gốc cần ghi là: “Áp dụng quy tắc loại cửa sổ của dữ liệu không âm cho mảng có số âm”. Ghi “hai con trỏ sai” quá rộng và không giúp nhận diện lần sau.

### 8.3. Dựng lời giải sau thi

Đặt P[0] = 0 và P[r] là tổng r phần tử đầu. Khi đó:

~~~text
sum(l..r) = P[r] - P[l - 1]
sum(l..r) = K  <=>  P[l - 1] = P[r] - K
~~~

Khi xử lý điểm cuối r, cần biết đã có bao nhiêu tổng tiền tố trước r bằng P[r] - K.

Bất biến:

> Trước khi xử lý điểm cuối r, bảng đếm lưu số lần xuất hiện của P[0], P[1], ..., P[r - 1].

Vì vậy:

1. Khởi tạo số lần xuất hiện của tổng 0 bằng 1 để đại diện tiền tố rỗng.
2. Tính P[r].
3. Cộng số tiền tố trước đó bằng P[r] - K vào đáp án.
4. Sau đó mới tăng số lần xuất hiện của P[r].

Truy vấn trước cập nhật đảm bảo không đếm đoạn rỗng. Nếu làm ngược khi K = 0, chính P[r] có thể bị dùng làm đầu đoạn, tạo ra một đoạn có độ dài 0.

Mỗi đoạn hợp lệ có đúng một điểm cuối r và đúng một tiền tố trước nó. Thuật toán đếm đủ và không đếm trùng các đoạn.

### 8.4. Cài đặt C++17

Dùng cây cân bằng qua std::map để có giới hạn O(log N) cho mỗi thao tác. Đây là một lựa chọn dễ phân tích; vẫn cần đối chiếu với thời gian và bộ nhớ thực tế của đề.

~~~cpp
#include <iostream>
#include <map>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long k;
    cin >> n >> k;

    map<long long, long long> freq;
    freq[0] = 1;

    long long prefix = 0;
    long long answer = 0;

    for (int i = 0; i < n; ++i) {
        long long x;
        cin >> x;
        prefix += x;

        auto it = freq.find(prefix - k);
        if (it != freq.end()) {
            answer += it->second;
        }

        ++freq[prefix];
    }

    cout << answer << '\n';
    return 0;
}
~~~

Có tối đa N + 1 tổng tiền tố được lưu. Độ phức tạp thời gian là O(N log N), bộ nhớ phụ O(N).

Giá trị tuyệt đối của tổng tiền tố không vượt quá 2 × 10^14. Số đoạn tối đa là N(N + 1)/2, bằng 20000100000 khi N = 200000. Tổng tiền tố, khóa tìm kiếm, tần suất và đáp án dùng long long. Nếu tính N(N + 1)/2 bằng biến int, phải chuyển sang 64 bit trước phép nhân.

### 8.5. Tạo ca kiểm thử từ lỗi đã tìm

| Mảng | K | Kết quả | Mục tiêu |
|---|---:|---:|---|
| [0] | 0 | 1 | Không đếm thêm đoạn rỗng |
| [5] | 0 | 0 | Không có lời giải |
| [0, 0, 0] | 0 | 6 | Nhiều tiền tố bằng nhau |
| [2, -1] | 1 | 1 | Phản ví dụ của cách thu hẹp sai |
| [-2, -1, -3] | -3 | 2 | Tổng mục tiêu âm |
| [1, 1, 1] | 2 | 2 | Nhiều đoạn chồng nhau |
| 200000 số 0 | 0 | 20000100000 | Đáp án vượt int 32 bit |

Với N nhỏ, viết lời giải đối chứng O(N²):

~~~text
brute(a, K):
    answer = 0
    for l = 0 .. N - 1:
        sum = 0
        for r = l .. N - 1:
            sum += a[r]
            if sum == K:
                answer += 1
    return answer
~~~

Sinh nhiều mảng nhỏ, chẳng hạn 1 ≤ N ≤ 8 và -3 ≤ a[i] ≤ 3, rồi so kết quả hai cách. Khi gặp sai khác, lưu input cùng đáp án của cả hai và thu nhỏ ca lỗi trước khi sửa.

Kiểm thử đối chiếu giúp phát hiện lỗi cài đặt; nó không thay thế chứng minh tính đúng đắn. Sau khi sửa, giữ cả phản ví dụ [2, -1] và ca toàn số 0 trong bộ kiểm thử hồi quy.

Bài C chỉ được đóng phần upsolve khi bạn giải thích được sự khác biệt giữa hai cách làm, tự triển khai lời giải đúng, kiểm tra các ca trên và nhận AC từ hệ thống chấm của bài tương ứng. Trong ví dụ học tập này, bảng kết quả là giá trị kỳ vọng để tự đối chiếu, không phải biên bản đã chạy chương trình.

## 9. Ví dụ quản lý một bộ đề đến khi hoàn tất

Bảng dưới là nhật ký giả định của một contest 120 phút, có năm bài. Các nhãn A–E chỉ minh họa việc theo dõi tiến độ.

| Bài | Kết quả trong giờ | Dữ kiện lúc kết thúc | Việc sau thi |
|---|---|---|---|
| A | AC ở phút 20 | Không có lần nộp sai | Rà soát chứng minh và giới hạn |
| B | WA phút 33, AC phút 40 | Sai ở trường hợp giá trị bằng nhau | Lưu ca lỗi và kiểm tra hồi quy |
| C | WA phút 58 và 110 | Dùng cửa sổ trượt trên mảng có số âm | Dựng lại bằng tổng tiền tố và bảng đếm |
| D | AC phút 88 | Đã có ý tưởng nhưng code chậm | Tách thời gian cài đặt, tìm đoạn lặp thao tác |
| E | Chưa nộp | Mới đọc, thiếu kỹ thuật cần thiết | Học kiến thức tiên quyết rồi tự cài đặt |

Báo cáo virtual ở giờ kết thúc là **3/5 bài**, không phải 5/5. Có ba lần nộp WA được ghi trong bảng; không tự suy ra điểm phạt nếu chưa có quy tắc tính điểm.

Kế hoạch upsolve có thể chia thành:

- **Phiên 1:** tổng kết, rà soát A, B, D và lưu ca kiểm thử cho B.
- **Phiên 2:** giải C, viết lại lập luận và lấy AC.
- **Phiên 3:** học phần kiến thức còn thiếu của E, giải ví dụ nhỏ.
- **Phiên 4:** hoàn tất E, lấy AC và tổng hợp bài học.

Nếu E chưa hoàn thành, trạng thái cả vòng luyện vẫn là “đang upsolve”, dù bốn bài khác đã xong. Tách phiên để tránh quá tải, không hạ tiêu chí hoàn thành bằng cách xóa E khỏi bảng.

## 10. Kiểm tra ghi nhớ sau upsolve

Sau một khoảng cách đủ để không còn nhớ từng dòng mã, chọn các bài từng cần trợ giúp hoặc từng sai nặng để làm lại từ đề. Có thể bắt đầu bằng khoảng cách 2–7 ngày, sau đó điều chỉnh theo khả năng nhớ và lịch học.

Trong lần làm lại:

1. Không mở ghi chú hoặc mã cũ.
2. Tự nêu thuật toán và chứng minh.
3. Viết lại mã từ đầu.
4. Tự dựng ca biên và nhận kết quả chấm.
5. Đối chiếu với lần đầu: bạn đang nhớ cơ chế hay chỉ nhớ tên thuật toán?

Nếu chưa làm lại được, đánh dấu “cần củng cố” và ghi phần còn thiếu. Không sửa ngược kết quả virtual ban đầu.

Theo dõi riêng hai mức:

- **Đã giải sau thi:** có lời giải được chấp nhận và hiểu được lập luận với mức trợ giúp đã ghi.
- **Đã củng cố:** có thể tự giải lại mà không dùng lời giải cũ.

Việc tách hai mức ngăn một AC sau khi đọc mã trở thành bằng chứng sai về khả năng thi độc lập.

## 11. Bài thực hành cuối cùng

Chọn một bộ đề bạn chưa đọc lời giải và thực hiện đầy đủ các bước sau.

### Phần thực hiện

1. Ghi hợp đồng luyện tập và thời lượng cố định.
2. Thi virtual đến hết giờ; không kéo dài để hoàn thành một bài đang dở.
3. Lưu kết quả trong giờ và bản mã tại giờ kết thúc.
4. Viết tổng kết trước khi xem lời giải.
5. Lập bảng có đủ mọi bài, ghi mức trợ giúp và phần kiến thức còn thiếu.
6. Upsolve đến khi toàn bộ bài có AC; rà soát cả các bài đã AC trong giờ.
7. Đặt một phiên tự làm lại cho các bài quan trọng.
8. Chọn tối đa hai thay đổi cụ thể để áp dụng ở buổi virtual tiếp theo.

### Hồ sơ cần nộp

~~~text
Bộ đề và điều kiện thi:
Kết quả virtual:
Sự cố hoặc trợ giúp trong giờ:
Bảng toàn bộ bài:
    - trạng thái trong giờ
    - ý tưởng và độ phức tạp cuối cùng
    - mức trợ giúp khi upsolve
    - ca lỗi / ca biên
    - kết quả chấm sau thi
Ba nguyên nhân mất hiệu quả lớn nhất:
Hai thay đổi cho buổi tới:
Bài cần tự làm lại và thời điểm dự kiến:
~~~

### Tự đối chiếu trước khi đóng vòng luyện

- [ ] Kết quả virtual chỉ tính trong thời lượng đã chọn.
- [ ] Mọi bài trong bộ đề đều có mặt trong bảng.
- [ ] Các bài chưa giải trong giờ đã có lời giải được chấp nhận sau thi.
- [ ] Mỗi lời giải có lập luận đúng đắn và độ phức tạp phù hợp ràng buộc.
- [ ] Mức trợ giúp được ghi trung thực.
- [ ] Lỗi đã gặp được chuyển thành ca kiểm thử hoặc nguyên tắc đọc đề cụ thể.
- [ ] Các bài AC trong giờ cũng đã được rà soát.
- [ ] Phần cần tự làm lại có kế hoạch, không chỉ ghi “ôn sau”.
- [ ] Buổi tiếp theo có thay đổi hành vi đo được.

Vòng luyện có giá trị khi kết quả của nó thay đổi cách bạn đọc ràng buộc, chọn thuật toán, cài đặt và tự kiểm thử ở lần thi tiếp theo. Hoàn thành bộ đề rồi giải thích được vì sao từng bài đúng sẽ giúp biến một lần thi thành kiến thức dùng được lâu dài.
