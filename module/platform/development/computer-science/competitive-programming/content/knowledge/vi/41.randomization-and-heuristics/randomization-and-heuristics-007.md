# Phân bổ ngân sách thời gian và giữ nghiệm tốt nhất đã tìm được

## 1. Bài toán thực sự: phải có đầu ra trước khi hết giờ

Trong một bài tối ưu có chấm điểm, mục tiêu không chỉ là tìm nghiệm tốt. Chương trình còn phải trả về **một nghiệm hợp lệ trước giới hạn thời gian**. Một nghiệm rất tốt còn nằm trong bộ nhớ khi tiến trình bị kết thúc không có giá trị với hệ thống chấm.

Một bộ giải có thể dừng sau nhiều thời lượng khác nhau và vẫn trả về nghiệm hợp lệ thường được gọi là **thuật toán anytime**. Khi có thêm thời gian, nó tiếp tục tìm kiếm; chất lượng nghiệm tốt nhất đã lưu không được giảm.

Bài học này tập trung vào hai cơ chế:

1. Chia thời gian cho khởi tạo, tìm kiếm, khởi động lại và xuất kết quả.
2. Tách trạng thái đang tìm kiếm khỏi nghiệm tốt nhất đã tìm được.

Cần phân biệt môi trường áp dụng:

- **Bài chấm điểm hoặc chấp nhận nghiệm gần đúng:** có thể dùng heuristic trong ngân sách cho trước.
- **Bài yêu cầu đáp án tối ưu chính xác:** trả một nghiệm khả thi chưa đủ để được Accepted. Heuristic chỉ là thành phần phụ, trừ khi có thêm chứng minh hoặc điều kiện dừng xác nhận tối ưu.
- **Bài chỉ cần một nghiệm khả thi:** phải kiểm tra đúng toàn bộ ràng buộc; “điểm tốt” không bù được nghiệm sai.

Không dùng vòng lặp theo thời gian để thay thế phân tích độ phức tạp của một thuật toán chính xác vốn đã phù hợp.

## 2. Tách ba đối tượng: current, best và candidate

Xét bài toán cực tiểu hóa hàm mục tiêu f(x). Trong suốt quá trình tìm kiếm, giữ ba vai trò khác nhau:

| Đối tượng | Ý nghĩa | Có thể xấu đi không? |
|---|---|---|
| current | Trạng thái hiện tại để sinh bước đi tiếp theo | Có, nếu chiến lược cho phép |
| candidate | Trạng thái hoặc bước đi đang cân nhắc | Chưa chắc được chấp nhận |
| best | Nghiệm hợp lệ tốt nhất đã lưu | Không |

Với bài cực tiểu hóa, bất biến quan trọng là:

~~~text
best luôn là một nghiệm hợp lệ.
bestScore = f(best).
bestScore không tăng theo thời gian.
~~~

Nếu current hợp lệ và có điểm tốt hơn bestScore, chương trình chụp lại current. Không chỉ ghi lại con số.

~~~text
nếu current hợp lệ và f(current) < bestScore:
    best = bản sao độc lập của current
    bestScore = f(current)
~~~

Với bài cực đại hóa, đổi dấu so sánh thành lớn hơn; bestScore khi đó không giảm.

### Vì sao không xuất current?

Các phương pháp thoát cực trị địa phương thường chấp nhận một bước xấu tạm thời. Chúng cũng có thể khởi động lại từ nghiệm ngẫu nhiên kém hơn nghiệm cũ. Nếu hết giờ ngay sau bước đó, current không còn đại diện cho thành quả tốt nhất.

Ví dụ bài chia các trọng số 8, 7, 6, 5 vào hai nhóm, tối thiểu hóa chênh lệch tổng:

| Trạng thái | Nhóm A | Nhóm B | Tổng A − tổng B | Điểm current | Điểm best |
|---|---|---|---:|---:|---:|
| Nghiệm ban đầu đang xét | 6, 5 | 8, 7 | −4 | 4 | 4 |
| Chấp nhận bước xấu để thoát bẫy | 7, 6, 5 | 8 | 10 | 10 | 4 |
| Chuyển tiếp phần tử 5 | 7, 6 | 8, 5 | 0 | 0 | 0 |

