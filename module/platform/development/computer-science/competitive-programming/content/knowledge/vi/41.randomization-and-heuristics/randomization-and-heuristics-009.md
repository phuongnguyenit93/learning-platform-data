# Nhận diện giới hạn của heuristic trong bài yêu cầu đáp án chính xác

Trong luyện giải lập trình, một lời giải chạy nhanh và thường tìm được kết quả tốt chưa chắc là lời giải được chấp nhận. Khi đề yêu cầu đáp án chính xác, thuật toán phải trả đúng kết quả trên mọi đầu vào hợp lệ trong phạm vi đã nêu, hoặc thuộc một mô hình ngẫu nhiên có bảo đảm sai số phù hợp với bài toán. “Đã chạy nhiều lần và chưa thấy sai” không thay thế cho một lập luận đúng đắn.

Bài này tập trung vào cách nhận ra lúc nào heuristic chỉ là công cụ hỗ trợ, lúc nào nó chưa đủ để nộp, và cách dùng nó mà không làm mất tính chính xác của lời giải.

## 1. Mục tiêu và kiến thức cần có

Sau bài học, bạn có thể:

- Phân biệt một phương án hợp lệ, một phương án tốt và một phương án tối ưu.
- Tìm điểm thiếu bảo đảm trong các lời giải tham lam, tìm kiếm cục bộ và thử ngẫu nhiên.
- Tạo phản ví dụ nhỏ thay vì chỉ thử dữ liệu ngẫu nhiên lớn.
- Dùng heuristic để tìm cận, sắp thứ tự tìm kiếm hoặc tạo đáp án ban đầu cho một thuật toán chính xác.
- Chọn cách kiểm tra phù hợp với ràng buộc thời gian, bộ nhớ và kiểu chấm của đề.

Bạn nên biết vòng lặp, mảng, tổng độ phức tạp và ý tưởng cơ bản của quy hoạch động. Phần mã minh họa dùng C++17.

## 2. Trước hết, xác định đề đang yêu cầu điều gì

### 2.1. Ba mức kết luận khác nhau

Với một bài toán tối ưu hóa cực tiểu:

- **Hợp lệ:** phương án thỏa mọi ràng buộc.
- **Tốt:** giá trị mục tiêu khá nhỏ theo một tiêu chí so sánh.
- **Tối ưu:** không tồn tại phương án hợp lệ nào có giá trị nhỏ hơn.

Ví dụ, cần chia các công việc lên hai máy để thời gian hoàn thành tất cả công việc nhỏ nhất. Một cách chia mỗi việc cho đúng một máy là hợp lệ. Một cách chia có thời gian 17 có thể khá tốt. Nhưng nếu có cách chia thời gian 15 thì đáp án 17 vẫn sai trong bài chấm đúng giá trị tối ưu.

Tương tự, một đường đi nối được hai đỉnh chưa chắc là đường đi ngắn nhất; một tập phần tử không vượt sức chứa chưa chắc có tổng giá trị lớn nhất.

### 2.2. Kiểu chấm không tự thay đổi yêu cầu chính xác

| Đề yêu cầu | Điều phải bảo đảm | Điều chưa đủ |
|---|---|---|
| In giá trị tối ưu | Giá trị bằng tối ưu thực sự | Giá trị gần tối ưu |
| In bất kỳ cấu hình thỏa điều kiện | Cấu hình thỏa đầy đủ điều kiện | Chỉ đúng phần lớn điều kiện |
| In một cấu hình tối ưu | Vừa hợp lệ, vừa đạt giá trị tối ưu | Chỉ kiểm tra được tính hợp lệ |
| Trả lời có hoặc không | Kết luận đúng cả hai chiều | Không tìm thấy nên đoán là không |
| Kết quả số thực với sai số cho phép | Đạt đúng tiêu chuẩn sai số của đề | Sai ít trên vài ví dụ |
| Bài chấm điểm theo chất lượng | Tối ưu điểm trong ngân sách cho phép | Tự mặc định đây là kiểu chấm của mọi bài tối ưu |

