# Phân bổ thời gian giữa suy nghĩ, chứng minh, viết mã và kiểm thử

Trong một kỳ thi lập trình, thời gian thực trên đồng hồ cũng là một tài nguyên hữu hạn. Một lời giải chạy trong $O(n)$ nhưng chưa viết xong khi hết giờ không mang lại kết quả; một chương trình được nộp rất sớm nhưng sai vì bỏ qua điều kiện đầu vào cũng vậy.

Mục tiêu không phải chia đều thời gian cho bốn hoạt động. Mục tiêu là dùng mỗi hoạt động để loại một loại rủi ro:

- **Suy nghĩ:** tránh giải nhầm bài hoặc chọn thuật toán không phù hợp ràng buộc.
- **Chứng minh:** tránh triển khai một ý tưởng có vẻ đúng nhưng thực ra sai.
- **Viết mã:** chuyển ý tưởng thành chương trình đúng với chỉ số, kiểu dữ liệu và định dạng yêu cầu.
- **Kiểm thử:** tìm sai lệch giữa đề bài, lập luận và chương trình trước khi hệ thống chấm tìm thấy.

Bài học này đưa ra một quy trình có điểm kiểm tra và giới hạn thời gian mềm. Các con số minh họa là ngân sách tự đặt, không phải quy tắc chung cho mọi kỳ thi.

## 1. Mỗi giai đoạn phải tạo ra một kết quả cụ thể

Nếu chỉ tự hỏi “mình đã nghĩ đủ lâu chưa?”, rất khó biết khi nào nên chuyển việc. Hãy hỏi “mình đã tạo được bằng chứng gì để đi tiếp?”.

| Hoạt động | Kết quả cần có | Dấu hiệu chưa nên đi tiếp |
|---|---|---|
| Hiểu bài và tìm hướng | Mô hình đầu vào, đầu ra; các giả thiết; thuật toán dự kiến | Chưa rõ phần tử có thể âm hay không, đoạn có bắt buộc không rỗng hay không |
| Chứng minh và ước lượng | Lý do thuật toán không bỏ sót đáp án; cận thời gian và bộ nhớ | Một bước tham lam chỉ được giải thích bằng “thường là vậy” |
| Viết mã | Chương trình biên dịch được, bám sát trạng thái đã định nghĩa | Vừa viết vừa đổi ý nghĩa biến hoặc chuyển thuật toán nhiều lần |
| Kiểm thử và nộp | Các nhóm ca thử có mục đích; đã kiểm tra đúng bản mã được nộp | Chỉ chạy ví dụ trong đề hoặc chưa thử giá trị biên |

Bốn hoạt động có thể lặp lại. Một phản ví dụ trong lúc kiểm thử đưa ta trở về chứng minh; một kiểu dữ liệu không đủ lớn đưa ta trở về phân tích ràng buộc. Vấn đề không phải “đi lùi”, mà là đi lùi có lý do.

## 2. Đặt ngân sách theo rủi ro, không theo tỷ lệ cố định

Trước khi lao vào một bài, ghi nhanh:

1. Còn bao nhiêu phút của toàn cuộc thi?
2. Mình dự định dành tối đa bao lâu cho lần thử bài này?
3. Điều chưa chắc nhất nằm ở ý tưởng, chứng minh, cài đặt hay hiệu năng?
4. Nếu mắc kẹt, có bài nào khác đang gần hoàn thành hơn không?

Một thuật toán quen thuộc với mã ngắn thường cần ít thời gian suy nghĩ hơn. Một bài có nhận xét tham lam mới cần đầu tư chứng minh. Một cấu trúc dữ liệu nhiều thao tác cần dành thêm thời gian viết mã và kiểm thử. Không nên lấy một tỷ lệ duy nhất áp cho cả ba trường hợp.

### Ví dụ ngân sách cho một bài

Giả sử còn 50 phút, bạn chọn dành **36 phút** cho một bài có hướng giải tương đối rõ:

| Khoảng thời gian tính từ lúc bắt đầu bài | Công việc | Điều cần quyết định ở cuối khoảng |
|---|---|---|
| Phút 0–5 | Đọc kỹ, mô hình hóa, chọn hướng | Có một thuật toán đáp ứng ràng buộc chưa? |
| Phút 5–9 | Kiểm chứng nhận xét then chốt, tính độ phức tạp | Có đủ cơ sở để viết mã không? |
| Phút 9–21 | Cài đặt và biên dịch | Có bản chạy được, sát với lập luận không? |
| Phút 21–30 | Thử ca biên, đối chiếu với lời giải chậm nếu phù hợp | Có lỗi cần sửa và chạy lại không? |
| Phút 30–36 | Dự phòng cho sửa lỗi, nộp và đọc kết quả | Hoàn thành hay ghi trạng thái rồi chuyển bài? |

Còn 14 phút nằm ngoài ngân sách bài này, không phải mặc nhiên dành hết để cố tiếp. Nó có thể cần cho một bài khác hoặc việc kiểm tra cuối cuộc thi.

Đây là **điểm kiểm tra**, không phải lệnh chuyển giai đoạn bất chấp chất lượng. Hết phút thứ 9 mà nhận xét chính vẫn chưa đúng thì không nên bắt đầu viết 12 phút mã dựa trên nhận xét ấy. Hãy thu hẹp điều chưa biết, thử phản ví dụ hoặc chuyển bài.

## 3. Giai đoạn suy nghĩ: giảm không gian tìm kiếm

### 3.1. Đọc ràng buộc trước khi chọn kỹ thuật

Ghi các dữ kiện có thể làm đổi lời giải:

- Kích thước một bộ dữ liệu và tổng kích thước của tất cả bộ dữ liệu.
- Miền giá trị: âm, không âm, có trùng nhau hay không.
- Yêu cầu là đếm, tồn tại, tối ưu hay dựng một cấu hình.
- Giới hạn thời gian và bộ nhớ của đề.
- Giá trị lớn nhất của tổng, tích, số cách và chỉ số.

Cần phân biệt hai loại thời gian:

- **Thời gian thi còn lại:** quyết định bạn có đủ khả năng hoàn thiện lời giải hay không.
- **Thời gian chạy chương trình:** quyết định lời giải có đáp ứng hệ thống chấm hay không.

Không thể khẳng định một số phép toán cụ thể luôn chạy kịp trên mọi hệ thống. Tuy vậy, cận độ phức tạp vẫn loại được nhiều hướng không khả thi. Ví dụ, với $n = 200\,000$, xét mọi đoạn con tạo khoảng 20 tỷ đoạn; đó là tín hiệu mạnh rằng lời giải bậc hai không phù hợp với giới hạn thông thường.

### 3.2. Tạo sản phẩm nhỏ thay vì nghĩ lan man

Sau một khoảng suy nghĩ, hãy cố ghi được bốn dòng:

> **Mô hình:** đang tối ưu đại lượng nào trên đối tượng nào?  
> **Ý tưởng:** dùng trạng thái hoặc cấu trúc dữ liệu gì?  
> **Lý do:** vì sao một bước quan trọng không bỏ mất đáp án?  
> **Chi phí:** thời gian và bộ nhớ theo kích thước đầu vào?

Nếu chưa viết được, chỉ ra chính xác dòng nào đang thiếu. “Chưa biết vì sao được bỏ các phương án này” là vấn đề có thể kiểm tra. “Bài này khó quá” không hướng dẫn được hành động tiếp theo.

Đừng viết nhiều mã chỉ để có cảm giác đang tiến lên. Một giả thuyết chưa đúng cần phản ví dụ hoặc lập luận, không cần thêm hàm phụ.

## 4. Giai đoạn chứng minh: kiểm tra quyết định không thể đảo ngược

Chứng minh trong phòng thi không nhất thiết phải dài. Nó phải đánh trúng chỗ thuật toán có thể sai.

### 4.1. Ba câu hỏi tối thiểu

1. **Hợp lệ:** mọi đáp án thuật toán nhận có thỏa đề bài không?
2. **Đầy đủ hoặc tối ưu:** vì sao không bỏ sót một đáp án tốt hơn?
3. **Kết thúc và chi phí:** vì sao vòng lặp dừng, mỗi phần tử hoặc trạng thái được xử lý bao nhiêu lần?

Tùy dạng bài, công cụ lập luận có thể là:

- Bất biến vòng lặp: điều gì vẫn đúng sau mỗi bước?
- Quy nạp theo trạng thái quy hoạch động.
- Lập luận đổi chỗ cho một lựa chọn tham lam.
- Tính đơn điệu cho tìm kiếm nhị phân.
- Phân hoạch các trường hợp để chứng minh đã xét hết.

### 4.2. Chủ động tìm cách bác bỏ ý tưởng

Trước khi tin một nhận xét, thử phá nó bằng các tình huống nhỏ:

- Chỉ có một phần tử.
- Hai lựa chọn bằng nhau.
- Giá trị nhỏ nhất hoặc lớn nhất.
- Phần tử bằng 0, âm hoặc trùng nhau nếu đề cho phép.
- Đáp án ở đầu, cuối hoặc trải qua toàn bộ dữ liệu.
- Một trường hợp khiến quyết định loại bỏ hiện tại trở nên đáng tiếc ở bước sau.

Nếu tìm được phản ví dụ, đừng tiếp tục “vá” chương trình của ý tưởng đó. Trước hết phải sửa mô hình hoặc lập luận.

### 4.3. Khi nào đủ để bắt đầu cài đặt?

Bạn có thể chuyển sang viết mã khi giải thích được:

- Mỗi biến hoặc trạng thái đại diện cho gì.
- Vì sao cập nhật đúng.
- Vì sao kết quả cuối cùng là đáp án.
- Vì sao chi phí và kiểu dữ liệu nằm trong giới hạn.

Không cần tiếp tục viết lại cùng một chứng minh cho đẹp trong khi chưa có mã chạy được. Nhưng một lỗ hổng ảnh hưởng đến tính đúng không trở nên chấp nhận được chỉ vì đồng hồ đang chạy.

## 5. Giai đoạn viết mã: triển khai đúng hợp đồng đã chốt

### 5.1. Chốt các quy ước trước

Những quyết định nhỏ nhưng dễ gây lỗi nên được ghi rõ:

- Chỉ số bắt đầu từ 0 hay 1.
- Đoạn đang biểu diễn là $[l,r]$ hay $[l,r)$.
- Giá trị ban đầu và trạng thái không có lời giải.
- Kiểu của tổng, tích và đáp án.
- Biến nào phải đặt lại giữa các bộ dữ liệu.
- Thứ tự cập nhật, truy vấn và lấy đáp án.

Dùng cùng một quy ước trong lập luận và chương trình giúp giảm thời gian gỡ lỗi.

### 5.2. Viết theo các khối có thể kiểm tra

Một nhịp cài đặt hữu ích:

1. Khung nhập, xuất và kiểu dữ liệu.
2. Cấu trúc hoặc trạng thái cốt lõi.
3. Chuyển trạng thái hay vòng lặp chính.
4. Lấy đáp án.
5. Biên dịch và chạy một ca rất nhỏ.

Không cần chờ toàn bộ chương trình hoàn hảo mới biên dịch. Lỗi cú pháp phát hiện sớm thường dễ sửa hơn khi chưa bị trộn với nhiều thay đổi khác.

### 5.3. Tránh tối ưu ngoài nhu cầu

Một phiên bản rõ ràng đúng độ phức tạp thường có giá trị hơn phiên bản ngắn hơn vài dòng nhưng khó kiểm tra. Chỉ tối ưu hằng số sau khi đã biết:

- Thuật toán đúng.
- Độ phức tạp lý thuyết phù hợp.
- Có dấu hiệu cụ thể cho thấy hằng số, cấp phát hoặc nhập xuất là nút thắt.

Nếu lời giải là $O(n^2)$ trong khi cần gần $O(n \log n)$, đổi kiểu vòng lặp hiếm khi giải quyết được gốc vấn đề.

## 6. Giai đoạn kiểm thử: mỗi ca phải nhắm vào một giả thuyết lỗi

Kiểm thử không chứng minh được tính đúng trên mọi đầu vào. Nó kiểm tra xem mã có thực hiện đúng lập luận và có xử lý các trường hợp dễ quên hay không.

### 6.1. Thứ tự ưu tiên

