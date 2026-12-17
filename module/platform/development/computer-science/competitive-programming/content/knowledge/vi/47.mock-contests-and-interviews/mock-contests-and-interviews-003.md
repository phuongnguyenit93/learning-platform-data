# Tự dựng lại lời giải cho bài bỏ dở và kiểm chứng bằng ca nhỏ sau kỳ thi

Một bài bỏ dở chỉ trở thành bài học khi bạn chỉ ra được ba điều: đã hiểu sai hoặc thiếu điều gì, lời giải mới dựa vào lập luận nào, và ca kiểm thử nào phân biệt lời giải mới với phương án cũ. Đọc lời giải rồi chép lại mã có thể tạo cảm giác quen thuộc nhưng chưa chứng minh rằng bạn tự giải được bài đó.

Trong lượt **thi-thu-90-phut**, thời gian thi dừng ở phút 90. Việc giải tiếp sau đó thuộc phần luyện tập, không làm tăng điểm thi đã chốt. Bài học này tập trung vào phần việc sau lượt thi: tự dựng lại lời giải cho một bài bỏ dở, tìm phản ví dụ nhỏ, rồi kiểm chứng cài đặt. Không cần làm lại toàn bộ ba đề cùng lúc.

## 1. Kết quả cần có sau một lượt phân tích

Với một bài bỏ dở, hãy tạo được một hồ sơ ngắn gồm:

- Đặc tả bài toán bằng lời của bạn, đủ giới hạn và quy ước.
- Phương án đã thử, lý do thất bại và một ca nhỏ thể hiện lỗi đó.
- Lời giải mới với trạng thái hoặc bất biến, chứng minh đúng và độ phức tạp.
- Mã nguồn, cách kiểm tra và kết quả có nguồn gốc rõ ràng.
- Phần còn chưa tự làm được, nếu có.

Phân biệt mức trợ giúp theo quá trình thực tế:

| Nhãn | Cách hiểu |
|---|---|
| Tự dựng lại | Chưa xem gợi ý, lời giải hay mã nguồn của người khác cho bài đang xét |
| Có trợ giúp | Đã dùng gợi ý hoặc lời giải; ghi rõ phần nào được hỗ trợ |
| Làm lại đề đã biết | Từng biết lời giải trước lượt làm này, dù hiện tại không mở tài liệu |

Các nhãn này không phải điểm thưởng hay hình phạt. Chúng giúp bạn biết mình đang đo năng lực tìm lời giải mới hay khả năng nhớ và tái hiện lời giải cũ.

## 2. Bắt đầu từ bằng chứng của lượt thi

Giữ nguyên mã cuối lượt thi và nhật ký trước khi sửa. Những trường sau trong nhật ký của buổi thi vẫn hữu ích:

~~~csv
problem,opened_min,idea_min,submitted_min,verdict,first_error,next_action
~~~

Với bài chưa nộp, ghi thời điểm dừng và vướng mắc; đừng tự điền một kết quả chấm chưa có. Tạo phần ghi chú sau thi riêng để không trộn thời gian luyện tập vào 90 phút thi.

Trước khi viết mã mới, trả lời ba câu:

1. **Tôi đã tiến đến đâu?** Chưa hiểu đề, có ý tưởng nhưng chưa chứng minh, đã có mã, hay mã sai một ca cụ thể?
2. **Bằng chứng thất bại là gì?** Một kết quả chấm thực tế, một ca tự kiểm tra, hay chỉ là lo ngại về độ phức tạp?
3. **Bước tiếp theo nhỏ nhất là gì?** Làm rõ một quy ước, dựng bộ vét cạn, bác bỏ một lựa chọn tham lam, hay kiểm tra một đoạn chuyển trạng thái?

Ví dụ, “chưa AC” chưa đủ để chẩn đoán. “Đã có mã nhưng truy cập dp[-1] khi đồng xu lớn hơn tổng đang xét” là một giả thuyết cụ thể có thể kiểm tra. Ngược lại, nếu mã chạy đúng trên vài ví dụ nhưng có hai vòng lặp đến một tỷ phép xử lý, vấn đề trước mắt là khả năng đáp ứng giới hạn, chưa hẳn là lỗi chỉ số.

## 3. Tự dựng lại lời giải trước khi tìm gợi ý