Có bộ chấm riêng không đồng nghĩa với việc đáp án gần đúng được chấp nhận. Bộ chấm có thể chỉ cho phép nhiều cấu hình **cùng hợp lệ hoặc cùng tối ưu**, thay vì một chuỗi kết quả cố định.

Trước khi chọn thuật toán, hãy ghi thành một câu: “Chương trình cần bảo đảm điều gì trên mọi test hợp lệ?”

## 3. Heuristic là gì, và không đồng nghĩa với điều gì?

Trong bài này, heuristic là quy tắc tìm kiếm hoặc lựa chọn nhằm tìm nhanh một phương án tốt, nhưng chưa có bảo đảm đạt đúng mục tiêu mà đề yêu cầu trên mọi đầu vào.

Một số ví dụ:

- Luôn chọn công việc lớn nhất còn lại rồi đưa vào máy đang ít tải nhất.
- Trong bài ba lô 0/1, chọn đồ vật theo tỉ số giá trị trên khối lượng.
- Đổi một vài thành phần của phương án hiện tại cho đến khi không cải thiện được nữa.
- Xáo trộn thứ tự nhiều lần và giữ kết quả tốt nhất.
- Chỉ giữ một số trạng thái “có vẻ triển vọng” để giảm bộ nhớ.

Tuy nhiên, không thể chỉ nhìn tên kỹ thuật để kết luận:

- **Tham lam không nhất thiết là heuristic.** Nếu có chứng minh lựa chọn tham lam luôn dẫn đến đáp án tối ưu cho đúng bài đang xét, đó là thuật toán chính xác.
- **Ngẫu nhiên không nhất thiết là gần đúng.** Một thuật toán có thể dùng ngẫu nhiên để chọn thứ tự xử lý nhưng vẫn kiểm tra đầy đủ và luôn trả kết quả đúng khi kết thúc.
- **Tìm kiếm không nhất thiết là chính xác.** Nếu cắt bỏ nhánh chỉ vì “trông không tốt” mà không có cận hợp lệ, thuật toán có thể bỏ mất nghiệm tối ưu.
- **Thuật toán xấp xỉ có bảo đảm vẫn chưa phải thuật toán chính xác.** Bảo đảm kết quả không quá một hệ số nhất định so với tối ưu không có nghĩa là kết quả bằng tối ưu.

Câu hỏi quan trọng là: **Vì sao phương án tốt hơn không thể bị bỏ sót?**

## 4. Ví dụ xuyên suốt: chia công việc cho hai máy

### 4.1. Phát biểu bài toán

Có \(n\) công việc. Công việc thứ \(i\) mất \(t_i\) đơn vị thời gian. Mỗi việc phải giao nguyên vẹn cho một trong hai máy giống nhau. Mỗi máy xử lý các việc được giao lần lượt, bắt đầu từ thời điểm 0, không có chi phí chuyển đổi.

Nếu tổng thời gian trên hai máy là \(L_A\) và \(L_B\), thời gian hoàn thành toàn bộ là:

\[
C = \max(L_A, L_B).
\]

Hãy tìm giá trị nhỏ nhất của \(C\).

Trong phiên bản minh họa:

\[
1 \le n \le 200,\qquad 1 \le t_i \le 1000.
\]

Đầu vào gồm \(n\), sau đó là \(n\) thời gian nguyên. Đầu ra chỉ cần một số nguyên là thời gian hoàn thành nhỏ nhất, không cần in cách chia.

### 4.2. Một heuristic tự nhiên

Quy tắc:

1. Sắp các công việc theo thời gian giảm dần.
2. Lần lượt đưa mỗi việc vào máy có tổng tải hiện tại nhỏ hơn.
3. Nếu hòa, chọn máy A.

Với các thời gian:

\[
8,\ 7,\ 6,\ 5,\ 4,
\]

ta có:

| Việc vừa giao | Máy nhận | Tải A | Tải B |
|---|---|---:|---:|
| 8 | A | 8 | 0 |
| 7 | B | 8 | 7 |
| 6 | B | 8 | 13 |
| 5 | A | 13 | 13 |
| 4 | A | 17 | 13 |

Heuristic trả về 17.

Nhưng ta có thể chia:

- Máy A: \(8 + 7 = 15\).
- Máy B: \(6 + 5 + 4 = 15\).

Tổng thời gian là 30. Dù chia thế nào, máy bận hơn cũng phải mất ít nhất \(30/2 = 15\). Vì đã xây dựng được cách chia đạt 15, đây là đáp án tối ưu.

**Điểm sai không nằm ở tính hợp lệ:** phương án 17 hoàn toàn hợp lệ. Điều thiếu là bảo đảm tối ưu.

### 4.3. Tối ưu cục bộ chưa phải tối ưu toàn cục

Xét phương án heuristic vừa tạo:

- A chứa \(8, 5, 4\), tổng 17.
- B chứa \(7, 6\), tổng 13.

Nếu chỉ cho phép chuyển **một công việc** sang máy còn lại và chỉ chấp nhận bước làm giảm nghiêm ngặt thời gian hoàn thành:

- Chuyển việc 4 từ A sang B cho tải \(13,17\): không giảm.
- Chuyển việc 5 cho tải \(12,18\): xấu hơn.
- Chuyển việc 8 cho tải \(9,21\): xấu hơn.
- Chuyển bất kỳ việc nào từ B sang A cũng làm tải A tăng.

Thuật toán dừng ở 17 dù tối ưu là 15. Nó chỉ đạt tối ưu cục bộ theo **lân cận đang chọn**.

Trong ví dụ này, đổi chỗ việc 8 và việc 6 sẽ đưa tải về \(15,15\). Nhưng việc thêm phép đổi chỗ chỉ sửa được phản ví dụ này, không tự chứng minh quy tắc mới đúng với mọi dữ liệu.

## 5. Các dấu hiệu thường gặp của một bảo đảm còn thiếu

### 5.1. Chọn theo một chỉ số mà không có định lý hỗ trợ

Với ba lô 0/1 sức chứa 50:

| Đồ vật | Khối lượng | Giá trị | Giá trị / khối lượng |
|---|---:|---:|---:|
| A | 10 | 60 | 6 |
| B | 20 | 100 | 5 |
| C | 30 | 120 | 4 |

Chọn theo tỉ số giảm dần lấy A và B, tổng giá trị 160, còn sức chứa 20 nên không lấy được C.

Lấy B và C cho khối lượng 50, giá trị 220. Đây cũng là tối ưu trong ví dụ vì các cặp còn lại có giá trị nhỏ hơn, còn lấy cả ba vượt sức chứa.

Quy tắc tỉ số phù hợp với bài cho phép lấy một phần đồ vật, nhưng không tự chuyển thành lời giải chính xác cho bài 0/1. Một thay đổi nhỏ trong mô hình có thể làm mất chứng minh cũ.

### 5.2. “Không tìm thấy” bị biến thành “không tồn tại”

Nếu thử một triệu cấu hình mà không thấy cấu hình hợp lệ, bạn mới biết rằng những cấu hình đã thử không thỏa yêu cầu.

Muốn kết luận không tồn tại, cần một lập luận khác, chẳng hạn:

- Đã duyệt hết không gian cấu hình.
- Quy hoạch động bao phủ hết trạng thái cần thiết.
- Một bất biến hoặc điều kiện cần chứng minh sự bất khả thi.

Số lần thử lớn không tự biến tìm kiếm chưa đầy đủ thành tìm kiếm đầy đủ.

### 5.3. Cắt bớt trạng thái chỉ dựa vào vẻ ngoài

Giả sử sau mỗi bước chỉ giữ 100 trạng thái có điểm hiện tại cao nhất. Một trạng thái điểm thấp ở hiện tại vẫn có thể dẫn đến đáp án tốt nhất ở tương lai.

