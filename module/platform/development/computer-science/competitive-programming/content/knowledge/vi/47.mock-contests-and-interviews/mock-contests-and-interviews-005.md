# Đổi vai người giải và người phản biện: kiểm tra độ phức tạp và phản ví dụ

Trong thi thử và phỏng vấn, tìm được tên thuật toán chưa đủ. Người giải cần nói rõ thuật toán áp dụng cho đề nào, tại sao đúng, và có chạy trong giới hạn hay không. Người phản biện giúp kiểm tra ba điều đó bằng câu hỏi có mục tiêu, không phải bằng việc liên tục đưa thêm yêu cầu ngoài đề.

Bài học này hướng dẫn một buổi đổi vai quanh bài tổng đoạn: bắt đầu với dữ liệu tĩnh, giảm ngân sách bộ nhớ một nửa, rồi bổ sung cập nhật trực tuyến. Kết quả cần có là một lập luận có thể kiểm tra được, một cài đặt đúng hợp đồng và một phản ví dụ nhỏ cho phương án sai.

## 1. Hai vai cùng bảo vệ một lời giải đúng

| Vai | Trách nhiệm chính | Điều cần tránh |
|---|---|---|
| Người giải | Làm rõ đề; đề xuất cách làm; phát biểu bất biến; tính thời gian và bộ nhớ; kiểm tra mã | Chỉ nói “dùng Fenwick, độ phức tạp log” |
| Người phản biện | Tìm giả định chưa nói; yêu cầu giải thích một bước; đưa ca kiểm thử phân biệt đúng và sai | Đổi đề ngầm, hỏi mẹo không liên quan hoặc đọc luôn đáp án |
| Cả hai | Ghi điều đã xác nhận, điều bị bác bỏ và điều chưa kiểm chứng | Coi vài ca chạy đúng là chứng minh tổng quát |

Trong tình huống **thi-thu-90-phut**, phần phỏng vấn theo cặp diễn ra sau lượt thi, với bài tổng đoạn từ buổi luyện. Người phản biện lần lượt giảm ngân sách bộ nhớ một nửa rồi yêu cầu cập nhật trực tuyến. Không cộng kết quả sau lượt thi vào số bài đúng trong 90 phút.

Nếu đề tổng đoạn của buổi luyện có giới hạn hoặc loại cập nhật khác, hai người phải ghi lại chúng trước khi bắt đầu. Dữ kiện dưới đây là **một hợp đồng minh họa độc lập**, được nêu đầy đủ để có thể luyện ngay; không phải giả định rằng đề trước đó có cùng giới hạn.

## 2. Chốt hợp đồng trước khi chọn cấu trúc dữ liệu

### Hợp đồng dùng xuyên suốt ví dụ

- Có mảng số nguyên `a[1..n]`, với `1 ≤ n ≤ 100000`.
- Có `q` yêu cầu, với `1 ≤ q ≤ 100000`.
- Ban đầu `|a[i]| ≤ 10^9`; giá trị âm và số 0 đều hợp lệ.
- `SUM l r` hỏi tổng các phần tử từ `l` đến `r`, **bao gồm cả hai đầu**, với `1 ≤ l ≤ r ≤ n`.
- Ở vòng có cập nhật, `ADD i delta` nghĩa là cộng `delta` vào phần tử tại vị trí `i`, với `1 ≤ i ≤ n` và `|delta| ≤ 10^9`. Đây không phải phép gán.
- Các giá trị ban đầu được đọc trước các yêu cầu. Ở vòng trực tuyến, phải xử lý theo thứ tự đến và trả lời một truy vấn trước khi đọc yêu cầu tiếp theo; không biết trước các yêu cầu tương lai.
- Trong phần tính dung lượng, giả sử môi trường dùng 8 byte cho một số nguyên 64 bit và `1 MiB = 1048576` byte.
- Ngân sách minh họa chỉ dành cho **các mảng dữ liệu số**, không phải tổng bộ nhớ của cả tiến trình. Khi áp dụng cho hệ thống chấm, phải chừa thêm chỗ cho chương trình, bộ đệm vào/ra và các thành phần khác.

