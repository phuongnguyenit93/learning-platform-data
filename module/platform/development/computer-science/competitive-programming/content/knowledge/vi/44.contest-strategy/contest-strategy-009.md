# Giữ trạng thái tập trung và ghi lại việc cần kiểm tra

Trong thi lập trình, mất tập trung không chỉ là nhìn sang việc khác. Bạn có thể nhìn vào màn hình rất lâu nhưng không còn biết mình đang chứng minh điều gì, đã thử ca nào, hoặc vì sao vừa đổi một dòng code. Cách khắc phục hữu ích là đưa những điều đang dang dở ra một bản ghi ngắn, rồi chỉ giữ một việc rõ ràng ở trung tâm chú ý.

Mục tiêu của bài này là xây dựng một quy trình giúp bạn giải bài trong giới hạn thời gian và bộ nhớ mà không phải liên tục nhớ lại toàn bộ quá trình suy nghĩ. Bản ghi là công cụ hỗ trợ suy luận, không thay thế việc đọc ràng buộc, chứng minh thuật toán hay chạy kiểm thử.

## 1. Ba thứ cần biết ở mọi thời điểm

Khi đang làm một bài, hãy có câu trả lời ngắn cho ba câu hỏi:

1. **Mình đang ở đâu?** Đọc đề, chọn thuật toán, chứng minh, cài đặt, kiểm thử hay xử lý kết quả chấm?
2. **Việc tiếp theo là gì?** Một hành động cụ thể, đủ nhỏ để thực hiện ngay.
3. **Khi nào việc đó xong?** Một kết quả quan sát được, không chỉ là cảm giác “có vẻ ổn”.

Ví dụ:

| Trạng thái | Việc tiếp theo còn mơ hồ | Việc tiếp theo có thể thực hiện |
|---|---|---|
| Đang chọn thuật toán | Nghĩ thêm về tối ưu | Xác minh tổng số lần con trỏ trái tăng có vượt quá $n$ không |
| Đang cài đặt | Code cho xong | Viết vòng lặp cập nhật cửa sổ và kiểm tra trường hợp cửa sổ rỗng |
| Vừa bị Wrong Answer | Tìm lỗi | Chạy ca tổng đúng bằng ngưỡng để kiểm tra dấu so sánh |
| Vừa bị Time Limit Exceeded | Làm nhanh hơn | Đếm lại số lần duyệt cạnh bên trong vòng lặp ngoài |

Một hành động như “tối ưu bài này” quá lớn để định hướng chú ý. Hãy đổi nó thành câu hỏi mà bạn có thể trả lời bằng lập luận, một ca kiểm thử hoặc một phép đo phù hợp.

## 2. Tách việc đang làm khỏi việc cần nhớ

Trong lúc chứng minh, bạn có thể chợt nhớ rằng tổng có thể tràn số. Trong lúc code, bạn có thể phát hiện cần kiểm tra dữ liệu có số âm hay không. Nếu chuyển ngay sang mọi ý vừa xuất hiện, công việc chính bị chia vụn. Nếu cố nhớ tất cả, bạn dễ bỏ sót.

Dùng hai vùng ghi chú:

- **ĐANG LÀM:** đúng một nhiệm vụ chính.
- **CẦN KIỂM TRA:** những việc chưa làm, mỗi dòng có một câu hỏi và cách xác minh.

Ví dụ:

```text
Bài C
ĐANG LÀM: viết vòng lặp hai con trỏ.

CẦN KIỂM TRA:
[ ] Đọc lại ràng buộc: a[i] có luôn không âm không?
[ ] Kiểu của sum và S: tính cận trên, không chỉ nhìn kiểu của a[i].
[ ] Dấu so sánh: tổng đúng bằng S có được nhận không?
[ ] Nếu mọi phần tử đều lớn hơn S, đáp án có được là 0 không?
```

Tuy nhiên, không phải việc nào cũng được phép để sau. Nếu tính không âm là điều kiện để dùng hai con trỏ, phải xác minh nó **trước khi tiếp tục chọn thuật toán hoặc cài đặt**. Ghi chú không biến một giả định chưa rõ thành điều kiện đã đúng.

Quy tắc ưu tiên:

- **Chặn tính đúng đắn:** làm rõ ngay trước khi tiến thêm.
- **Chặn việc nộp:** có thể ghi lại trong lúc code, nhưng phải xử lý trước khi nộp.
- **Chỉ làm lời giải đẹp hơn:** cân nhắc bỏ qua nếu không cần để đúng và đủ nhanh.

Ví dụ, “đổi tên biến cho đẹp” không có mức ưu tiên ngang với “tổng có vượt kiểu số nguyên đang dùng không”.

## 3. Ghi điều cần kiểm tra thành hành động

Một dòng ghi chú tốt không chỉ nêu chủ đề. Nó cho biết cần làm gì và bằng chứng nào đủ để kết thúc.

| Ghi chú yếu | Ghi chú có thể dùng |
|---|---|
| Biên | Chạy $n=1$, phần tử lớn hơn $S$; đáp án mong đợi là 0 |
| Overflow | Tính $n\cdot\max a_i$, rồi kiểm tra kiểu của tổng và phép tính trung gian |
| Sai index? | Xác định cửa sổ dùng hai đầu đóng hay nửa mở; đối chiếu công thức độ dài |
| Có vẻ $O(n)$ | Chứng minh mỗi con trỏ chỉ tăng, mỗi con trỏ không quá $n$ lần |
| Nhớ test lại | Chạy lại ca phản ví dụ vừa làm hỏng phiên bản trước |

Nên phân biệt rõ ba trạng thái:

```text
[?] Giả thuyết: có thể sai ở dấu > và >=.
[ ] Việc cần làm: chạy a = [2, 2], S = 4.
[x] Đã kiểm tra: đáp án mong đợi 2, chương trình in 2.
```

Dấu `[x]` chỉ xác nhận đúng phạm vi đã kiểm tra. Một ca qua không chứng minh toàn bộ thuật toán đúng. Cũng không đánh dấu “đã kiểm tra overflow” chỉ vì chương trình chạy được với số nhỏ.

## 4. Một chu trình tập trung ngắn

Không cần áp dụng một nhịp phút cố định cho mọi kỳ thi. Hãy chia công việc theo đầu ra nhỏ:

### Bước 1: Chọn một mục tiêu

Ví dụ: “Xác định bất biến của cửa sổ trước khi code”.

Ghi một câu đủ rõ. Nếu không viết được câu này, có thể bạn chưa hiểu điểm đang vướng.

### Bước 2: Làm việc cho đến một mốc có ý nghĩa

Mốc có thể là:

- Viết được lập luận vì sao không bỏ sót đáp án.
- Cài xong một hàm.
- Tìm được ca nhỏ làm chương trình sai.
- Xác nhận độ phức tạp không phù hợp với ràng buộc.

Trong khoảng này, ghi lại các ý phụ thay vì mở thêm nhiều hướng cùng lúc. Hạn chế xem bảng điểm, đổi bài hoặc sửa phần code không liên quan chỉ vì vừa nghĩ đến chúng.

### Bước 3: Chốt kết quả

Ghi một hoặc hai dòng:

```text
KẾT QUẢ: hai con trỏ dùng được vì a[i] >= 0.
TIẾP THEO: cài đặt, rồi kiểm tra sum == S và cửa sổ rỗng.
```

Nếu chưa có kết quả, ghi chính xác câu hỏi còn mở. “Chưa giải được” ít hữu ích hơn “chưa chứng minh được việc bỏ phần tử trái không bỏ sót đoạn tối ưu”.

### Bước 4: Tiếp tục hoặc đổi hướng có chủ đích

Khi nhiều lần đọc lại cùng một đoạn code nhưng không sinh ra giả thuyết mới, đừng chỉ nhìn lâu hơn. Có thể:

- Viết lại đầu vào và đầu ra trên giấy.
- Mô phỏng một ca cực nhỏ.
- So sánh với lời giải vét cạn trên dữ liệu nhỏ.
- Tạm chuyển bài sau khi lưu điểm tiếp tục.

Đổi hướng cần có lý do và dấu vết. Nó khác với việc chuyển qua lại giữa các bài mỗi khi gặp một chút khó khăn.

## 5. Ví dụ xuyên suốt: cửa sổ có tổng không vượt quá ngưỡng

Xét một bài giả định:

> Cho $1\le n\le 2\cdot10^5$, dãy $0\le a_i\le10^9$ và ngưỡng nguyên $0\le S\le10^{18}$. Tìm độ dài lớn nhất của một đoạn con liên tiếp, không rỗng, có tổng không vượt quá $S$. Nếu không có đoạn nào thỏa mãn, in 0.

Ví dụ:

```text
n = 5, S = 4
a = [2, 1, 1, 4, 1]
Đáp án: 3
```

Đoạn ba phần tử đầu có tổng 4. Hai đoạn độ dài 4 có tổng lần lượt là 8 và 7, còn toàn bộ dãy có tổng 9, nên không có đoạn dài hơn thỏa mãn.

### 5.1. Bản ghi trước khi code

```text
BÀI TOÁN: đoạn liên tiếp dài nhất, tổng <= S.
ĐÃ XÁC MINH TỪ ĐỀ: a[i] >= 0, S >= 0.
Ý TƯỞNG: tăng right; khi tổng > S thì tăng left.

ĐANG LÀM:
Chứng minh rằng left không cần lùi.

CẦN KIỂM TRA TRƯỚC KHI NỘP:
[ ] Tổng và S dùng số nguyên 64 bit.
[ ] Tổng đúng S phải được giữ.
[ ] Cửa sổ có thể rỗng khi a[right] > S.
[ ] Có số 0, đặc biệt khi S = 0.
[ ] Mỗi con trỏ tăng tối đa n lần.
```

Điểm quan trọng là dòng “đã xác minh từ đề”. Nếu dãy có số âm, lý do di chuyển con trỏ không còn đúng. Với `a = [4, -3]`, `S = 2`, bỏ số 4 ngay khi xét phần tử đầu sẽ làm mất đoạn độ dài 2 có tổng 1.

Đây là lỗi về điều kiện áp dụng, không phải lỗi có thể sửa bằng cách đổi một dấu so sánh.

### 5.2. Chốt lập luận để không phải nghĩ lại

Vì các phần tử không âm:

- Nếu một đoạn bắt đầu tại `left` có tổng lớn hơn $S$, mở rộng nó sang phải không thể làm tổng giảm.
- Do đó điểm bắt đầu bị loại sẽ không trở thành hợp lệ ở những bước sau.
- Sau khi bỏ đủ phần tử bên trái, ta có cửa sổ hợp lệ dài nhất kết thúc tại `right`, hoặc cửa sổ rỗng nếu không có đoạn hợp lệ.
- Lấy độ dài lớn nhất qua mọi `right` cho đáp án cần tìm.

Tổng lớn nhất của cả dãy là $2\cdot10^5\cdot10^9=2\cdot10^{14}$, nên tổng cần kiểu 64 bit. Mỗi con trỏ chỉ tăng, tổng số lần tăng của mỗi con trỏ không quá $n$; phần xử lý cửa sổ là $O(n)$.

Bản ghi có thể rút lại thành:

```text
CHỐT: không âm => left chỉ tiến; xử lý O(n).
sum <= 2e14; S <= 1e18 => dùng long long cho cả hai.
```

Bản ghi ngắn giúp khôi phục mạch suy nghĩ, nhưng chỉ viết sau khi đã có lập luận.

### 5.3. Code và kiểm tra đúng phần đang có rủi ro

Phần cốt lõi trong C++, giả sử `a` đã được đọc và `S` có kiểu `long long`:

```cpp
int left = 0;
int answer = 0;
long long sum = 0;

for (int right = 0; right < n; ++right) {
    sum += a[right];

    while (left <= right && sum > S) {
        sum -= a[left];
        ++left;
    }

    answer = max(answer, right - left + 1);
}
```

Nếu phần tử hiện tại lớn hơn $S$, vòng lặp có thể đưa `left` đến `right + 1`. Khi đó độ dài tính được là 0. Dấu `sum > S` giữ lại cửa sổ có tổng đúng bằng ngưỡng.

Bảng kiểm thử nên gắn với các rủi ro đã ghi:

| Rủi ro | Dữ liệu | Đáp án |
|---|---|---:|
| Một phần tử không hợp lệ | `a=[5], S=4` | 0 |
| Biên bằng ngưỡng | `a=[2,2], S=4` | 2 |
| Số 0 và ngưỡng 0 | `a=[0,0,1,0], S=0` | 2 |
| Toàn bộ dãy hợp lệ | `a=[1,1,1], S=10` | 3 |
| Giá trị vượt số nguyên 32 bit | `a=[1000000000,1000000000,1000000000], S=3000000000` | 3 |

Sau mỗi ca, ghi kết quả thực tế nếu đã chạy. Không đánh dấu sẵn là “qua” chỉ vì bảng đã có đáp án mong đợi.

## 6. Trước khi nộp: đọc phần chưa đóng, không đọc lại mọi thứ

Đừng biến mỗi lần nộp thành một cuộc kiểm tra toàn bộ chương trình từ đầu. Hãy xem danh sách rủi ro còn mở và một vài điều kiện nộp cơ bản:

1. **Đúng bài và đúng phiên bản:** file chuẩn bị nộp chứa thay đổi vừa kiểm tra.
2. **Đúng mô hình:** ràng buộc và điều kiện áp dụng thuật toán đã được xác minh.
3. **Đúng giới hạn:** đã xét thời gian, bộ nhớ, kiểu dữ liệu và phép tính trung gian.
4. **Đúng đầu ra:** không còn dòng in debug; định dạng theo yêu cầu.
5. **Đúng trạng thái kiểm thử:** đã chạy lại sau lần sửa cuối, đặc biệt ca từng gây lỗi.

Nếu còn mục “chặn tính đúng đắn”, không coi lời giải đã sẵn sàng chỉ vì sample chạy đúng. Nếu chủ động nộp để lấy phản hồi, hãy ghi rõ điều còn chưa chắc; phản hồi từ hệ thống chấm không thay thế được việc hiểu lời giải.

Sau một lần sửa, những kết quả kiểm tra có liên quan có thể đã hết hiệu lực. Ví dụ, đổi cách cập nhật `left` đòi hỏi chạy lại ca cửa sổ rỗng và ca chứa số 0.

## 7. Đọc kết quả chấm mà không sửa ngẫu nhiên

Mỗi kết quả chấm nên tạo ra một hành động có cơ sở:

| Kết quả | Hành động tập trung |
|---|---|
| Compilation Error | Đọc lỗi đầu tiên có ý nghĩa, sửa rồi biên dịch lại |
| Wrong Answer | Chọn giả thuyết sai cụ thể, tìm ca phân biệt hoặc đối chiếu với vét cạn |
| Time Limit Exceeded | Kiểm tra số phép xử lý, vòng lặp không tiến, rồi mới xét hằng số |
| Memory Limit Exceeded | Tính bộ nhớ của các cấu trúc và số bản sao; kiểm tra cấp phát lặp |
| Runtime Error | Kiểm tra truy cập ngoài biên, chia cho 0, đệ quy sâu hoặc dữ liệu không hợp lệ với giả định |
| Accepted | Đóng các mục của phiên bản đã được chấp nhận và chuyển sang việc khác |

Kết quả chấm là tín hiệu, không chỉ ra duy nhất nguyên nhân. Với Wrong Answer, “chắc do overflow” mới là giả thuyết, chưa phải kết luận.

Một bản ghi sửa lỗi đủ ngắn:

```text
KẾT QUẢ: Wrong Answer.
GIẢ THUYẾT: đã dùng >= nên loại cả tổng bằng S.
THỬ: [2,2], S=4; mong đợi 2, bản hiện tại in 1.
SỬA: đổi điều kiện co cửa sổ thành >.
KIỂM TRA LẠI: ca trên, ca số 0, ca không có đoạn hợp lệ.
```

Không đổi nhiều phần không liên quan cùng lúc nếu chưa có lý do. Khi một thay đổi làm kết quả tốt hơn hoặc tệ đi, bạn cần biết thay đổi nào đã gây ra điều đó.

## 8. Khi bị gián đoạn hoặc phải chuyển bài

Trước khi rời một bài, tạo một “điểm tiếp tục” gồm bốn dòng:

```text
ĐÃ CHẮC: thuật toán O(n), điều kiện không âm đã xác minh.
ĐANG DỞ: kiểm tra nhánh cửa sổ rỗng.
CHƯA LÀM: ca số lớn và bỏ dòng debug.
LÀM ĐẦU TIÊN KHI QUAY LẠI: chạy n=1, a=[5], S=4.
```