### 3.1. Viết lại hợp đồng đầu vào và đầu ra

Một mô hình sai không được cứu bằng nhiều ca kiểm thử. Hãy ghi rõ:

- Đối tượng đang xử lý: dãy, đồ thị, đoạn, số tiền hay tập trạng thái.
- Có được dùng lại phần tử không? Thứ tự có ảnh hưởng đến đáp án không?
- Cần tìm một lời giải bất kỳ, tối ưu giá trị, đếm số cách hay xuất cả phương án?
- Trường hợp không tồn tại lời giải được xuất thế nào?
- Kích thước lớn nhất, miền giá trị, kiểu số và quy ước chỉ số.

Nếu chỉ có ví dụ mà chưa có các điều kiện trên, đừng đoán thuật toán từ hình thức của ví dụ. Đọc lại đúng phát biểu đề đang giải.

### 3.2. Tách mô hình, thuật toán và cài đặt

Ba tầng này cần được xem riêng:

| Tầng | Câu hỏi kiểm tra |
|---|---|
| Mô hình | Tôi đang tối ưu đúng đại lượng và dùng đúng điều kiện của đề chưa? |
| Thuật toán | Vì sao không bỏ sót lời giải tốt hơn? Quy mô lớn nhất có xử lý nổi không? |
| Cài đặt | Các vòng lặp, khởi tạo, biên mảng và kiểu dữ liệu có thực hiện đúng thuật toán không? |

Một lỗi “dùng mỗi phần tử một lần” thay cho “được dùng vô hạn” có thể nằm ở cách hiểu đề hoặc ở thứ tự vòng lặp. Việc chỉ đổi vài dòng để một ca chạy đúng không cho biết bạn đã sửa đúng tầng nào.

### 3.3. Dùng ca nhỏ để suy luận, không chỉ để thử mã

Trước khi có lời giải nhanh, hãy tìm một cách chậm nhưng rõ ràng trên đầu vào rất nhỏ: liệt kê tập con, duyệt mọi hoán vị phù hợp, duyệt mọi trạng thái hoặc thử mọi lựa chọn tiếp theo có giới hạn.

Cách chậm có hai vai trò:

- Cho bạn nhìn thấy cấu trúc của lời giải tối ưu.
- Làm đáp án tham chiếu khi kiểm tra cách nhanh.

Giới hạn vét cạn phải được ghi rõ. Một cách đúng với kích thước 12 không tự nhiên trở thành lời giải dùng được khi kích thước là 200.000.

## 4. Bài minh họa để tự làm trước

Đây là một bài đổi tiền độc lập, dùng để thực hành quy trình phân tích bài bỏ dở. Các giới hạn bên dưới là của ví dụ này, không thay thế phát biểu của CSES 1634 trong buổi thi.

### Đề bài

Có **n** loại đồng xu với giá trị nguyên dương **c₁, c₂, …, cₙ**. Mỗi loại được dùng bao nhiêu lần cũng được. Tìm số đồng xu ít nhất để tạo đúng tổng **X**. Nếu không tạo được, xuất **-1**.

Giới hạn:

- 1 ≤ n ≤ 30.
- 0 ≤ X ≤ 100.000.
- 1 ≤ cᵢ ≤ 100.000.
- Giá trị các loại xu có thể trùng nhau.
- Không cần xuất các đồng xu đã dùng.

Đầu vào gồm n và X trên dòng đầu; dòng tiếp theo gồm n giá trị đồng xu.

~~~text
3 6
1 3 4
~~~

Trước khi đọc phần đối chiếu, hãy làm bốn việc:

1. Thử phương án “luôn lấy đồng xu lớn nhất không vượt số tiền còn lại”. Nó có luôn tối ưu không?
2. Tìm đáp án bằng tay cho ví dụ và giải thích vì sao không thể dùng ít đồng hơn.
3. Định nghĩa một trạng thái đủ để xây dựng lời giải đúng.
4. Viết ít nhất ba ca: tổng bằng 0, không thể tạo tổng, và cần dùng lặp lại một loại xu.

**Dừng ở đây nếu bạn muốn tự suy luận hoàn toàn. Phần tiếp theo có phản ví dụ, lời giải và mã đối chiếu.**

## 5. Phần tự đối chiếu: từ phản ví dụ đến quy hoạch động