Nếu dừng ở hàng thứ hai, phải xuất nghiệm có điểm 4, không xuất nghiệm có điểm 10.

### Bản sao phải độc lập

Trong C++, gán một vector sang vector khác sao chép nội dung. Ngược lại, một tham chiếu trỏ tới current không phải bản chụp:

~~~cpp
vector<int> best = current;  // Bản sao độc lập.
auto& wrongBest = current;  // Cùng một đối tượng, current đổi thì nó cũng đổi.
~~~

Nếu trạng thái chứa con trỏ hoặc bộ nhớ dùng chung, cần kiểm tra ngữ nghĩa sao chép của chính cấu trúc đó. Với trạng thái có bước đi tạm thời và hoàn tác, chỉ chụp nghiệm ở thời điểm mà dữ liệu và điểm đã nhất quán.

## 3. Có nghiệm nền trước khi bắt đầu tìm kiếm

Đầu tiên hãy xây dựng một nghiệm hợp lệ rẻ và dễ kiểm tra. Nghiệm đó trở thành best đầu tiên.

Ví dụ:

- Với ba lô có trọng lượng và giá trị không âm: tập rỗng là nghiệm khả thi nếu đề cho phép.
- Với bài hoán vị: thứ tự ban đầu là một hoán vị hợp lệ, nhưng chưa chắc thỏa các ràng buộc bổ sung của đề.
- Với bài chia mọi phần tử vào hai nhóm không bắt buộc khác rỗng: đưa tất cả vào một nhóm là hợp lệ.

Không có một “nghiệm mặc định” đúng cho mọi bài. Nếu đề yêu cầu chọn đúng k phần tử, hai nhóm đều khác rỗng, hoặc tổng trọng lượng đạt ngưỡng tối thiểu, các ví dụ trên có thể không dùng được.

Nếu việc tìm một nghiệm khả thi đã khó, cần dành ngân sách riêng cho bước đó. Không được mặc định rằng vòng tìm kiếm sẽ kịp tạo ra nghiệm hợp lệ đầu tiên.

Khởi tạo bestScore bằng vô cực chỉ là kỹ thuật lập trình. Nó **không thay thế việc đã có một nghiệm best có thể xuất ra**.

## 4. Thiết kế ngân sách từ ngoài vào trong

Gọi:

- T: tổng thời gian chương trình được phép sử dụng.
- t: thời gian đã dùng tính từ một mốc cố định.
- R: phần dành cho kết thúc an toàn.
- D_soft: thời điểm dừng tìm kiếm, sớm hơn giới hạn tổng.

Ta có:

~~~text
D_soft = t_start + T − R
thời gian còn lại để tìm kiếm = max(0, D_soft − now)
~~~

R phải tính đến:

- Kiểm tra hoặc khôi phục nghiệm cuối, nếu cần.
- Sao chép nghiệm và hoàn tất bước đang làm.
- Chuyển nghiệm thành định dạng đầu ra.
- Ghi đầu ra, flush bộ đệm.
- Sai số đo thời gian và dao động của môi trường chạy.

Không dùng hết T cho vòng tìm kiếm rồi mới bắt đầu xuất kết quả.

### Ví dụ ngân sách 2 giây

Giả sử chọn R = 200 ms, nên dừng tìm kiếm tại mốc 1.800 ms. Nếu đọc dữ liệu và chuẩn bị nghiệm nền đã tốn 120 ms, còn 1.680 ms cho tìm kiếm.

Một phương án đơn giản là chia thành 8 lát, mỗi lát khoảng 210 ms:

~~~text
0 ms            120 ms                         1.800 ms       2.000 ms
| đọc + nền     | 8 lát tìm kiếm               | kết thúc     |
~~~

Các số này chỉ minh họa cách tính. Không có quy tắc phổ quát rằng 10% thời gian dự phòng là đủ. Chi phí xuất một hoán vị dài khác hẳn chi phí xuất một số nguyên; một bước đi kiểm tra cả đồ thị cũng khác một phép đổi nhãn O(1).