1. **Ca nhỏ tự tính được:** phát hiện hiểu sai hoặc nhập xuất sai.
2. **Ca biên:** kích thước nhỏ nhất, toàn bộ hợp lệ, không có đáp án.
3. **Ca đặc trưng của thuật toán:** trùng nhau, bằng ngưỡng, phải cập nhật nhiều lần.
4. **Ca số học:** tổng hoặc tích vượt kiểu số nguyên nhỏ.
5. **Ca kích thước lớn:** kiểm tra thời gian, bộ nhớ và giới hạn ngăn xếp nếu có.

Ví dụ của đề chỉ là một phần của bước đầu, không thay thế các bước còn lại.

### 6.2. Đối chiếu lời giải nhanh và lời giải chậm

Nếu có thể viết một lời giải chậm đơn giản cho dữ liệu nhỏ, dùng nó làm bộ đối chiếu:

```text
lặp với nhiều đầu vào nhỏ được sinh ra:
    expected = slow(input)
    actual = fast(input)
    nếu actual khác expected:
        in đầu vào gây khác biệt
        dừng để phân tích
```

Hai lời giải phải xử lý cùng một định nghĩa bài toán. Không nên để cả hai dùng chung nhận xét chưa được chứng minh, vì chúng có thể cùng sai.

Khi có đầu vào gây sai, hãy rút nhỏ nó bằng cách bỏ bớt phần tử hoặc giảm giá trị trong khi vẫn giữ hiện tượng. Một ca ba phần tử thường giúp thấy nguyên nhân nhanh hơn một ca ngẫu nhiên hàng nghìn phần tử.

Nếu bài cho phép nhiều đầu ra đúng, không nhất thiết so chuỗi đầu ra trực tiếp. Cần kiểm tra tính hợp lệ và giá trị mục tiêu tương ứng.

### 6.3. Sau mỗi lần sửa

Chạy lại:

- Ca vừa gây lỗi.
- Một vài ca đúng trước đó.
- Ca biên bị ảnh hưởng bởi phần vừa đổi.

Sửa một điều kiện biên có thể chữa ca này nhưng làm hỏng ca khác. Tránh chuỗi sửa rồi nộp liên tục mà không chạy lại bất kỳ ca nào.

## 7. Ví dụ xuyên suốt: đoạn con dài nhất có tổng không vượt ngưỡng

Ví dụ dưới đây không nhằm học thuộc hai con trỏ. Nó cho thấy cách phân phối công sức qua bốn giai đoạn.

### 7.1. Đề bài tự chứa

Cho:

- $1 \le n \le 200\,000$.
- Mảng $a$ gồm $n$ số nguyên, $0 \le a_i \le 10^9$.
- Ngưỡng nguyên $0 \le S \le 10^{14}$.

Tìm độ dài lớn nhất của một **đoạn con liên tiếp không rỗng** có tổng không vượt $S$. Nếu không có đoạn như vậy, in 0.

**Đầu vào:** dòng đầu chứa $n, S$; dòng tiếp theo chứa $n$ phần tử.  
**Đầu ra:** một số nguyên là độ dài cần tìm.

Ví dụ:

```text
6 4
2 1 1 3 2 1
```

Đầu ra:

```text
3
```

Đoạn $[2,1,1]$ có tổng 4 và độ dài 3.

### 7.2. Dành thời gian suy nghĩ vào điều quyết định thuật toán

Nhận xét cần kiểm tra là **mọi phần tử đều không âm**:

- Thêm phần tử bên phải không làm tổng giảm.
- Bỏ phần tử bên trái không làm tổng tăng.

Vì thế có thể tăng đầu phải từng bước, rồi tăng đầu trái khi tổng còn vượt $S$. Không cần xét lại mọi đầu trái từ đầu.

Bốn dòng trước khi cài đặt:

> **Mô hình:** tối đa hóa độ dài đoạn liên tiếp có tổng không vượt $S$.  
> **Ý tưởng:** cửa sổ $[left,right]$, duy trì tổng, chỉ tăng hai con trỏ.  
> **Lý do:** một đầu trái đã gây tổng quá lớn không thể trở nên hợp lệ chỉ nhờ thêm phần tử không âm bên phải.  
> **Chi phí:** $O(n)$ thời gian; bản cài đặt lưu mảng dùng $O(n)$ bộ nhớ.