### 5.1. Bác bỏ lựa chọn tham lam

Với các đồng xu 1, 3, 4 và X = 6:

- Lấy lớn nhất trước: 4 + 1 + 1, dùng 3 đồng.
- Một cách tốt hơn: 3 + 3, dùng 2 đồng.
- Một đồng không đủ vì không có đồng xu giá trị 6.

Vậy đáp án đúng là 2 và phương án tham lam sai. Phản ví dụ này đặc biệt hữu ích vì tham lam vẫn tạo được đúng tổng; nó cô lập lỗi **không tối ưu**, không bị lẫn với lỗi “không tạo được tổng”.

Nếu bộ kiểm tra đầu tiên tìm ra ca có các đồng xu 1, 3, 4, 100 và X = 6, có thể bỏ đồng 100 vì nó không tham gia bất kỳ cách tạo tổng 6 nào. Ca còn lại ngắn hơn và vẫn phân biệt hai phương án. Không cần khẳng định nó là phản ví dụ nhỏ nhất theo mọi thước đo.

Một phản ví dụ chỉ bác bỏ một mệnh đề. Nó không tự chứng minh phương án thay thế là đúng.

### 5.2. Chọn trạng thái và phép chuyển

Đặt **dp[s]** là số đồng xu ít nhất để tạo đúng tổng s:

- dp[0] = 0 vì tổng 0 dùng được 0 đồng.
- Ban đầu các tổng dương chưa tạo được có giá trị vô cùng.
- Với mỗi s từ 1 đến X, thử chọn đồng xu cuối cùng có giá trị c ≤ s.

Khi s − c đã tạo được, ta có ứng viên:

~~~text
dp[s - c] + 1
~~~

Lấy giá trị nhỏ nhất trong các ứng viên đó. Nếu không có ứng viên hợp lệ, s vẫn không tạo được.

Giá trị c luôn dương nên s − c < s. Vì vậy, khi duyệt s tăng dần, mọi trạng thái cần dùng đã được xử lý. Một loại đồng xu có thể xuất hiện nhiều lần thông qua nhiều bước chuyển; không có điều kiện “mỗi loại chỉ dùng một lần”.

Trong bài này, nếu tạo được tổng s thì số đồng xu cần dùng không vượt s vì mỗi đồng có giá trị ít nhất 1. Do đó có thể dùng **INF = X + 1** làm dấu không tới được, thay vì một hằng quá lớn dễ gây tràn số khi cộng.

### 5.3. Chứng minh đúng

Chứng minh bằng quy nạp theo s.

**Cơ sở:** dp[0] = 0 là tối ưu vì không thể dùng số đồng xu âm.

**Bước quy nạp:** Giả sử dp[t] đúng với mọi t < s.

Mỗi ứng viên dp[s − c] + 1 được tạo từ một cách tạo tổng s − c hợp lệ rồi thêm đồng c. Theo giả thiết quy nạp, nếu trạng thái đó tới được thì ứng viên là một lời giải hợp lệ cho s. Thuật toán không thể ghi một số nhỏ hơn tối ưu bằng một phương án không tồn tại.

Ngược lại, lấy một cách tối ưu tạo s, gọi đồng cuối là c. Phần còn lại tạo s − c. Nếu phần đó không tối ưu, thay nó bằng cách dùng ít đồng hơn sẽ cải thiện cả lời giải cho s, mâu thuẫn với tính tối ưu. Vì thuật toán xét c và đã tính đúng dp[s − c], nó sẽ xét được giá trị tối ưu.

Nếu s không tạo được, không thể có một ứng viên hợp lệ; nếu có, thêm c sẽ tạo được s. Hai chiều trên cho thấy dp[s] đúng, kể cả trường hợp không tồn tại lời giải.

### 5.4. Độ phức tạp và giới hạn sử dụng

Có X tổng cần xét và tối đa n loại xu cho mỗi tổng:

- Thời gian: O(nX).
- Bộ nhớ phụ cho bảng: O(X).
- Nếu tính cả danh sách xu: O(X + n).

Với giới hạn của ví dụ, có tối đa 3.000.000 lần xét một đồng xu trong vòng lặp chính. Đây là ước lượng số bước, không phải số mili giây hay bằng chứng vượt qua một giới hạn thời gian cụ thể. Với X lớn hơn nhiều, phải đánh giá lại phương án; không suy từ các ca nhỏ rằng mã sẽ đủ nhanh.