Muốn bỏ một trạng thái an toàn, cần chứng minh nó bị trạng thái khác **thống trị** trong mọi phần tiếp diễn liên quan, hoặc có một cận chứng minh nó không thể cải thiện đáp án. “Thường không hữu ích” chưa phải điều kiện loại bỏ đúng.

### 5.4. Quy tắc hòa bị bỏ qua

Nếu nhiều lựa chọn có cùng điểm, thứ tự duyệt hoặc quy tắc phá hòa có thể quyết định kết quả cuối cùng.

Hãy thử:

- Hoán vị đầu vào.
- Nhiều giá trị bằng nhau.
- Nhiều lựa chọn cùng điểm trước một lựa chọn quan trọng ở cuối.

Một thuật toán được kỳ vọng chính xác cần được chứng minh với quy tắc hòa đang cài đặt, hoặc chứng minh mọi cách phá hòa đều an toàn.

## 6. Lặp ngẫu nhiên có giải quyết được vấn đề không?

### 6.1. Phải có mô hình xác suất trước khi có con số tin cậy

Giả sử một lần chạy tìm được đáp án tối ưu với xác suất ít nhất \(p>0\) **trên từng đầu vào hợp lệ**. Nếu các lần chạy độc lập, sau \(k\) lần xác suất chưa tìm được tối ưu không quá:

\[
(1-p)^k.
\]

Công thức này không giúp xác định độ tin cậy nếu bạn không biết một cận dưới hợp lệ cho \(p\). “Trên bộ test tự tạo, thành công 99%” không chứng minh \(p \ge 0{,}99\) trên mọi đầu vào.

Ngoài ra:

- Dùng lại cùng hạt giống và cùng luồng xử lý có thể tạo lại đúng các lần thử cũ.
- Các lần thử liên quan chặt chẽ không tự thỏa giả định độc lập.
- Với bài cực tiểu, nếu mọi ứng viên đều đã được kiểm tra hợp lệ, giữ ứng viên có giá trị nhỏ nhất sẽ giữ được tối ưu nếu từng tìm thấy nó.
- Với một bài tổng quát, có ít nhất một câu trả lời đúng trong nhiều lần chạy chưa chắc giúp nhận ra câu trả lời nào đúng.

Không nên gắn một con số xác suất đẹp vào một heuristic chỉ vì chương trình có dùng bộ sinh số ngẫu nhiên.

### 6.2. Phân biệt hai kiểu thuật toán ngẫu nhiên

| Kiểu | Bảo đảm về kết quả | Điều còn cần xem xét |
|---|---|---|
| Las Vegas | Kết quả đúng khi thuật toán kết thúc | Thời gian chạy và khả năng vượt giới hạn |
| Monte Carlo | Có thể trả lời sai với một xác suất được phân tích | Cận xác suất sai, giả định và cách khuếch đại |
| Thử ngẫu nhiên chưa có phân tích | Chưa có bảo đảm tương ứng | Không thể tự coi là hai kiểu có bảo đảm ở trên |

Trong thực hành thi, một số lời giải ngẫu nhiên được dùng khi đã phân tích xác suất sai rất nhỏ. Điều đó khác về bản chất với việc chỉ xáo trộn nhiều lần rồi hy vọng.

Ngay cả một thuật toán luôn đúng khi hoàn thành cũng có thể nhận TLE nếu thời gian vượt giới hạn. Tính đúng đắn và khả năng chạy kịp là hai nghĩa vụ riêng.

### 6.3. Giới hạn thời gian làm thay đổi lời hứa

Một tìm kiếm chính xác có thể được chạy theo thứ tự ngẫu nhiên. Nhưng nếu thêm điều kiện “hết 0,9 giây thì dừng và in phương án tốt nhất”, lời hứa đã thay đổi.

Nếu chưa chứng minh tối ưu trước khi dừng:

- Phương án tốt nhất hiện có chỉ là một cận trên cho bài cực tiểu.
- Không còn được gọi kết quả đó là tối ưu.
- Nếu chưa tìm thấy phương án nào, cũng không được suy ra vô nghiệm.

“Có thể dừng sớm” chỉ giữ tính chính xác khi đã đạt một tiêu chuẩn kết thúc có chứng minh.

## 7. Chuyển ví dụ sang một lời giải chính xác

Ràng buộc của bài chia hai máy cho:

\[
S = \sum_{i=1}^{n} t_i \le 200\,000.
\]

Giá trị tổng đủ nhỏ để dùng quy hoạch động theo tổng thời gian. Đây là lúc cần đọc cả **độ lớn giá trị**, không chỉ đọc \(n\).

### 7.1. Chuyển thành bài tổng tập con

Nếu một máy nhận các công việc có tổng \(s\), máy kia có tổng \(S-s\). Mọi cách chia hai máy tương ứng với một tập con công việc.

Do có thể đổi tên hai máy, chỉ cần xét tổng của máy ít tải hơn:

\[
0 \le s \le \lfloor S/2 \rfloor.
\]

Với những tổng \(s\) đạt được trong khoảng này, thời gian hoàn thành là \(S-s\). Vì vậy cần tìm tổng đạt được lớn nhất không vượt \(S/2\).

### 7.2. Trạng thái và chuyển trạng thái

Đặt:

> `reachable[s]` đúng khi có thể chọn một tập con của các công việc đã xử lý có tổng đúng bằng \(s\).

Ban đầu chỉ có tổng 0 đạt được.

Khi thêm một công việc có thời gian \(w\):

- Không lấy công việc: giữ trạng thái cũ.
- Lấy công việc: từ tổng \(s-w\) tạo tổng \(s\).

Cập nhật \(s\) theo thứ tự **giảm dần** để mỗi công việc chỉ được dùng một lần. Nếu cập nhật tăng dần, trạng thái vừa tạo có thể bị dùng lại ngay trong cùng lượt, làm sai mô hình 0/1.

### 7.3. Cài đặt C++17

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;

    vector<int> t(n);
    int total = 0;
    for (int &w : t) {
        cin >> w;
        total += w;
    }

    int half = total / 2;
    vector<unsigned char> reachable(half + 1, 0);
    reachable[0] = 1;

    for (int w : t) {
        for (int s = half; s >= w; --s) {
            if (reachable[s - w]) {
                reachable[s] = 1;
            }
        }
    }

    int best = half;
    while (!reachable[best]) {
        --best;
    }

    cout << total - best << '\n';
    return 0;
}
```

Ví dụ:

```text
Input
5
8 7 6 5 4