Đọc nhầm “số nguyên” thành “số nguyên không âm” sẽ phá hỏng cả hướng giải. Với $S=3$, mảng $[4,-2]$ có đoạn dài 2 hợp lệ, nhưng quy tắc loại ngay phần tử 4 khi xét đầu phải đầu tiên sẽ bỏ lỡ nó. Phản ví dụ này cho biết điều kiện không âm là thiết yếu, không phải chi tiết trang trí.

### 7.3. Chứng minh ngắn nhưng đủ

Sau khi thêm $a[right]$, tăng $left$ cho đến khi tổng không vượt $S$.

- Khi vòng thu hẹp kết thúc, cửa sổ hiện tại hợp lệ, hoặc rỗng nếu riêng phần tử vừa xét cũng quá lớn.
- Mỗi đầu trái bị loại từng có tổng vượt $S$. Việc mở rộng sang phải bằng số không âm không thể cứu nó.
- Vì thế khi dừng, $left$ là đầu trái nhỏ nhất còn hợp lệ cho đầu phải hiện tại. Cửa sổ này dài nhất trong các đoạn hợp lệ kết thúc tại $right$.
- Lấy giá trị lớn nhất qua mọi $right$ cho đáp án toàn bài.
- Mỗi con trỏ chỉ tăng và đi qua mảng tối đa $n$ lần, nên tổng thời gian là $O(n)$, dù trong vòng `for` có một vòng `while`.

Cận tổng của toàn mảng là $200\,000 \times 10^9 = 2\times10^{14}$. Cần kiểu số nguyên 64 bit cho tổng và $S$; chỉ dùng `int` cho tổng là không đủ.

### 7.4. Cài đặt bám sát lập luận

Chương trình C++17 dùng đoạn đóng $[left,right]$, chỉ số từ 0:

```cpp
#include <bits/stdc++.h>
using namespace std;

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    long long S;
    cin >> n >> S;

    vector<long long> a(n);
    for (long long &x : a) cin >> x;

    long long sum = 0;
    int left = 0;
    int best = 0;

    for (int right = 0; right < n; ++right) {
        sum += a[right];

        while (left <= right && sum > S) {
            sum -= a[left];
            ++left;
        }

        best = max(best, right - left + 1);
    }

    cout << best << '\n';
}
```

Khi cửa sổ rỗng, $left=right+1$, nên công thức độ dài cho 0. Điều kiện cần loại là `sum > S`, không phải `sum >= S`, vì tổng bằng ngưỡng vẫn hợp lệ.

Với ví dụ trên, trạng thái sau khi thu hẹp là:

| `right` | `left` | Cửa sổ | Tổng | `best` |
|---:|---:|---|---:|---:|
| 0 | 0 | $[2]$ | 2 | 1 |
| 1 | 0 | $[2,1]$ | 3 | 2 |
| 2 | 0 | $[2,1,1]$ | 4 | 3 |
| 3 | 2 | $[1,3]$ | 4 | 3 |
| 4 | 4 | $[2]$ | 2 | 3 |
| 5 | 4 | $[2,1]$ | 3 | 3 |

### 7.5. Bộ kiểm thử nhỏ nhưng có mục đích

Mỗi dòng sau là một bộ dữ liệu độc lập:

| Mảng $a$ | $S$ | Kết quả | Mục đích kiểm tra |
|---|---:|---:|---|
| $[5]$ | 5 | 1 | Loại nhầm tổng bằng ngưỡng |
| $[7]$ | 5 | 0 | Không xử lý cửa sổ rỗng |
| $[0,0,1,0]$ | 0 | 2 | Bỏ quên số 0 hoặc ngưỡng 0 |
| $[1,0,2]$ | 3 | 3 | Không lấy được cả mảng |
| $[1,1,5]$ | 3 | 2 | Đối chiếu vết chạy: cần thu hẹp nhiều lần để khôi phục bất biến |
| $[10^9,10^9,10^9]$ | $3\times10^9$ | 3 | Tràn số khi dùng kiểu 32 bit |

Khi đưa ca cuối vào chương trình, viết các số ở dạng thập phân: `1000000000` và `3000000000`.

Một lời giải chậm độc lập để đối chiếu:

```text
best = 0
với mỗi l từ 0 đến n - 1:
    sum = 0
    với mỗi r từ l đến n - 1:
        sum += a[r]
        nếu sum <= S:
            best = max(best, r - l + 1)
trả về best
```