Vì có tối đa `100000` phần tử và tối đa `100000` phép cộng, tổng trị tuyệt đối của dữ liệu ban đầu và mọi lượng cộng không vượt `2 × 10^14`. Các tổng đoạn và tổng trong cấu trúc dữ liệu vì vậy cần kiểu 64 bit; kiểu nguyên có dấu 32 bit không đủ.

### Ba vòng, chỉ đổi điều đã công bố

| Vòng | Yêu cầu | Ngân sách cho mảng dữ liệu số |
|---|---|---:|
| 1 | Chỉ có `SUM`, mảng không đổi | 2 MiB |
| 2 | Vẫn chỉ có `SUM`, giảm bộ nhớ một nửa | 1 MiB |
| 3 | Có cả `ADD` và `SUM` trực tuyến | Giữ 1 MiB |

“Trực tuyến” tự nó không có nghĩa là có cập nhật. Mảng tĩnh vẫn có thể nhận truy vấn trực tuyến bằng tổng tiền tố. Điều làm phương án phải thay đổi ở vòng 3 là **các phần tử được cập nhật xen kẽ truy vấn**.

Người giải có thể mở đầu:

> Tôi dùng chỉ số từ 1, đoạn đóng [l, r], và hiểu ADD là cộng thêm. Vòng đầu mảng không đổi. Tôi sẽ tính riêng thời gian khởi tạo, thời gian mỗi yêu cầu và bộ nhớ đỉnh của các mảng.

Đây là lúc người phản biện sửa mọi hiểu nhầm. Không chờ đến cuối mới nói rằng “thật ra cập nhật là gán cả đoạn”.

## 3. Trình bày một lời giải theo bốn lớp

Một lời trình bày ngắn nhưng đủ có thể theo thứ tự:

1. **Trạng thái lưu gì?** Nêu ý nghĩa của mỗi cấu trúc dữ liệu.
2. **Vì sao kết quả đúng?** Phát biểu bất biến hoặc công thức, giải thích khởi tạo và cách duy trì.
3. **Chi phí ở đâu?** Đếm khởi tạo, từng thao tác và tổng chi phí theo `n, q`.
4. **Ca nào dễ làm sai?** Chọn ca kiểm thử tấn công đúng một giả định.

Chẳng hạn, “bộ nhớ O(n)” chưa trả lời được câu hỏi mảng có vừa 1 MiB hay không. Cần nói thêm số mảng, số phần tử mỗi mảng và số byte mỗi phần tử.

Tương tự, “mỗi truy vấn O(1)” chưa phải tổng thời gian: vẫn phải đọc đầu vào và xây dữ liệu ban đầu.

## 4. Vòng 1 và 2: tổng tiền tố, nhưng đừng giữ dữ liệu thừa

Đặt:

```text
P[0] = 0
P[i] = P[i - 1] + a[i]      với 1 ≤ i ≤ n
SUM(l, r) = P[r] - P[l - 1]
```

**Bất biến xây dựng:** sau khi đọc `i` giá trị đầu, `P[i]` bằng tổng `a[1] + ... + a[i]`, và các giá trị tiền tố trước đó đã đúng.

- Cơ sở: `P[0] = 0` là tổng của đoạn rỗng.
- Bước tiếp: cộng đúng phần tử mới `a[i]` vào tổng của `i - 1` phần tử.
- Khi trả lời, trừ phần trước `l` khỏi phần đến `r`, còn lại đúng đoạn cần hỏi.

### Phản biện ngân sách bộ nhớ

Một cách cài đặt ban đầu giữ cả `A[0..n]` và `P[0..n]` bằng số nguyên 64 bit:

```text
2 × (100000 + 1) × 8 = 1600016 byte
```