Nếu đã quá D_soft sau khi dựng nghiệm nền, bỏ tìm kiếm và xuất best ngay. Không cố “chạy nốt một vòng cho đáng”.

### Dùng deadline tuyệt đối

Một lỗi phổ biến là mỗi tầng hàm tự bắt đầu một đồng hồ mới với toàn bộ ngân sách. Tám lần khởi động lại, mỗi lần tự nhận 1,8 giây, sẽ không còn là chương trình có tổng giới hạn 2 giây.

Tính tất cả mốc từ cùng điểm bắt đầu. Một hàm con nhận deadline hoặc thời gian còn lại, không tự cấp lại toàn bộ T.

Với r lát bằng nhau:

~~~text
phaseEnd(i) = searchStart
              + (D_soft − searchStart) × (i + 1) / r
~~~

Đây là các mốc tuyệt đối, không phải “chạy thêm một lát kể từ lúc hiện tại”. Nếu một lát khởi tạo tốn nhiều thời gian, các lát sau không được kéo lùi deadline cuối cùng.

## 5. Đo thời gian và chọn điểm có thể dừng

### Chọn đồng hồ

Trong C++ có thể dùng std::chrono::steady_clock để đo khoảng thời gian thực đã trôi qua. Đồng hồ này đơn điệu, phù hợp cho việc so sánh với deadline; tránh dùng giờ lịch có thể bị điều chỉnh.

Tuy nhiên:

- steady_clock đo thời gian trôi qua, không phải tổng CPU time.
- Hệ thống chấm có thể áp dụng giới hạn theo CPU, thời gian thực hoặc cả hai.
- Nhiều luồng có thể làm tổng CPU time tăng nhanh hơn thời gian thực.

Cần đọc quy định của hệ thống chấm. Ví dụ trong bài này dùng thời gian thực và một luồng; hằng số ngân sách phải được điều chỉnh cho bài thật.

Cùng seed chưa chắc cho đúng cùng đầu ra nếu dừng theo đồng hồ: hai lần chạy có thể thực hiện số bước khác nhau. Khi gỡ lỗi, chế độ giới hạn số bước cố định giúp tái hiện dễ hơn.

### Kiểm tra sau mỗi bước hay theo lô?

Gọi chi phí kiểm tra đồng hồ sau mỗi bước là h, chi phí trung bình một bước là c. Nếu c rất nhỏ, h có thể chiếm tỷ lệ đáng kể. Có thể kiểm tra sau mỗi K bước thay vì mọi bước.

Nhưng chi phí xấu nhất của một lô mới là điều liên quan đến vượt giờ:

~~~text
chi phí lô xấu nhất ≈ K × chi phí bước xấu nhất
                      + sao chép/đánh giá/khởi tạo phát sinh trong lô
~~~

Không được lấy thời gian trung bình một bước để kết luận lô nào cũng kết thúc kịp.

Ví dụ, một bước thử hoán đổi có thể là O(1), nhưng khi lập kỷ lục mới lại sao chép O(n) phần tử. Đó vẫn là chi phí của vòng tìm kiếm. Nếu có thể lập nhiều kỷ lục trong một lô, phải tính đến nhiều lần sao chép.

Ba cách triển khai hợp lý:

1. Kiểm tra mỗi bước để có luồng điều khiển đơn giản.
2. Dùng lô nhỏ đã đo chi phí, với phần dự phòng đủ lớn.
3. Chia thao tác dài thành các đoạn có điểm dừng, nhưng chỉ công bố nghiệm khi trạng thái đã hoàn chỉnh.

Một lời gọi bên ngoài kéo dài không thể bị ngắt chỉ vì trước nó đã kiểm tra đồng hồ.

### Điểm dừng phải giữ trạng thái nhất quán

Không thoát giữa các thao tác như:

~~~text
đổi nhãn phần tử
cập nhật tổng nhóm
cập nhật điểm
~~~

nếu việc thoát khiến ba dữ liệu đó không còn khớp nhau.