## 6. Mã C++17 và một bộ kiểm tra độc lập trên miền nhỏ

Hàm **min_coins_dp** thực hiện lời giải trên. Bộ tham chiếu dùng BFS:

- Một đỉnh là tổng đang có, từ 0 đến X.
- Có cạnh từ u đến u + c nếu không vượt X.
- Mỗi cạnh tương ứng việc thêm đúng một đồng xu.
- BFS tìm số cạnh ít nhất từ 0 đến X, chính là số đồng xu ít nhất.

Vì mọi đồng xu dương, một cách tạo đúng X không cần đi qua tổng lớn hơn X. BFS trên miền 0..X không loại bỏ lời giải hợp lệ nào.

Đây là một cách cài đặt khác với bảng tối ưu theo thứ tự tổng. Nó giúp bắt lỗi lập trình, nhưng vẫn cần kiểm tra đặc tả và chứng minh riêng: hai chương trình có thể cùng hiểu sai đề.

~~~cpp
#include <algorithm>
#include <iostream>
#include <queue>
#include <vector>

int min_coins_dp(const std::vector<int>& coins, int target) {
    const int INF = target + 1;
    std::vector<int> dp(target + 1, INF);
    dp[0] = 0;

    for (int sum = 1; sum <= target; ++sum) {
        for (int coin : coins) {
            if (coin <= sum && dp[sum - coin] != INF) {
                dp[sum] = std::min(dp[sum], dp[sum - coin] + 1);
            }
        }
    }
    return dp[target] == INF ? -1 : dp[target];
}

#ifdef LOCAL
int min_coins_bfs(const std::vector<int>& coins, int target) {
    std::vector<int> dist(target + 1, -1);
    std::queue<int> q;
    dist[0] = 0;
    q.push(0);

    while (!q.empty()) {
        int u = q.front();
        q.pop();

        for (int coin : coins) {
            // Viet dang nay de tranh cong vuot mien truoc khi kiem tra.
            if (coin > target - u) continue;
            int v = u + coin;
            if (dist[v] == -1) {
                dist[v] = dist[u] + 1;
                q.push(v);
            }
        }
    }
    return dist[target];
}

bool self_check() {
    int checked = 0;

    // Moi tap con khong rong cua {1, 2, 3, 4, 5, 6}.
    for (int mask = 1; mask < (1 << 6); ++mask) {
        std::vector<int> coins;
        for (int value = 1; value <= 6; ++value) {
            if (mask & (1 << (value - 1))) coins.push_back(value);
        }

        for (int target = 0; target <= 20; ++target) {
            int got = min_coins_dp(coins, target);
            int expected = min_coins_bfs(coins, target);

            if (got != expected) {
                std::cerr << "Mismatch: target=" << target << " coins=";
                for (int coin : coins) std::cerr << coin << ' ';
                std::cerr << " dp=" << got << " bfs=" << expected << '\n';
                return false;
            }
            ++checked;
        }
    }

    // Bo sinh tap con khong tao gia tri trung lap; bo sung rieng.
    std::vector<int> duplicated = {2, 2, 3};
    if (min_coins_dp(duplicated, 7) != 3 ||
        min_coins_bfs(duplicated, 7) != 3) {
        std::cerr << "Duplicate-coin case failed\n";
        return false;
    }

    std::cout << "Compared " << checked
              << " generated cases; duplicate case passed\n";
    return true;
}
#endif

int main() {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);

#ifdef LOCAL
    return self_check() ? 0 : 1;
#else
    int n, target;
    if (!(std::cin >> n >> target)) return 0;

    std::vector<int> coins(n);
    for (int& coin : coins) std::cin >> coin;

    std::cout << min_coins_dp(coins, target) << '\n';
    return 0;
#endif
}
~~~

Khi lưu mã vào một tệp, có thể dùng hai chế độ biên dịch:

~~~text
g++ -std=c++17 -O2 main.cpp -o main
g++ -std=c++17 -O2 -DLOCAL main.cpp -o check
~~~

Chế độ thường đọc đầu vào và in đáp án. Chế độ LOCAL tự chạy bộ so sánh, không đọc bài từ đầu vào.