Hai mảng này vừa 2 MiB nhưng không vừa 1 MiB. Tuy nhiên, chưa cần đổi sang thuật toán khác. Có thể đọc từng giá trị vào một biến tạm rồi cập nhật `P`, không giữ `A`:

```text
P[0] = 0
for i = 1..n:
    đọc x
    P[i] = P[i - 1] + x
```

Mảng duy nhất dùng:

```text
(100000 + 1) × 8 = 800008 byte < 1048576 byte
```

Thời gian vẫn là `O(n)` khởi tạo, `O(1)` mỗi truy vấn, tổng `O(n + q)`; bộ nhớ vẫn là `O(n)`. Ký hiệu Big-O không thay đổi, nhưng lượng bộ nhớ thực tế của các mảng giảm một nửa.

Một đoạn trao đổi tốt:

> **Phản biện:** Tôi giảm ngân sách mảng từ 2 MiB xuống 1 MiB. Phương án có còn dùng được không?  
> **Người giải:** Bản giữ cả A và P không vừa. Nhưng truy vấn chỉ cần P, nên tôi bỏ A và xây P khi đọc. Một mảng 100001 số 64 bit dùng 800008 byte. Công thức và thời gian truy vấn không đổi.

Nếu người giải đã chỉ giữ một mảng từ đầu, không được giả vờ rằng họ đã vượt giới hạn. Ghi nhận phương án hiện tại đã đáp ứng vòng 2 rồi tiếp tục.

## 5. Vòng 3: cập nhật xen kẽ làm tiền tố cũ mất hiệu lực

Sau `ADD i delta`, mọi `P[j]` với `j ≥ i` đều thay đổi. Có hai cách đơn giản:

- Không sửa `P`: trả lời sai.
- Sửa mọi tiền tố bị ảnh hưởng: đúng, nhưng một lần cập nhật tốn `O(n)` trong trường hợp xấu nhất.

Với nhiều cập nhật ở đầu mảng, tổng chi phí có thể là `O(nq)`. Đây là điểm yếu về độ phức tạp, không phải lỗi mà một ca đầu vào nhỏ nhất thiết thể hiện bằng quá thời gian.

### Phương án một mảng: cây Fenwick

Dùng một mảng `bit[1..n]`. Đặt `lowbit(i) = i & (-i)`, là giá trị của bit 1 thấp nhất trong biểu diễn nhị phân của số nguyên dương `i`.

**Bất biến:** `bit[i]` lưu tổng trên đoạn:

```text
[i - lowbit(i) + 1, i]
```

Ví dụ `bit[6]` lưu đoạn `[5, 6]`, còn `bit[8]` lưu đoạn `[1, 8]`.

Để tính tổng tiền tố đến `r`, cộng `bit[r]`, rồi thay `r` bằng `r - lowbit(r)` cho đến 0. Các đoạn được lấy không giao nhau và ghép lại thành `[1, r]` ban đầu. Chẳng hạn, tiền tố đến 7 được tách thành `[7,7]`, `[5,6]`, `[1,4]`.

Khi cộng thêm tại vị trí `i`, cập nhật các nút theo:

```text
i, i + lowbit(i), ...
```

Đó là các nút Fenwick có đoạn chứa vị trí được cập nhật. Mỗi đoạn như vậy tăng đúng `delta`, còn các đoạn không chứa vị trí đó không đổi, nên bất biến được giữ.

Vẫn trả lời tổng đoạn bằng:

```text
prefix(r) - prefix(l - 1)
```

### Giải thích độ phức tạp thay vì chỉ đọc tên cấu trúc