Output
15
```

Mã chỉ in giá trị tối ưu đúng như đề minh họa. Nếu đề yêu cầu in cả cách chia, cần lưu thêm thông tin truy vết phù hợp, không thể chỉ in bất kỳ cách chia có vẻ gần giá trị đó.

### 7.4. Vì sao đây là bảo đảm, không chỉ là một quy tắc khác?

**Bất biến:** sau khi xử lý \(i\) công việc, mảng đánh dấu đúng tất cả các tổng không vượt `half` có thể tạo từ \(i\) công việc đó.

- Với 0 công việc, chỉ tổng 0 đạt được.
- Mọi tập con sau khi thêm việc \(i\) hoặc không chứa việc đó, hoặc chứa nó.
- Hai trường hợp tương ứng chính xác với giữ trạng thái cũ và chuyển từ tổng nhỏ hơn.
- Duyệt giảm dần bảo đảm trạng thái nguồn chưa sử dụng công việc đang xét.

Mọi cách chia có một máy ít tải hơn với tổng không vượt `half`. Quy hoạch động xét đủ các tổng như vậy; chọn tổng lớn nhất làm \(S-s\) nhỏ nhất. Vì thế không có cách chia tốt hơn bị bỏ sót.

### 7.5. Chi phí và giới hạn áp dụng

- Thời gian: \(O(nS)\).
- Bộ nhớ phụ của quy hoạch động: \(O(S)\), ngoài mảng đầu vào \(O(n)\).

Với phiên bản đã cho, có không quá khoảng 20 triệu lượt xét tổng ở các vòng lặp trong, và mảng trạng thái có không quá 100.001 phần tử.

Nếu \(t_i\) có thể lớn đến hàng tỉ, cách cấp phát theo \(S\) không còn phù hợp. Khi đó phải tìm một thuật toán chính xác khác dựa trên ràng buộc mới, chẳng hạn duyệt tập con khi \(n\) nhỏ hoặc chia đôi không gian tìm kiếm. Không được kết luận “DP quá lớn nên dùng heuristic cũng đúng”.

## 8. Dùng heuristic mà vẫn giữ được tính chính xác

Heuristic không vô dụng trong bài chính xác. Vấn đề là đặt nó ở vị trí không quyết định sai tính đúng đắn.

### 8.1. Tạo cận trên từ một phương án hợp lệ

Trong bài cực tiểu, nếu đã có phương án hợp lệ giá trị \(U\), ta biết:

\[
OPT \le U.
\]

Heuristic chia việc cho hai máy có thể cho \(U=17\). Đây là cận trên có ích, nhưng chưa phải chứng nhận tối ưu.

Một cận dưới cho bài này là:

\[
L = \max\left(\max_i t_i,\ \left\lceil \frac{S}{2} \right\rceil\right).
\]

Không thể hoàn thành nhanh hơn công việc dài nhất, cũng không thể nhanh hơn một nửa tổng tải làm tròn lên.

Do đó:

\[
L \le OPT \le U.
\]

Với ví dụ chính: \(15 \le OPT \le 17\). Khoảng này chưa xác định đáp án. Nếu tìm được phương án hợp lệ giá trị 15, hai cận gặp nhau và có thể dừng chính xác.

Lưu ý: cận dưới không phải lúc nào cũng đạt được. Với ba công việc \(2,2,2\), công thức cho \(L=3\), nhưng đáp án là 4.

### 8.2. Sắp thứ tự nhánh, không xóa nhánh tùy tiện

Trong quay lui hoặc nhánh cận:

- Duyệt lựa chọn có vẻ tốt trước để sớm tìm được cận trên nhỏ.
- Chỉ loại nhánh khi có chứng minh nhánh đó không thể cải thiện kết quả.
- Nếu không có chứng minh loại bỏ, vẫn phải tiếp tục xét nhánh.

Đối với bài cực tiểu, nếu cận dưới hợp lệ của một nhánh là \(B\), và đã có phương án hợp lệ giá trị \(U\), có thể bỏ nhánh khi \(B \ge U\) nếu chỉ cần giá trị tối ưu hoặc một phương án tối ưu bất kỳ.

Nếu đề yêu cầu đếm tất cả nghiệm tối ưu hoặc chọn nghiệm tối ưu nhỏ nhất theo thứ tự từ điển, việc bỏ nhánh bằng dấu bằng cần được xét lại theo mục tiêu đó.

### 8.3. Khởi tạo, gợi ý, nhưng có bước kết luận chính xác

Một thiết kế an toàn có thể là:

1. Dùng heuristic tạo một ứng viên hợp lệ.
2. Kiểm tra ứng viên bằng hàm kiểm tra độc lập.
3. Dùng ứng viên làm cận cho thuật toán chính xác.
4. Chỉ in kết quả khi thuật toán chính xác hoàn thành hoặc hai cận hợp lệ gặp nhau.

Kiểm tra độc lập cũng cần đặt đúng kỳ vọng: một hàm cộng lại tải của hai máy chỉ xác minh được cách chia và giá trị mục tiêu, không chứng minh không có cách chia tốt hơn.

## 9. Tự tạo kiểm thử để phát hiện giới hạn của heuristic

### 9.1. Dựng phản ví dụ theo quyết định nguy hiểm

Thay vì sinh ngay mảng rất dài, hãy hỏi:

- Quyết định nào của heuristic không thể sửa về sau?
- Nó chỉ nhìn thông tin nào và đang bỏ qua thông tin nào?
- Có thể tạo hai lựa chọn tốt trước mắt nhưng khác hẳn về phần còn lại không?
- Một thay đổi phối hợp có thể tốt hơn dù từng thay đổi đơn lẻ đều không tốt không?

Ví dụ chia hai máy được thiết kế để việc cuối cùng phá cân bằng, trong khi một cách gom nhóm khác đạt cân bằng hoàn toàn.

### 9.2. So sánh với lời giải vét cạn ở kích thước nhỏ

Với bài chia hai máy, khi \(n\) nhỏ, có thể duyệt \(2^n\) tập con. Với mỗi tập con, tính \(s\) rồi lấy giá trị nhỏ nhất của \(\max(s,S-s)\).

Quy trình kiểm thử đối chiếu:

```text
Với nhiều bộ nhỏ, chẳng hạn n không quá 14:
    sinh các thời gian nguyên dương nhỏ
    exact = vét cạn mọi tập con
    guess = heuristic
    nếu guess khác exact:
        lưu đầu vào, hai kết quả và hạt giống sinh test
        dừng để phân tích phản ví dụ