Có 2⁶ − 1 = 63 tập con không rỗng và 21 giá trị đích từ 0 đến 20, nên có **1.323 ca sinh**, cùng một ca bổ sung có giá trị xu trùng. Nếu tất cả phép so sánh đều khớp, chương trình được thiết kế để in:

~~~text
Compared 1323 generated cases; duplicate case passed
~~~

Đây là **đầu ra dự kiến của bộ kiểm tra**, không phải báo cáo đã chạy mã hay được hệ thống chấm chấp nhận.

## 7. Chọn ca nhỏ có mục đích

Không chỉ kiểm tra lại ví dụ của đề. Mỗi ca nên có một lỗi cụ thể để bắt.

| Các giá trị xu | X | Đáp án | Điều cần kiểm tra |
|---|---:|---:|---|
| 5 | 0 | 0 | Khởi tạo tổng rỗng, không nhầm với không có lời giải |
| 4, 6 | 7 | -1 | Tổng không tới được, không cộng từ trạng thái vô cùng |
| 2 | 6 | 3 | Cho phép dùng lại một loại xu |
| 1, 3, 4 | 6 | 2 | Phương án tham lam cho lời giải không tối ưu |
| 7 | 3 | -1 | Đồng xu lớn hơn tổng, không truy cập chỉ số âm |
| 2, 2, 3 | 7 | 3 | Giá trị trùng không làm thay đổi yêu cầu tối thiểu số đồng |

Sau các ca có đáp án bằng tay, dùng bộ sinh để mở rộng phạm vi. Bộ sinh ở trên kiểm tra hết một miền nhỏ, nhưng **không** kiểm tra hết miền đầu vào của đề minh họa. Nó không bao phủ mọi giá trị lớn, mọi số loại xu hay mọi dạng lặp.

Một số quan hệ hữu ích để kiểm tra thêm:

- Đảo thứ tự danh sách xu không đổi đáp án.
- Thêm một bản sao của loại xu đang có không đổi đáp án.
- Thêm một loại xu lớn hơn X không đổi đáp án.
- Thêm một loại xu có thể làm đáp án tốt hơn hoặc giữ nguyên. Khi so sánh, xem -1 là không tới được, không dùng thứ tự số học thông thường của -1.

Các quan hệ này giúp tìm lỗi ngay khi chưa biết đáp án cụ thể. Tuy nhiên, một chương trình luôn in 0 cũng thỏa nhiều tính chất bất biến, nên không thể thay thế toàn bộ kiểm tra bằng chúng.

## 8. Khi hai chương trình lệch nhau: rút gọn trước, sửa sau

Đừng sửa cả thuật toán ngay khi thấy một dòng “Mismatch”. Trước hết, lưu lại:

- Đầu vào cụ thể; nếu sinh ngẫu nhiên thì thêm hạt giống và cách sinh.
- Đầu ra của từng chương trình.
- Điều kiện hợp lệ của đầu vào.
- Giả thuyết lỗi cần giữ trong quá trình rút gọn.

Một quy trình rút gọn đơn giản:

1. Thử bỏ từng phần tử hoặc từng cạnh không cần thiết.
2. Thử giảm kích thước và giá trị mà không vi phạm ràng buộc.
3. Sau mỗi thay đổi, chạy lại cả hai chương trình.
4. Chỉ giữ thay đổi nếu sự khác nhau vẫn còn.
5. Khi ca đã nhỏ, tính tay đáp án để xác định bên nào sai.

Với bài đồng xu, không cho phép rút giá trị về 0 hoặc âm, vì như vậy đã đổi mô hình. Nếu đang điều tra lỗi tối ưu của tham lam trên các tổng luôn tạo được, có thể giữ loại xu 1 để không trộn thêm lỗi bế tắc.

Không mặc định bộ tham chiếu đúng chỉ vì nó chậm. Kiểm tra nó trên các ca biết đáp án, đọc lại quy tắc chuyển và giới hạn miền duyệt. Nếu hai mã cho cùng kết quả sai, so sánh chéo sẽ không phát hiện được.

Sau khi sửa, giữ phản ví dụ đã rút gọn làm **ca hồi quy**: ca cũ phải tiếp tục đúng qua các lần sửa sau. Chạy lại các ca khác để phát hiện tác dụng phụ. Mục tiêu không phải “làm ca này xanh” mà là sửa nguyên nhân khiến cả một lớp ca bị sai.