- Trong truy vấn tiền tố, mỗi bước xóa một bit 1 của chỉ số, nên có nhiều nhất `O(log n)` bước.
- Trong cập nhật, mỗi bước đi lên một nút tổ tiên, làm vị trí bit 1 thấp nhất tăng lên; có `O(log n)` nút trước khi vượt `n`.
- Một `SUM` thực hiện hai truy vấn tiền tố, vẫn là `O(log n)`.
- Một mảng 64 bit có `n + 1` phần tử vẫn dùng 800008 byte khi `n = 100000`.
- Không giữ thêm mảng `A`, không giữ toàn bộ danh sách yêu cầu.

Phải kiểm tra cách xây dựng: nếu đọc từng giá trị rồi gọi thao tác cộng `add`, thời gian khởi tạo được tính là `O(n log n)`. Mã dưới đây dùng cách xây tuyến tính, nên khởi tạo là `O(n)` và tổng thời gian là `O(n + q log n)`.

## 6. Cài đặt tham chiếu và cách tự kiểm tra

Đọc đầu vào theo định dạng:

```text
n q
a1 a2 ... an
q dòng, mỗi dòng là SUM l r hoặc ADD i delta
```

Chỉ lệnh `SUM` sinh một dòng kết quả. Đầu vào bảo đảm đúng hợp đồng đã chốt.

```cpp
#include <bits/stdc++.h>
using namespace std;

struct Fenwick {
    int n;
    vector<long long> bit;

    explicit Fenwick(int size) : n(size), bit(size + 1, 0) {}

    // Đọc và xây trực tiếp trong bit, không cấp phát mảng a.
    void read_initial_values(istream& in) {
        for (int i = 1; i <= n; ++i) {
            long long x;
            in >> x;
            bit[i] += x;

            int parent = i + (i & -i);
            if (parent <= n) {
                bit[parent] += bit[i];
            }
        }
    }

    void add(int i, long long delta) {
        for (; i <= n; i += i & -i) {
            bit[i] += delta;
        }
    }

    long long prefix(int i) const {
        long long result = 0;
        for (; i > 0; i -= i & -i) {
            result += bit[i];
        }
        return result;
    }

    long long range_sum(int l, int r) const {
        return prefix(r) - prefix(l - 1);
    }
};

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    static_assert(sizeof(long long) == 8,
                  "Vi du bo nho gia dinh so nguyen 64 bit chiem 8 byte");

    int n, q;
    if (!(cin >> n >> q)) return 0;

    Fenwick fw(n);
    fw.read_initial_values(cin);

    for (int k = 0; k < q; ++k) {
        string type;
        cin >> type;
        if (type == "SUM") {
            int l, r;
            cin >> l >> r;
            cout << fw.range_sum(l, r) << '\n';
        } else if (type == "ADD") {
            int i;
            long long delta;
            cin >> i >> delta;
            fw.add(i, delta);
        }
    }
}
```

Trong bước xây tuyến tính, các đóng góp từ những nút con có chỉ số nhỏ hơn đã được chuyển đến `bit[i]` trước khi xử lý `i`. Sau khi cộng giá trị ban đầu tại `i`, đoạn của nút này hoàn chỉnh và được chuyển đúng một lần đến nút cha. Mỗi chỉ số chỉ làm số lượng thao tác hằng số, do đó quá trình xây mất `O(n)`.

### Ca kiểm thử để hai người cùng lần vết

```text
Input
5 5
2 -1 4 0 3
SUM 2 4
ADD 3 -5
SUM 2 4
SUM 1 5
SUM 3 3

Output
3
-2
3
-1
```

Sau cập nhật, mảng là `[2, -1, -1, 0, 3]`. Hãy tự tính các tổng trước khi nhìn kết quả của chương trình. Đây là kết quả kỳ vọng để tự đối chiếu, không phải một lần chạy hay kết quả chấp nhận từ hệ thống chấm.

## 7. Đưa phản ví dụ vào đúng chỗ của lập luận

Một phản ví dụ cần có ba phần:

1. Đầu vào hợp lệ theo hợp đồng.
2. Kết quả đúng, tự tính được.
3. Kết quả phương án sai trả về và bước suy luận gây sai.