```

Nếu muốn kiểm tra bản cài đặt DP, thay `guess` bằng kết quả DP trong cùng quy trình. Vét cạn phải được viết độc lập, không sao chép nguyên công thức cập nhật có nguy cơ sai từ chương trình cần kiểm tra.

Cách cộng tổng từng tập con trực tiếp mất \(O(n2^n)\), nên chỉ dùng ở kích thước nhỏ. Chạy được nhiều test nhỏ có giá trị chẩn đoán, nhưng vẫn không thay thế chứng minh thuật toán.

### 9.3. Một bộ ca đối chiếu tối thiểu

Các kết quả dưới đây là giá trị kỳ vọng suy ra từ bài toán, dùng để tự kiểm tra chương trình:

| Danh sách thời gian | Đáp án | Điều cần bắt |
|---|---:|---|
| `[7]` | 7 | Chỉ có một công việc |
| `[2,2,2,2]` | 4 | Có cách chia cân bằng |
| `[2,2,2]` | 4 | Cận dưới 3 không đạt được |
| `[1,100]` | 100 | Một công việc quá lớn |
| `[8,7,6,5,4]` | 15 | Heuristic nêu trên trả sai |
| `[1,1,1]` | 2 | Tổng lẻ và giá trị lặp |

Ngoài giá trị nhỏ, cần xét đầu vào cực đại theo ràng buộc để kiểm tra thời gian, bộ nhớ và kiểu số. Đừng dùng một bộ test duy nhất để đánh giá đồng thời cả tính đúng đắn lẫn hiệu năng.

### 9.4. Thu nhỏ test sai

Khi có test sai lớn:

1. Thử bỏ một công việc và giữ thay đổi nếu vẫn sai.
2. Giảm thời gian của một công việc nhưng giữ đầu vào hợp lệ.
3. Giữ nguyên quy tắc phá hòa và hạt giống trong lúc tái hiện.
4. Ghi lại chính xác bước heuristic chọn sai hoặc dừng quá sớm.

Một phản ví dụ nhỏ giải thích được thường giúp sửa tư duy tốt hơn hàng nghìn dòng log.

## 10. Đọc kết quả hệ thống chấm mà không kết luận quá mức

- **WA:** Có test không thỏa yêu cầu đáp án. Phân biệt lỗi mô hình, thiếu chứng minh tối ưu và lỗi cài đặt. Tăng số lần thử không phải cách sửa có căn cứ nếu nguyên nhân là heuristic có thể sai.
- **TLE:** Cần xem số trạng thái và số vòng lặp theo ràng buộc lớn nhất. Một thuật toán chính xác quá chậm không được sửa bằng cách tùy tiện bỏ phần tìm kiếm mà vẫn giữ tuyên bố chính xác.
- **MLE:** Kiểm tra cấu trúc lưu trữ, trạng thái và cách truy vết. Nén bộ nhớ phải giữ bất biến, không phải chỉ giữ vài trạng thái theo cảm tính.
- **AC trên bộ chấm:** Xác nhận chương trình vượt qua bộ test của hệ thống đó, không phải một chứng minh toán học rằng heuristic luôn đúng.

Nếu nhiều lần nộp chỉ khác hạt giống mà kết quả lúc đúng lúc sai, đó là tín hiệu cần phân tích xác suất hoặc thay đổi thuật toán, không phải bằng chứng rằng chỉ thiếu “may mắn”.

## 11. Bài tập tự kiểm tra

### Đề bài

1. Với các việc `[8,7,6,5,4]`, vì sao việc không còn phép chuyển một công việc nào cải thiện kết quả chưa chứng minh tối ưu?
2. Một chương trình chia hai máy tìm được phương án 20. Cận dưới đã chứng minh là 18. Có thể in 20 trong bài yêu cầu tối ưu không? Khi nào được phép dừng?
3. Một heuristic chạy 1.000 lần không tìm được lời giải cho bài dựng cấu hình. Có thể in “không tồn tại” không?
4. Vì sao vòng cập nhật tổng trong DP 0/1 phải chạy giảm dần?
5. Cận xác suất thất bại sau nhiều lần chạy cần những giả định nào? Vì sao tỉ lệ thành công trên một bộ test tự tạo chưa đủ?

### Gợi ý tự đối chiếu

1. Đó chỉ là tối ưu cục bộ theo một kiểu thay đổi. Phương án tải \(15,15\) vẫn tồn tại và cần thay đổi phối hợp.
2. Chỉ biết \(18 \le OPT \le 20\). Có thể dừng khi thuật toán chính xác kết luận xong, hoặc tìm được phương án 18 để hai cận gặp nhau. Cũng có thể có cận dưới mạnh hơn bằng 20, nhưng cận đó phải được chứng minh.
3. Không, trừ khi còn có chứng minh bao phủ toàn bộ trường hợp hoặc chứng minh bất khả thi khác.
4. Để trạng thái nguồn chưa sử dụng công việc hiện tại; nếu không có thể dùng lại một việc nhiều lần.
5. Cần cận thành công trên từng đầu vào và giả định phù hợp giữa các lần chạy để áp dụng công thức đã chọn. Bộ test tự tạo không bao phủ mọi cấu trúc đầu vào hợp lệ.

## 12. Checklist trước khi nộp

- [ ] Tôi biết đề chấm tính hợp lệ, tối ưu, sai số hay điểm chất lượng.
- [ ] Tôi đã tách “ứng viên tốt” khỏi “đáp án được chứng minh”.
- [ ] Mỗi quyết định loại trạng thái hoặc cắt nhánh có lý do an toàn.
- [ ] Nếu dùng ngẫu nhiên, tôi hiểu bảo đảm xác suất và thời gian của chính thuật toán này.
- [ ] Tôi có lời giải nhỏ đáng tin cậy để kiểm thử đối chiếu.
- [ ] Tôi đã thử dữ liệu hòa, lệch lớn, biên và phản ví dụ cho lựa chọn cục bộ.
- [ ] Độ phức tạp phù hợp với cả số phần tử lẫn độ lớn giá trị.
- [ ] Điều kiện dừng không đánh tráo “chưa tìm thấy” thành “không có”.
- [ ] Nếu dùng heuristic làm cận, tôi vẫn có bước kết luận chính xác.

**Điều cần nhớ:** Trong bài yêu cầu đáp án chính xác, heuristic có thể giúp tìm nhanh một ứng viên, nhưng chỉ một lập luận bảo đảm, một thuật toán bao phủ đầy đủ hoặc một chứng nhận phù hợp mới cho phép kết luận đó là đáp án.