Có thể kiểm tra trước khi bắt đầu một bước ngắn, rồi hoàn tất bước đó. Với bước dài, dùng vùng đệm: xây ứng viên riêng, hủy ứng viên nếu hết thời gian, không làm hỏng current hay best.

## 6. Chia thời gian giữa đào sâu và khởi động lại

Hai chiến lược cực đoan đều có thể lãng phí:

- Một lần chạy dài: có nhiều thời gian cải thiện, nhưng dễ mắc trong một vùng tìm kiếm.
- Quá nhiều lần chạy ngắn: khám phá đa dạng, nhưng phần lớn thời gian dành cho khởi tạo, chưa đủ để cải thiện.

Nếu một lần chạy dài s có xác suất p(s) đạt mức điểm mong muốn, thì r lần chạy độc lập, cùng thời lượng s, có xác suất đạt ít nhất một lần là:

~~~text
1 − (1 − p(s))^r
~~~

Với tổng ngân sách S, thời lượng s gần S/r, còn phải trừ chi phí khởi tạo. Vì p phụ thuộc vào s, tăng r không mặc nhiên tốt hơn. Giả thiết độc lập cũng chỉ gần đúng nếu các lần chạy có seed hoặc điểm xuất phát thực sự khác nhau.

Một lịch thực dụng:

1. Nghiệm nền chắc chắn hợp lệ.
2. Một lần cải thiện nhanh từ nghiệm nền.
3. Một số lần khởi động lại với deadline riêng.
4. Dừng mọi tìm kiếm tại D_soft.
5. Xuất best toàn cục.

**best không bị đặt lại khi khởi động lại current.**

Có thể thử vài cấu hình chiến lược, nhưng mỗi cấu hình phải có lát ngân sách rõ ràng. Nếu một chiến lược được chạy đầu tiên luôn chiếm hết thời gian, “có nhiều chiến lược trong mã” chưa phải là phân bổ ngân sách.

### Khi nào chuyển ngân sách?

Nếu đánh giá các cách phân bổ trên bộ kiểm thử, nên theo dõi:

- Điểm best tại các mốc thời gian cố định.
- Thời gian từ lúc bắt đầu đến cải thiện gần nhất.
- Tỷ lệ ứng viên hợp lệ và tỷ lệ bước được chấp nhận.
- Thời gian khởi tạo so với thời gian cải thiện.
- Kết quả trên nhiều seed và nhiều dạng dữ liệu.

Không kết luận chỉ từ một lần chạy may mắn. So sánh phải dùng cùng tổng ngân sách, cùng điều kiện chạy và cùng cách tính điểm.

Dừng một nhánh sau nhiều bước không cải thiện là một lựa chọn heuristic, không phải chứng minh tối ưu. Ngược lại, nếu đạt được một cận dưới đúng của bài cực tiểu hóa, có thể dừng vì đã chứng minh không còn nghiệm tốt hơn.

## 7. Ví dụ tự chứa: chia trọng số vào hai nhóm

### Đề bài minh họa

Cho n trọng số nguyên không âm:

~~~text
1 ≤ n ≤ 200.000
0 ≤ w[i] ≤ 10^9
~~~

Gán mỗi phần tử vào đúng một trong hai nhóm A, B. Hai nhóm được phép rỗng. Mục tiêu là giảm:

~~~text
score = |sum(A) − sum(B)|
~~~

Đầu vào:

~~~text
n
w[0] w[1] ... w[n−1]
~~~

Đầu ra minh họa của bộ giải:

- Dòng 1: score của nghiệm xuất ra.
- Dòng 2: chuỗi n ký tự; 0 nghĩa là thuộc A, 1 nghĩa là thuộc B.

Đây là định dạng dành cho ví dụ, không phải định dạng chung của mọi hệ thống chấm.

Ví dụ:

~~~text
4
8 7 6 5
~~~

Một đầu ra tối ưu:

~~~text
0
0110
~~~

Nhóm A gồm 8, 5; nhóm B gồm 7, 6; cả hai có tổng 13.

### Trạng thái và cập nhật O(1)

Đặt:

~~~text
D = sum(A) − sum(B)
score = |D|
~~~

Nếu chuyển trọng số w từ A sang B:

~~~text
D_new = D − 2w
~~~

Nếu chuyển từ B sang A:

~~~text
D_new = D + 2w
~~~

Vì tổng trọng số không quá 2 × 10^14, số nguyên có dấu 64 bit đủ cho các phép tính trong ví dụ. Không dùng int cho D hoặc phép nhân 2w.

Mọi chuỗi nhãn 0/1 độ dài n đều khả thi. Vì vậy một phép lật nhãn hoàn chỉnh không cần bước sửa tính hợp lệ. Điều này giúp tập trung vào quản lý thời gian và best; ở bài khác, phép chuyển trạng thái có thể phá ràng buộc.

### Một điều kiện dừng có chứng minh

Gọi S là tổng trọng số. Do D = S − 2 × sum(B), D có cùng tính chẵn lẻ với S. Suy ra:

~~~text
score ≥ S mod 2
~~~

Nếu đã tìm được điểm đúng bằng S mod 2, nghiệm chắc chắn tối ưu. Ngược lại, chưa đạt cận này **không có nghĩa là còn tồn tại nghiệm tốt hơn**.

Ví dụ n = 1, w = 9 có điểm tối ưu 9, không thể đạt cận 1. Cận dưới có thể không chặt.

## 8. C++17: một bộ giải có deadline và best độc lập

Mã sau minh họa trọn vẹn luồng điều khiển:

- Đo thời gian từ đầu main.
- Có nghiệm nền tất cả thuộc A.
- Chạy một lượt tham lam có thể dừng an toàn.
- Chia phần tìm kiếm còn lại thành 8 lát.
- Giữ current, best và bộ đệm khởi tạo riêng.
- Cho phép một số bước xấu để xáo trộn.
- Xuất best, không xuất current.

Đây **không phải thuật toán bảo đảm tìm tối ưu** trong giới hạn đã cho. Tỷ lệ chấp nhận bước xấu và số lát chỉ là cấu hình minh họa, cần thực nghiệm cho bài cụ thể.

~~~cpp
#include <bits/stdc++.h>
using namespace std;

using Clock = chrono::steady_clock;
using TimePoint = Clock::time_point;
using int64 = long long;

int64 magnitude(int64 x) {
    // Trong bài này |x| <= 2 * 10^14, không có nguy cơ -LLONG_MIN.
    return x >= 0 ? x : -x;
}