Dùng số nguyên 64 bit cả trong lời giải chậm. Với dữ liệu nhỏ, chẳng hạn $1 \le n \le 20$, $0 \le a_i \le 5$, $0 \le S \le 30$, chi phí bậc hai đủ nhỏ để đối chiếu nhiều lần.

Không cần tiếp tục sinh hàng loạt ca ngẫu nhiên nếu chưa hiểu vì sao hai con trỏ đúng. Lời giải chậm giúp kiểm tra cài đặt; lập luận về tính không âm mới là cơ sở của thuật toán.

## 8. Điều chỉnh ngân sách khi bị kẹt hoặc nhận kết quả chấm

### 8.1. Khi suy nghĩ không có tiến triển

Đến điểm kiểm tra, đừng hỏi “mình đã dành quá nhiều thời gian rồi, có nên cố thêm không?”. Thời gian đã dùng không thể lấy lại. Hãy hỏi “khoảng thời gian tiếp theo có một việc cụ thể đáng làm không?”.

Có thể tiếp tục nếu đã thu hẹp được vấn đề, ví dụ:

- Chỉ còn chứng minh một tính đơn điệu.
- Đã tìm được phản ví dụ và đang sửa đúng nhận xét gây sai.
- Đã có thuật toán đúng, chỉ cần giảm một chiều trạng thái.

Nên cân nhắc chuyển bài nếu vẫn chỉ lặp lại cùng một phỏng đoán, không có lập luận mới hay cách kiểm tra cụ thể.

Trước khi chuyển, để lại một ghi chú ngắn:

```text
Bài B
Đã biết: cần tối ưu trên các đoạn; lời giải O(n^2) quá lớn.
Chưa biết: có tính đơn điệu để giảm số đầu trái hay không.
Thử tiếp nếu quay lại: tìm phản ví dụ cho nhận xét hiện tại.
```

Ghi chú giúp lần quay lại không phải trả lại toàn bộ chi phí đọc và suy nghĩ ban đầu.

### 8.2. Khi đã có bản mã nhưng sai

Trước mỗi lần sửa, phát biểu một giả thuyết:

> “Ca này sai vì cửa sổ rỗng vẫn được tính độ dài 1.”

Sau đó kiểm tra giả thuyết bằng một ca nhỏ. Không đổi đồng thời kiểu dữ liệu, điều kiện vòng lặp và công thức đáp án nếu chưa có lý do; làm vậy khiến khó biết thay đổi nào thực sự sửa lỗi.

Kết quả chấm là tín hiệu để chọn chỗ kiểm tra, không tự động chỉ ra nguyên nhân:

| Kết quả | Kiểm tra trước |
|---|---|
| Sai đáp án | Hiểu đề, chứng minh, ca biên, trạng thái và số học |
| Lỗi khi chạy | Truy cập ngoài vùng nhớ, đệ quy quá sâu, phép toán không hợp lệ |
| Quá thời gian | Độ phức tạp thật, vòng lặp không tiến, tổng kích thước dữ liệu |
| Quá bộ nhớ | Kích thước cấu trúc, bản sao dữ liệu, cấp phát lặp lại |
| Lỗi biên dịch | Thông báo lỗi đầu tiên, ngôn ngữ đã chọn, bản nguồn vừa nộp |

Ví dụ, tràn số có thể dẫn đến nhiều biểu hiện khác nhau; không nên kết luận “sai đáp án thì chắc thuật toán sai”. Hãy quay về tầng chứa giả thuyết đáng ngờ nhất.

### 8.3. Khi gần hết giờ

Tính ngược từ thao tác cuối cùng cần hoàn thành: lưu mã, kiểm tra bản nộp, nộp và đọc phản hồi nếu còn kịp. Không dùng hết thời gian cho một thay đổi lớn rồi mới phát hiện chưa có bản biên dịch được.

Ưu tiên:

1. Hoàn thiện một lỗi đã có ca tái hiện và cách sửa rõ ràng.
2. Chạy lại bộ kiểm thử ngắn trên bản cuối.
3. Giữ riêng bản ổn định nếu muốn thử thay đổi rủi ro.
4. Tránh viết lại toàn bộ thuật toán khi chưa có đủ thời gian chứng minh và kiểm thử lại.