Khi quay lại:

1. Đọc điểm tiếp tục.
2. Xác định code có bị thay đổi từ lúc ghi hay không.
3. Làm hành động đầu tiên đã ghi.
4. Chỉ đọc lại phần đề liên quan nếu có điểm chưa chắc.

Nếu thi đội, người bàn giao cần nói rõ điều đã chứng minh, điều chỉ đang nghi ngờ và file nào là phiên bản hiện tại. Dùng giấy, trình soạn thảo hay công cụ ghi chú nào cũng phải tuân theo quy định của kỳ thi; không mặc định được dùng dịch vụ bên ngoài.

## 9. Giữ sự chú ý mà không tăng thêm thủ tục

Khi thấy mình liên tục gõ sai, đọc đi đọc lại hoặc quên vừa thử gì, hãy dừng thao tác trong chốc lát ở một điểm an toàn. Rời mắt khỏi code, thả lỏng tư thế rồi viết lại đúng một việc tiếp theo. Một khoảng dừng ngắn có mục đích thường hữu ích hơn việc tiếp tục sửa khi không còn theo dõi được tác động của từng thay đổi.

Bản ghi cũng có thể trở thành nguồn gây nhiễu. Tránh:

- Chép lại toàn bộ đề khi chỉ cần vài ràng buộc quyết định thuật toán.
- Ghi mọi suy nghĩ thành một nhật ký dài.
- Giữ những mục đã mất ý nghĩa sau khi đổi phương án.
- Mở nhiều danh sách khác nhau rồi không biết danh sách nào mới nhất.
- Xem bảng điểm liên tục nhưng không thay đổi được quyết định hiện tại.

Chỉ giữ điều giúp bạn **quyết định, thực hiện hoặc kiểm tra**. Khi một hướng bị loại, ghi lý do ngắn rồi đóng các mục chỉ phục vụ hướng đó.

## 10. Bài tự luyện

Bạn đang làm bài cửa sổ ở trên. Sau khi code xong, bạn có bản ghi:

```text
- Sample đúng.
- Chưa chắc dấu so sánh.
- Có thể tràn.
- Đang in giá trị sum để debug.
- Muốn đổi sang tên biến ngắn hơn.
```

Hãy tự làm trước khi đọc gợi ý:

1. Chuyển các ghi chú mơ hồ thành hành động có thể xác minh.
2. Chọn một việc đang làm và những việc phải xong trước khi nộp.
3. Viết điểm tiếp tục nếu bạn phải rời bài ngay.
4. Giải thích vì sao “sample đúng” chưa đủ để đóng các mục còn lại.

### Gợi ý tự đối chiếu

- Kiểm tra dấu so sánh bằng `a=[2,2], S=4`, đáp án 2.
- Tính cận tổng $2\cdot10^{14}$, kiểm tra kiểu của `sum`, `S` và cách đọc đầu vào.
- Xóa dòng debug, chạy lại để kiểm tra đầu ra chỉ còn đáp án.
- Không ưu tiên đổi tên biến nếu tên hiện tại vẫn rõ và lời giải chưa qua các kiểm tra cần thiết.
- Điểm tiếp tục phải nêu một hành động đầu tiên, chẳng hạn “chạy ca tổng bằng ngưỡng”, thay vì “kiểm tra tiếp”.
- Sample chỉ xác nhận một số dữ liệu cụ thể; nó không bao phủ ràng buộc số lớn, mọi biên hay chứng minh tính đúng đắn.

## Kết luận

Giữ tập trung trong thi lập trình là biết mình đang giải quyết câu hỏi nào và không để việc dang dở chỉ tồn tại trong trí nhớ. Hãy giữ một nhiệm vụ đang làm, ghi các rủi ro thành hành động kiểm tra, phân biệt giả thuyết với điều đã xác minh, và để lại điểm tiếp tục trước mỗi lần chuyển hướng.

Bản ghi tốt không cần dài. Nó cần giúp bạn trả lời ngay: **“Bước tiếp theo là gì, và bằng chứng nào cho biết bước đó đã xong?”**