int main() {
    const TimePoint programStart = Clock::now();

    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    // Ví dụ cho giới hạn tổng 2 giây, chừa 200 ms để kết thúc.
    // Không sao chép nguyên hằng số này sang bài có giới hạn khác.
    const TimePoint softDeadline =
        programStart + chrono::milliseconds(1800);

    int n;
    if (!(cin >> n)) return 0;

    vector<int64> w(n);
    int64 total = 0;
    for (int i = 0; i < n; ++i) {
        cin >> w[i];
        total += w[i];
    }

    // Nhãn 0: A; nhãn 1: B.
    // Nghiệm nền đã khả thi ngay từ khi các vector được dựng xong.
    vector<unsigned char> current(n, 0);
    vector<unsigned char> best(n, 0);
    vector<unsigned char> trial(n, 0);

    int64 currentDiff = total;
    int64 currentScore = magnitude(currentDiff);
    int64 bestScore = currentScore;
    const int64 lowerBound = total % 2;

    auto saveIfBetter = [&]() {
        if (currentScore < bestScore) {
            // O(n), không phải thao tác miễn phí.
            // best đã có đúng kích thước nên không cần cấp thêm dung lượng.
            best = current;
            bestScore = currentScore;
        }
    };

    // Tham lam một lượt từ nghiệm nền.
    // Các phần tử chưa xét vẫn nằm ở A, nên dừng giữa lượt vẫn khả thi.
    for (int i = 0; i < n && currentScore != lowerBound; ++i) {
        if ((i & 255) == 0 && Clock::now() >= softDeadline) break;

        int64 nextDiff = currentDiff - 2LL * w[i];
        int64 nextScore = magnitude(nextDiff);

        if (nextScore < currentScore) {
            current[i] = 1;
            currentDiff = nextDiff;
            currentScore = nextScore;
        }
    }
    // Cả lượt tham lam chỉ cải thiện, chụp một lần ở cuối là đủ.
    saveIfBetter();

    // Seed cố định thuận tiện khi gỡ lỗi.
    // Dừng theo thời gian vẫn có thể làm số bước khác nhau giữa các lần chạy.
    mt19937_64 rng(0x9e3779b97f4a7c15ULL);
    uniform_int_distribution<int> chooseIndex(0, n - 1);
    uniform_int_distribution<int> coin(0, 1);
    uniform_int_distribution<int> noise(0, 1023);

    const int phases = 8;
    const TimePoint searchStart = Clock::now();

    if (searchStart < softDeadline && bestScore != lowerBound) {
        const auto span = softDeadline - searchStart;

        for (int phase = 0; phase < phases; ++phase) {
            if (bestScore == lowerBound ||
                Clock::now() >= softDeadline) {
                break;
            }

            // Mốc tuyệt đối. Không cấp lại một ngân sách mới cho mỗi phase.
            const TimePoint phaseEnd =
                searchStart + span * (phase + 1) / phases;

            if (Clock::now() >= phaseEnd) continue;

            // Phase đầu đi tiếp từ kết quả tham lam.
            // Các phase sau thử một điểm xuất phát ngẫu nhiên.
            if (phase > 0) {
                bool complete = true;
                int64 trialDiff = 0;

                for (int i = 0; i < n; ++i) {
                    if ((i & 255) == 0 && Clock::now() >= phaseEnd) {
                        complete = false;
                        break;
                    }

                    trial[i] = static_cast<unsigned char>(coin(rng));
                    trialDiff += (trial[i] == 0 ? w[i] : -w[i]);
                }

                if (!complete) {
                    // Không sử dụng trial mới được xây một phần.
                    // current và best vẫn nguyên vẹn.
                    continue;
                }

                // Sau swap, trial giữ vùng nhớ cũ của current để tái sử dụng.
                current.swap(trial);
                currentDiff = trialDiff;
                currentScore = magnitude(currentDiff);
                saveIfBetter();

                if (bestScore == lowerBound) break;
            }

            while (Clock::now() < phaseEnd) {
                int i = chooseIndex(rng);

                int64 nextDiff = currentDiff
                    + (current[i] == 0 ? -2LL * w[i] : 2LL * w[i]);
                int64 nextScore = magnitude(nextDiff);

                // Thường nhận bước không xấu hơn.
                // Một phần nhỏ bước xấu được nhận để xáo trộn current.
                bool accept = (nextScore <= currentScore);
                if (!accept) accept = (noise(rng) == 0);

                if (accept) {
                    current[i] ^= 1;
                    currentDiff = nextDiff;
                    currentScore = nextScore;
                    saveIfBetter();

                    if (bestScore == lowerBound) break;
                }
            }
        }
    }

    // Phần kết thúc: tính lại từ chính best để đối chiếu invariant.
    // Ngân sách dự phòng phải chứa cả vòng O(n) này và xuất dữ liệu.
    int64 verifiedDiff = 0;
    string labels(n, '0');

    for (int i = 0; i < n; ++i) {
        labels[i] = static_cast<char>('0' + best[i]);
        verifiedDiff += (best[i] == 0 ? w[i] : -w[i]);
    }

    // Khi phát triển, có thể bật assert để bắt lỗi cập nhật điểm.
    assert(magnitude(verifiedDiff) == bestScore);

    cout << bestScore << '\n' << labels << '\n';
    cout.flush();
    return 0;
}
~~~

### Những giới hạn phải hiểu đúng

**Deadline mềm không phải một ngắt cưỡng chế.** Một phép sao chép best hoặc một nhóm tối đa 256 bước khởi tạo có thể kết thúc sau mốc vừa kiểm tra. Vì vậy mã dừng trước giới hạn tổng và chừa dự phòng; cần đo trên môi trường phù hợp để lựa chọn khoảng dự phòng. Hệ điều hành và hệ thống chấm không cho phép hứa một biên thời gian tuyệt đối chỉ dựa trên vài lần đo.