Không gọi một ca là phản ví dụ nếu chỉ nói “có thể chương trình bị lỗi”. Phải chỉ rõ nó bác bỏ công thức hoặc cách duy trì nào.

### Ví dụ A: sai biên trái

Phương án sai dùng `P[r] - P[l]`.

```text
n = 1, a = [7]
SUM 1 1
Đúng: 7
Công thức sai: P[1] - P[1] = 0
```

Ca một phần tử đã đủ bác bỏ công thức; không cần mảng dài hoặc số ngẫu nhiên.

### Ví dụ B: dùng lại tiền tố tĩnh sau cập nhật

Ban đầu có thể thấy lỗi trên mảng năm phần tử ở trên. Rút gọn bằng cách bỏ những phần tử và yêu cầu không liên quan, ta còn:

```text
n = 1, a = [0]
ADD 1 1
SUM 1 1
Đúng: 1
Tiền tố không cập nhật: 0
```

Phản ví dụ chỉ chứng minh rằng cách **không sửa tiền tố** là sai. Nó không bác bỏ cách sửa mọi tiền tố; cách đó có thể đúng nhưng chậm.

### Ví dụ C: hiểu cộng thêm thành gán

```text
n = 1, a = [4]
ADD 1 3
SUM 1 1
Đúng: 7
Nếu thực hiện a[1] = 3: nhận 3
```

Đừng dùng `a = [0]` để phân biệt hai phép này: gán 3 và cộng 3 đều cho 3. Ca kiểm thử tốt phải làm hai cách hiểu cho ra kết quả khác nhau.

### Rút gọn mà không làm mất lỗi

Sau khi tìm được ca sai, thử:

- Bỏ một yêu cầu không cần thiết.
- Bỏ bớt phần tử, rồi sửa chỉ số để đầu vào vẫn hợp lệ.
- Giảm trị tuyệt đối của số.
- Chạy lại hoặc lần vết lại sau mỗi lần rút gọn.

Giữ thay đổi chỉ khi hai kết quả vẫn khác nhau. Một ca nhỏ giúp định vị lỗi, nhưng không thay cho chứng minh đúng trên mọi đầu vào.

Với lỗi độ phức tạp, người phản biện nên yêu cầu cả một **họ đầu vào**: nhiều lần `ADD 1 delta` buộc cách sửa tiền tố phải chạm gần `n` phần tử mỗi lần. Nêu số thao tác theo `n, q`; không chỉ khẳng định “chạy chậm trên máy tôi”.

## 8. Quy trình đổi vai để không biến thành đọc đáp án

### Lượt đầu

Người giải bắt đầu với vòng tĩnh và tự trình bày. Người phản biện chỉ can thiệp khi có một điểm cần kiểm tra, chẳng hạn:

| Câu hỏi phản biện | Bằng chứng cần nghe hoặc thấy |
|---|---|
| “Đoạn có chứa phần tử ở vị trí l không?” | Quy ước đoạn đóng và công thức trừ `l - 1` |
| “Giảm bộ nhớ một nửa thì bỏ được gì?” | Số mảng thực sự tồn tại cùng lúc và phép tính byte |
| “Sau ADD, trạng thái nào mất hiệu lực?” | Các tiền tố từ vị trí cập nhật trở đi |
| “Vì sao vòng lặp này không chạy n lần?” | Cách chỉ số thay đổi, số bước tối đa |
| “Đầu vào nào bác bỏ cách làm cũ?” | Một ca hợp lệ có kết quả đúng và kết quả sai |
| “Khởi tạo có thực sự tuyến tính không?” | Đối chiếu cách xây trong mã với cách tính thời gian |

Nên yêu cầu người giải thử tự sửa sau khi gặp phản ví dụ. Nếu cần gợi ý, tăng dần mức trợ giúp: hỏi về trạng thái bị ảnh hưởng, gợi ý chia tổng thành các khối, rồi mới gọi tên Fenwick. Ghi rõ mức trợ giúp, không tính một lời giải được đọc lại là tự tìm ra.