## 9. Kiểm tra đúng và kiểm tra nhanh là hai việc khác nhau

Bộ vét cạn nhỏ hỗ trợ kiểm tra tính đúng. Nó không chứng minh lời giải đáp ứng giới hạn thời gian hoặc bộ nhớ.

Sau khi có lập luận và kiểm tra nhỏ:

- Ước lượng theo giới hạn lớn nhất, không chỉ theo đầu vào mẫu.
- Chạy các dạng đầu vào lớn có khả năng ép đường xử lý nặng nhất.
- Khi so sánh hai cài đặt, dùng cùng đầu vào, tùy chọn biên dịch và môi trường.
- Ghi thời gian đo thật, không đổi O(nX) thành một con số thời gian tưởng tượng.
- Tách số đo bộ nhớ của cả tiến trình khỏi dung lượng lý thuyết của một mảng.

Nếu dùng BFS làm bộ tham chiếu trên tổng nhỏ, không cần ép nó chạy trên mọi giới hạn lớn chỉ để “thi đấu tốc độ” với DP. Một phép so sánh hiệu năng chỉ có ý nghĩa khi cả hai phương án đáp ứng cùng đặc tả và quy mô được công bố.

## 10. Ghi kết luận sau thi mà không tự đánh lừa mình

Có thể kết thúc hồ sơ của bài bằng mẫu sau:

~~~text
Bài / mã đề:
Trạng thái khi hết phút 90:
Vướng mắc thật sự:
Phương án bị bác bỏ:
Ca nhỏ phân biệt phương án sai và đúng:
Ý tưởng mới:
Trạng thái / bất biến:
Lý do đúng:
Thời gian và bộ nhớ theo ràng buộc:
Kiểm tra đã thực hiện:
Nguồn kết quả: tự tính tay / chạy local / hệ thống chấm
Mức trợ giúp:
Điều cần thử lại từ tệp trống:
~~~

Chỉ điền những kiểm tra đã thực sự làm. Ví dụ:

- “Khớp bộ tham chiếu trên miền nhỏ đã liệt kê” không có nghĩa là đã AC.
- “Chưa chấm, đã tự kiểm tra” không có nghĩa là sai.
- “AC sau thời hạn” là kết quả luyện tập sau thi, không được cộng vào điểm 90 phút.
- “Đã hiểu lời giải sau khi đọc” chưa tương đương “tự tìm ra lời giải”.

Trong bối cảnh buổi luyện, sau bảy ngày hãy thử lại từ tệp trống và ghi rõ đây là đề đã biết. Nếu chưa khôi phục được trạng thái, chứng minh hoặc ca phản ví dụ mà không nhìn tài liệu, đó chính là phần cần luyện tiếp, không phải lý do để giấu mức trợ giúp.

## 11. Checklist trước khi khép lại một bài bỏ dở

- [ ] Giữ được bằng chứng từ lượt thi và không sửa điểm thi sau hạn.
- [ ] Diễn đạt lại đúng mục tiêu, điều kiện dùng lại và giới hạn.
- [ ] Thử tự dựng lời giải trước khi xem gợi ý; đã ghi mức trợ giúp nếu có.
- [ ] Có ít nhất một ca nhỏ bác bỏ phương án sai hoặc làm rõ vướng mắc.
- [ ] Lời giải mới có lập luận đúng, không chỉ có mã.
- [ ] Độ phức tạp phù hợp với ràng buộc đã xác nhận.
- [ ] Các ca biên và bộ tham chiếu có phạm vi rõ ràng.
- [ ] Kết quả chạy local được tách khỏi kết quả hệ thống chấm.
- [ ] Phản ví dụ đã lưu thành ca hồi quy.
- [ ] Có thể giải thích ngắn gọn: “Vì sao cách cũ sai, vì sao cách mới đúng?”

Một lượt phân tích tốt không nhất thiết kết thúc bằng việc hiểu mọi bài trong đề. Nó kết thúc khi bạn biến một chỗ mắc cụ thể thành một lập luận có thể trình bày, một chương trình có thể kiểm tra, và một bằng chứng nhỏ đủ để không lặp lại lỗi cũ.