Trong vòng tìm kiếm chính, chương trình đọc đồng hồ trước mỗi bước. Nếu một bước cải thiện xảy ra sát phaseEnd, phép lưu best vẫn được hoàn tất. Các lát sau dùng mốc cố định nên không tích lũy thêm một “lát mới” cho mỗi lần trễ.

Mã không in kết quả tạm trong vòng lặp. Nếu đề chỉ nhận một nghiệm cuối, in liên tục có thể làm sai định dạng và tốn thời gian. Chỉ dùng giao thức xuất nhiều lần khi đề nêu rõ hệ thống chấm hỗ trợ.

### Chi phí tính toán và bộ nhớ

- Đọc dữ liệu, dựng vector, tham lam, đối chiếu và tạo đầu ra: O(n).
- Một bước lật nhãn và cập nhật điểm: O(1), chưa tính đồng hồ và bộ sinh số ngẫu nhiên.
- Mỗi lần lưu best: O(n).
- Mỗi lần khởi động lại hoàn chỉnh: O(n).
- Bộ nhớ: O(n), gồm trọng số và ba vector trạng thái cùng chuỗi đầu ra.

Nếu thực hiện M bước tìm kiếm, I lần cải thiện best và r lần khởi động lại, có thể mô tả khối lượng công việc là:

~~~text
O(n + M + I × n + r × n)
~~~

M phụ thuộc vào deadline, phần cứng và dữ liệu. Không được quảng bá mã là “O(1) mỗi vòng nên tổng O(M)” rồi bỏ qua sao chép.

Với trạng thái rất lớn, có thể nghiên cứu lưu vết thay đổi hoặc trạng thái bất biến. Nhưng việc tái dựng best cuối cùng cũng có chi phí và phải chính xác; không tối ưu cơ chế lưu bằng cách biến best thành một tham chiếu dễ bị sửa.

## 9. Cách tự kiểm tra trước khi gửi chấm

Tập trung vào các bất biến kỹ thuật trước khi đánh giá chất lượng heuristic.

### Kiểm tra đầu ra độc lập

Với mỗi đầu ra:

1. Chuỗi có đúng n ký tự không?
2. Mỗi ký tự có thuộc tập 0, 1 không?
3. Mỗi phần tử có được gán đúng một nhóm không?
4. Tính lại tổng hai nhóm bằng 64 bit.
5. Chênh lệch tính lại có bằng score đã in không?

Đừng dùng chính điểm tăng dần trong bộ giải làm bằng chứng duy nhất rằng điểm đúng. Một lỗi dấu có thể được truyền đến mọi bước tiếp theo.

### Các ca nhỏ cần có

| Dữ liệu | Điều cần kiểm tra |
|---|---|
| n = 1, trọng số 9 | Nghiệm hợp lệ có điểm 9; không đòi đạt cận 1 |
| Bốn trọng số bằng 0 | Điểm 0 ngay từ nghiệm nền, có thể dừng sớm |
| Hai trọng số 5, 5 | Có nghiệm điểm 0 |
| Hai trọng số 2, 9 | Điểm tối ưu 7, cận chẵn lẻ không chặt |
| 8, 7, 6, 5 | Có thể đạt điểm 0; bước xấu không được làm mất best |
| Nhiều trọng số 10^9 | Tổng và điểm không tràn int64 |
| Hạ ngân sách tìm kiếm gần 0 | Vẫn xuất nghiệm nền hợp lệ |
| Buộc dừng trong lúc dựng restart | Không công bố vùng đệm chưa hoàn chỉnh |

Với n rất nhỏ, có thể duyệt 2^n cách chia bằng một bộ kiểm tra độc lập để biết tối ưu thật. So sánh đó đo chất lượng nghiệm, không biến heuristic thành thuật toán chính xác trên mọi n.

### Kiểm tra hành vi theo thời gian

Để gỡ lỗi, ghi nhật ký ra stderr hoặc tắt hẳn trong bản gửi chấm:

~~~text
thời gian | số bước | currentScore | bestScore | số lần restart
~~~

Đối với bài cực tiểu hóa, bestScore phải tạo thành dãy không tăng. Nếu sau restart bestScore tăng, mã đã đặt lại nhầm best hoặc làm thay đổi bản chụp.

Ngoài tổng thời gian, đo cả:

- Thời điểm vòng tìm kiếm thực sự kết thúc.
- Thời gian đối chiếu và xuất đầu ra.
- Lần sao chép best chậm nhất quan sát được.
- Các trường hợp chạy gần hoặc vượt giới hạn.

Không chạy nhiều phiên nặng cạnh nhau rồi suy ra ngân sách hợp lý cho một phiên đơn. Cũng không suy ra an toàn từ một máy nhanh hơn máy chấm.

## 10. Bài tập tự đối chiếu

### Bài 1: Tính phần còn lại

Giới hạn tổng là 3.000 ms. Chọn dự phòng kết thúc 250 ms. Đọc dữ liệu và dựng nghiệm nền đã tốn 400 ms. Còn bao nhiêu cho tìm kiếm? Nếu chia đều 5 lát thì mỗi lát dài bao nhiêu?

### Bài 2: Bắt lỗi vòng đời nghiệm

Một chương trình giữ bestScore tốt nhất, nhưng cuối chương trình in current. Vòng tìm kiếm chỉ chấp nhận bước tốt hơn; mỗi 1.000 bước, current được khởi tạo ngẫu nhiên lại. Chương trình có an toàn không?

### Bài 3: Cân nhắc restart

Trong tổng ngân sách 1.200 ms, một lần chạy dài có xác suất 0,55 đạt ngưỡng mong muốn. Ba lần chạy 400 ms độc lập có xác suất thành công mỗi lần là 0,25. Bỏ qua chi phí khởi tạo, phương án nào có xác suất đạt ngưỡng cao hơn?

### Bài 4: Chi phí ẩn của checkpoint

Mỗi lần cải thiện sao chép n = 100.000 nhãn. Có 2.000 lần cải thiện. Có thể bỏ qua chi phí sao chép chỉ vì một phép đổi nhãn là O(1) không?

### Tự đối chiếu

1. Deadline mềm là 2.750 ms; còn 2.350 ms tìm kiếm; mỗi lát 470 ms.
2. Không. Restart có thể làm current xấu đi. Phải giữ cả cấu hình best độc lập và xuất nó.
3. Ba lần chạy cho xác suất 1 − 0,75^3 = 0,578125, lớn hơn 0,55 trong các giả thiết đã nêu. Không được suy rộng khi các lần chạy phụ thuộc nhau hoặc có chi phí khởi tạo đáng kể.
4. Không. Riêng sao chép đã ghi 200 triệu nhãn; phải đưa chi phí đó vào mô hình và đo thực tế.

## 11. Checklist ngắn trước khi nộp

- Hiểu hệ thống chấm cần tối ưu chính xác hay chỉ chấm chất lượng nghiệm.
- Có best hợp lệ trước khi chạy heuristic.
- current và best không dùng chung vùng dữ liệu có thể bị sửa.
- Điểm best luôn thuộc đúng nghiệm best.
- Mọi deadline dùng cùng mốc bắt đầu.
- Khởi tạo, đánh giá, checkpoint và đầu ra đều được tính vào ngân sách.
- Một bước hoặc một lô không dài hơn phần thời gian an toàn còn lại.
- Restart không xóa kỷ lục cũ.
- Đầu ra cuối là best và đúng định dạng đề.
- Hết ngân sách tìm kiếm thì kết thúc gọn, không chờ hệ thống chấm cưỡng chế dừng.

Điểm cốt lõi: **thời gian tìm kiếm là tài nguyên hữu hạn; nghiệm tốt nhất là tài sản phải bảo toàn**. Một heuristic đáng tin cậy luôn có thứ hợp lệ để trả về, biết lúc nào phải ngừng tìm và không đánh mất kết quả đã đạt được.