### Đổi vai

Người từng phản biện đóng ghi chú và trở thành người giải. Họ phải tự trình bày lại:

- Hợp đồng cập nhật và chỉ số.
- Bất biến của cấu trúc lưu trữ.
- Một lập luận đúng cho truy vấn và cập nhật.
- Thời gian khởi tạo, từng thao tác, tổng thời gian và bộ nhớ.
- Một phản ví dụ cho lỗi đã chọn.

Người từng giải giờ làm phản biện, yêu cầu lần vết một ca biên khác, chẳng hạn `n = 1`, cập nhật âm, hoặc nhiều cập nhật cùng vị trí. Đổi dữ liệu giúp kiểm tra hiểu biết; không tự đổi `ADD` thành gán hay đổi tổng thành giá trị nhỏ nhất.

Vì cả hai đã nghe lời giải ở lượt đầu, lượt đổi vai đánh giá **khả năng giải thích và kiểm tra lại**, không phải bằng chứng rằng người thứ hai tự phát minh được thuật toán.

## 9. Chốt bằng một biên bản ngắn có thể dùng lại

Mỗi người hoàn thành bảng sau, bằng lời của mình:

| Mục | Nội dung cần ghi |
|---|---|
| Hợp đồng | Chỉ số, đoạn đóng, loại cập nhật, giới hạn |
| Phương án cuối | Dữ liệu lưu, công thức truy vấn, quy tắc cập nhật |
| Bất biến | Một câu đủ cụ thể để đối chiếu với mã |
| Độ phức tạp | Khởi tạo; mỗi loại thao tác; tổng; bộ nhớ |
| Phản ví dụ | Ca đã rút gọn; kết quả đúng; lỗi bị bác bỏ |
| Mức trợ giúp | Tự làm, nhận câu hỏi gợi mở hay đã xem lời giải |
| Bằng chứng kiểm tra | Lần vết tay, chạy cục bộ, so với lời giải chậm, hoặc kết quả chấm thực sự |

Có thể so Fenwick với mô phỏng trực tiếp trên mảng nhỏ: cập nhật phần tử trong `O(1)`, duyệt đoạn để tính tổng trong `O(n)`. Sinh ca nhỏ với cả giá trị âm, đoạn một phần tử, toàn mảng và cập nhật lặp; lưu ca đầu tiên có hai kết quả khác nhau rồi rút gọn nó. Bản mô phỏng dùng để đối chiếu ở giai đoạn luyện, không phải phương án đáp ứng mọi giới hạn lớn.

Khi đo hai phương án, dùng cùng đầu vào, cùng máy và cùng chế độ biên dịch. Ghi riêng thời gian xây và xử lý nếu có thể; không biến một số đo đơn lẻ thành kết luận về Big-O. Nếu chưa chạy, để trạng thái “chưa đo”, không điền số giả định.

Trong tình huống luyện đã nêu, lưu biên bản này cùng nhật ký, mã nguồn, bộ sinh, phản ví dụ rút gọn và bảng đo. Sau bảy ngày, làm lại từ tệp trống và phân biệt rõ đề đã biết với đề mới. Không cần nộp trực tuyến để thực hiện buổi đổi vai; chỉ ghi “được chấp nhận” khi thật sự có kết quả đó từ hệ thống chấm.

## Điểm cần nhớ

Một buổi phản biện tốt không kết thúc ở câu “dùng Fenwick”. Nó kết thúc khi cả hai người đều có thể nói rõ **đang giải đề nào, trạng thái có ý nghĩa gì, vì sao từng bước đúng, chi phí được tính từ đâu và ca nhỏ nào làm lộ cách nghĩ sai**. Đổi vai là cách kiểm tra rằng sự hiểu biết đó thuộc về cả hai, không chỉ người nói trước.