Không có quy tắc “còn ít phút thì cứ nộp đại” áp dụng cho mọi cuộc thi. Cách tính điểm, phạt và giới hạn nộp phải được hiểu từ quy định của cuộc thi trước khi đưa ra quyết định.

## 9. Bài tập tự thực hành

### Đề luyện tập

Bạn còn 40 phút và muốn thử một bài trong tối đa 28 phút:

- Đề yêu cầu tìm giá trị lớn nhất.
- Có một ý tưởng tham lam nhưng chưa chứng minh.
- Nếu ý tưởng đúng, mã dự kiến chỉ khoảng 30 dòng.
- Còn một bài khác đã có thuật toán đúng nhưng chưa viết mã.

Hãy làm ba việc:

1. Chia ngân sách 28 phút cho tìm hướng, chứng minh, cài đặt, kiểm thử và dự phòng.
2. Nêu điều kiện để bắt đầu cài đặt ý tưởng tham lam.
3. Nêu một tình huống cụ thể khiến bạn chuyển sang bài còn lại.

Tiếp theo, với bài đoạn con ở trên:

- Mô tả bất biến bị phá nếu thay vòng `while` bằng `if (sum > S)`.
- Cho một ca làm sai phiên bản dùng `sum >= S`.
- Cho một ca làm sai phiên bản chỉ cập nhật `best` khi `sum == S`.

### Gợi ý tự đối chiếu

Một cách chia là 4 phút hiểu và tìm hướng, 6 phút chứng minh hoặc tìm phản ví dụ, 8 phút cài đặt, 6 phút kiểm thử, 4 phút dự phòng. Vì phần chưa chắc nằm ở tham lam, cần bảo vệ ngân sách chứng minh, không dành gần hết thời gian cho mã ngắn.

Chỉ bắt đầu cài đặt khi giải thích được tại sao lựa chọn tham lam vẫn cho phép đạt tối ưu. Nếu hết điểm kiểm tra mà chưa có lý do hoặc phản ví dụ hữu ích, chuyển sang bài đã có thuật toán đúng là một lựa chọn có cơ sở. Đây không phải đáp án duy nhất; điều quan trọng là quyết định dựa trên phần việc còn lại.

Với hai con trỏ:

- Với $a=[1,1,5]$, $S=3$, khi gặp 5 thì tổng là 7. Bỏ một phần tử 1 mới đưa tổng về 6, vẫn vượt ngưỡng. Vòng `while` cần loại tiếp để khôi phục bất biến cửa sổ hợp lệ hoặc rỗng. Chỉ một lần `if` không duy trì bất biến này. Điều đó không có nghĩa mọi biến thể dùng `if` đều trả sai độ dài; biến thể cửa sổ lười cần một lập luận khác, không được dùng nguyên chứng minh ở trên.
- $a=[5]$, $S=5$: loại cả tổng bằng ngưỡng sẽ làm mất đáp án 1.
- $a=[1,1]$, $S=3$: đáp án là 2 dù không có tổng nào bằng 3.

## 10. Phiếu kiểm tra ngắn trước khi nộp

- [ ] Mình đang giải đúng yêu cầu, dùng đúng các giả thiết của đề.
- [ ] Mình giải thích được vì sao thuật toán không bỏ sót đáp án tốt hơn.
- [ ] Thời gian và bộ nhớ đã tính theo dữ liệu lớn nhất, kể cả tổng nhiều bộ dữ liệu.
- [ ] Chỉ số, trạng thái rỗng và kiểu số phù hợp.
- [ ] Chương trình đã biên dịch; đã chạy ca nhỏ, ca biên và ca nhắm vào lỗi đặc trưng.
- [ ] Sau lần sửa cuối đã chạy lại ca gây lỗi.
- [ ] Bản nộp là đúng bản nguồn vừa kiểm tra.

Chiến thuật tốt không phải suy nghĩ ít hơn hay viết mã nhanh hơn bằng mọi giá. Đó là chuyển thời gian đến đúng nơi đang chứa rủi ro lớn nhất, đồng thời giữ đủ khoảng trống để biến một ý tưởng đúng thành một chương trình được kiểm chứng và nộp thành công.

