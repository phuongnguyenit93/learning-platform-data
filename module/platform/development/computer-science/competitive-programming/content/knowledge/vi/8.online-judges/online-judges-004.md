# Phân tích Runtime Error, lỗi truy cập bộ nhớ và lỗi ngăn xếp

Runtime Error cho biết chương trình không hoàn tất theo cách hệ thống chấm chấp nhận trong quá trình chạy. Nó không phải tên của một nguyên nhân duy nhất. Truy cập ngoài mảng, dùng tham chiếu hết hiệu lực, đệ quy quá sâu, chia cho không hoặc một ngoại lệ không được xử lý đều có thể dẫn đến kết quả lỗi khi chạy, tùy ngôn ngữ và hệ thống chấm.

Muốn sửa đúng, cần biến nhãn kết quả thành một chuỗi bằng chứng: đầu vào nào gây lỗi, thao tác nào vi phạm điều kiện, trạng thái nào đã trở nên sai trước đó. Bài học tập trung vào lỗi bộ nhớ và ngăn xếp trong C++, đồng thời đối chiếu các biểu hiện thường gặp ở Python.

Sau bài học, bạn cần có khả năng:

- Phân biệt nơi chương trình dừng với nơi lỗi đầu tiên xảy ra.
- Kiểm tra miền chỉ số, kích thước vùng chứa và vòng đời tham chiếu.
- Phân tích đệ quy vô hạn và đệ quy hữu hạn nhưng quá sâu.
- Dùng báo cáo công cụ hoặc traceback để thu hẹp nguyên nhân.
- Sửa theo bất biến rồi kiểm tra lại, thay vì tăng mảng hoặc bỏ qua ngoại lệ theo cảm giác.

## 1. Đọc kết quả chấm đúng mức

Các hệ thống có thể dùng tên hoặc cách phân loại khác nhau. Vì vậy, cần xem thông tin thực sự được cung cấp: nhãn kết quả, thông báo lỗi, mã thoát, tín hiệu nếu có, thời gian, bộ nhớ và dữ liệu test nếu được công khai.

| Quan sát | Có thể gợi ý | Chưa đủ để kết luận |
|---|---|---|
| Lỗi ngay với dữ liệu nhỏ | Chỉ số cơ sở, đầu vào đọc lệch, chia cho không, con trỏ sai | Không chỉ ra duy nhất một dòng lỗi |
| Chỉ lỗi với dữ liệu lớn | Độ sâu, cấp phát, giới hạn mảng, tràn phép tính tạo kích thước | Không tự chứng minh là lỗi ngăn xếp |
| Lỗi với cây hình dây nhưng không lỗi cây cân bằng | Độ sâu lời gọi phụ thuộc hình dạng | Vẫn cần kiểm tra thông báo và mã |
| Thay vài dòng gỡ lỗi thì hiện tượng đổi | Có thể có hành vi không xác định hoặc thay đổi tài nguyên | Không có nghĩa lỗi đã được sửa |
| Python có traceback | Có vị trí và loại ngoại lệ để lần theo | Nguyên nhân dữ liệu sai có thể nằm trước dòng cuối |

Một chương trình dùng quá nhiều bộ nhớ có thể được chấm là Memory Limit Exceeded, nhưng cách một lần cấp phát thất bại biểu hiện thành ngoại lệ hoặc kết quả chấm còn phụ thuộc môi trường. Không ánh xạ một dấu hiệu thành một nguyên nhân tuyệt đối.

Cũng không nên học thuộc một mã thoát thành một kết luận di động. Cách biểu diễn lỗi và tín hiệu có thể khác giữa hệ điều hành, công cụ chạy và hệ thống chấm.

## 2. C++: truy cập không hợp lệ không được bảo đảm sẽ dừng ngay

Với:

```cpp
vector<int> a(n);
```

miền chỉ số phần tử là `0..n - 1`. Đọc hoặc ghi `a[n]` không hợp lệ. Nhưng dùng toán tử `[]` không có nghĩa chương trình sẽ luôn ném một ngoại lệ kiểm tra chỉ số.

Hành vi không xác định có thể biểu hiện thành:

- Chương trình dừng tại chỗ truy cập.
- Một giá trị sai nhưng vẫn chạy tiếp.
- Ghi hỏng dữ liệu khác rồi dừng ở một dòng về sau.
- Kết quả khác nhau khi đổi chế độ tối ưu hoặc môi trường.

Vì thế, câu “mình đã chạy và không bị crash” không chứng minh thao tác truy cập an toàn. Và dòng cuối trong thông báo dừng có thể chỉ là nơi hậu quả xuất hiện.

### Nhìn vào điều kiện hợp lệ của từng thao tác

| Thao tác | Điều kiện cần kiểm tra |
|---|---|
| `a[i]` | `i` thuộc miền phần tử đã tồn tại |
| `a.back()` | Vector không rỗng |
| `pending.pop_back()` | Vector không rỗng trước khi lấy ra |
| Giải tham chiếu iterator | Iterator chỉ một phần tử hợp lệ, không phải `end()` |
| Dùng tham chiếu hoặc con trỏ | Đối tượng còn sống và thao tác trước đó chưa làm mất hiệu lực |
| Chuyển một số thành kích thước | Giá trị và phép tính tạo kích thước hợp lệ, đủ bộ nhớ |

Đây là các nghĩa vụ của cài đặt, không tự được bảo đảm chỉ vì công thức thuật toán đúng.

## 3. Ca phân tích: mảng tiền tố thiếu một ô

Giả sử cần tổng tiền tố của dãy `a[0..n)`, với `n ≥ 1`. Mã sau sai:

```cpp
vector<long long> prefix(n, 0);
for (int i = 1; i <= n; ++i) {
    prefix[i] = prefix[i - 1] + a[i - 1];
}
```

Định nghĩa đang dùng là:

```text
prefix[k] = tổng k phần tử đầu
```

Do đó cần các trạng thái `prefix[0]`, `prefix[1]`, …, `prefix[n]`, tổng cộng `n + 1` ô. Nhưng vector chỉ có `n` phần tử. Khi `i == n`, phép ghi `prefix[n]` vượt ngoài miền.

Cách sửa theo đúng định nghĩa:

```cpp
vector<long long> prefix(n + 1, 0);
for (int i = 1; i <= n; ++i) {
    prefix[i] = prefix[i - 1] + a[i - 1];
}
```

Không sửa bằng cách đổi điều kiện thành `i < n` rồi vẫn dùng `prefix[n]` trong truy vấn. Cách đó bỏ mất việc tính trạng thái cuối, chứ chưa khôi phục ý nghĩa của bảng.

Với dãy `[2, 4, 6]`, mảng đúng là:

```text
prefix = [0, 2, 6, 12]
```

Tổng đoạn một gốc, đóng hai đầu `[L, R]` là:

```text
prefix[R] - prefix[L - 1]
```

Truy vấn toàn dãy dùng `prefix[n]`, nên ô phụ là một phần thật sự của mô hình.

### Đối chiếu Python

```python
prefix = [0] * n
for i in range(1, n + 1):
    prefix[i] = prefix[i - 1] + values[i - 1]
```

Ở bước cuối, phép ghi vượt miền list thường tạo `IndexError`. Bản sửa vẫn là cấp đủ `n + 1` trạng thái theo định nghĩa, không phải bắt ngoại lệ rồi bỏ qua phép ghi.

Hai ngôn ngữ có thể biểu hiện khác nhau, nhưng nguyên nhân mô hình là cùng một lỗi kích thước.

## 4. Những lỗi miền chỉ số thường gặp

### 4.1. Trộn chỉ số từ `1` và từ `0`

Đề cho đỉnh `1..n`, mã cấp phát `graph(n)` nhưng dùng trực tiếp `graph[n]`. Có hai cách hợp lệ:

- Chuyển mọi đỉnh sang `0..n - 1` và cấp `n` ô.
- Giữ chỉ số `1..n` và cấp đủ miền, thường là `n + 1` ô.

Phải dùng nhất quán cả khi đọc, duyệt và xuất. Chỉ tăng kích thước mà không hiểu quy ước có thể che một lỗi ở nơi khác.

### 4.2. Khoảng nửa mở nhưng duyệt đóng hai đầu

Hàm nhận `[l, r)` mà dùng `i <= r` sẽ đọc thêm tại `r`. Khi `r == n`, đó là truy cập ngoài mảng.

### 4.3. Ký hiệu ngoài bảng chữ cái

`frequency[c - 'a']` với `26` ô chỉ đúng khi `c` được bảo đảm thuộc bảng chữ cái đã ánh xạ. Chữ hoa, dấu câu hoặc byte ngoài ASCII có thể tạo chỉ số không hợp lệ.

### 4.4. Kiểu không dấu và dãy rỗng

`a.size() - 1` không tạo giá trị `-1` theo ý muốn khi `a` rỗng, vì kích thước có kiểu không dấu. Một vòng lặp dựa trên biểu thức này có thể chạy vào vùng không có phần tử.

### 4.5. Dùng `reserve` như thể đã tạo phần tử

```cpp
vector<int> a;
a.reserve(n);
a[0] = 5; // Chua co phan tu nao neu a van rong.
```

Dung lượng dự trữ không phải kích thước. Cần `resize(n)` hoặc tạo `vector<int> a(n)` trước khi ghi theo chỉ số trong miền đó.

## 5. Vòng đời bộ nhớ: chỉ số đúng vẫn có thể dùng đối tượng không còn hợp lệ

Một lỗi khác là tham chiếu đến phần tử cũ sau khi vector có thể cấp phát lại.

```cpp
Frame& current = frames.back();
frames.push_back(child_frame);
++current.next_neighbor; // current co the da mat hieu luc.
```

Nếu `push_back` cần vùng chứa lớn hơn, các phần tử có thể được chuyển sang vùng mới. Tham chiếu `current` vẫn trỏ vào vị trí cũ và không còn được phép dùng như trước.

Một cách viết phù hợp nếu thuật toán cần tăng tiến độ cha trước khi gọi con:

```cpp
++frames.back().next_neighbor;
frames.push_back(child_frame);
// Khong dung lai tham chieu cu sau push_back.
```

Hoặc lưu một chỉ số hợp lệ rồi truy cập lại qua vector sau khi thao tác hoàn tất, nếu đối tượng logic vẫn nằm ở chỉ số đó. Cần chứng minh điều này theo các thao tác thực sự thực hiện.

`reserve` có thể tránh một số lần cấp phát lại trong một miền kích thước đã biết, nhưng không phải lý do tổng quát để bỏ qua mọi quy tắc hiệu lực tham chiếu.

Các trường hợp cùng nhóm gồm:

- Dùng con trỏ sau khi vùng nhớ đã được giải phóng.
- Trả về tham chiếu đến biến cục bộ đã hết vòng đời.
- Dùng iterator sau một thao tác xóa hoặc thay đổi làm nó mất hiệu lực.
- Lấy phần tử khỏi container rồi tiếp tục dùng một tham chiếu tới phần tử đó.

Kiểm tra con trỏ khác `nullptr` không tự chứng minh đối tượng còn sống. Một con trỏ có thể vẫn giữ địa chỉ cũ sau khi đối tượng đã bị hủy.

## 6. Ngăn xếp: đệ quy không dừng và đệ quy quá sâu

Cần tách hai nguyên nhân.

### 6.1. Đệ quy không tiến tới cơ sở

Ví dụ, một hàm gọi lại chính nó với cùng tham số mà không có cơ chế kết thúc. Dù đầu vào rất nhỏ, chuỗi lời gọi vẫn tăng mãi.

Trong đồ thị tổng quát, chỉ bỏ đỉnh cha chưa đủ để ngăn chu trình. Với tam giác `1—2—3—1`, cách duyệt bỏ riêng cạnh về cha có thể đi vòng lại đỉnh cũ rồi tiếp tục gọi.

Nếu đề cho đồ thị tổng quát, cần một cơ chế đánh dấu phù hợp, chẳng hạn đánh dấu đỉnh ngay khi bắt đầu thăm và chỉ gọi đỉnh chưa thăm. Nếu đề bảo đảm là cây, việc bỏ cha có thể đủ vì không có chu trình khác; không dùng một đồ thị ngoài miền cây để bác bỏ một thuật toán có tiền điều kiện cây.

### 6.2. Đệ quy dừng về mặt toán học nhưng chiều sâu quá lớn

DFS trên cây hình dây có `n` đỉnh kết thúc sau khi xử lý đủ cây, nhưng từ một đầu mút có thể giữ `O(n)` lời gọi đồng thời.

Một hàm `O(n)` thời gian không vì thế có `O(1)` bộ nhớ lời gọi. Cần tính cả độ sâu và dữ liệu cục bộ của mỗi khung.

Dấu hiệu so sánh hữu ích:

- Hình dây dài tạo chuỗi gọi sâu.
- Hình sao có thể có cùng số đỉnh nhưng chuỗi gọi ngắn.
- Cây cân bằng thường không kiểm tra được trường hợp sâu tuyến tính.

Nếu chỉ tăng giới hạn hoặc làm nhỏ biến cục bộ mà không sửa một chu trình gọi vô hạn, chương trình chỉ có thể thất bại muộn hơn.

### 6.3. Chuyển sang cách lặp phải giữ đúng thứ tự công việc

Để chỉ tìm tập đỉnh đến được, có thể dùng ngăn xếp đỉnh và đánh dấu khi thêm. Nếu cần cộng kết quả từ con về cha, phải có hậu thứ tự hoặc khung mô phỏng thời điểm con hoàn tất.

Chuyển sang lặp có thể loại bỏ chuỗi gọi sâu, nhưng vẫn cần bộ nhớ cho cấu trúc chờ. Nó không sửa việc thêm mãi một trạng thái do điều kiện đánh dấu sai.

## 7. Phân biệt lỗi ngăn xếp với lỗi một mảng nằm trên ngăn xếp

Hai mô tả có chữ “stack” có thể chỉ những vấn đề khác nhau:

| Hiện tượng | Ý nghĩa cần xem xét |
|---|---|
| Truy cập vượt một mảng cục bộ | Lỗi biên của đối tượng nằm trên ngăn xếp |
| Hết khả năng duy trì thêm lời gọi | Độ sâu hoặc kích thước khung gọi quá lớn |
| Ngăn xếp tường minh rỗng nhưng vẫn lấy phần tử | Vi phạm điều kiện của container do chương trình quản lý |

Ví dụ, báo cáo `stack-buffer-overflow` của một công cụ kiểm tra thường hướng tới truy cập vượt một vùng đối tượng cục bộ, không đồng nghĩa chỉ cần giảm độ sâu đệ quy. Ngược lại, chuỗi gọi lặp lại rất sâu có thể làm cần kiểm tra cơ sở, thước đo giảm và giới hạn ngăn xếp.

Hãy đọc cả loại thao tác, vị trí nguồn và chuỗi lời gọi, thay vì chỉ tìm một từ trong thông báo.

## 8. Cấp phát quá lớn và phép tính kích thước

Một kích thước sai có thể xuất hiện trước cả thuật toán chính:

- Đọc lệch định dạng làm `n` mang giá trị không đúng.
- Một số âm bị chuyển sang kiểu kích thước không dấu.
- Phép nhân số hàng với số cột tràn trước khi cấp phát.
- Cấu trúc `O(n²)` không phù hợp dù phép tính kích thước dùng kiểu đủ rộng.

Ví dụ, với ma trận `n × n`, số ô là `n²`. Tính bằng một kiểu hẹp có thể sai ngay ở phép nhân. Đổi sang kiểu rộng sửa cách tính số ô, nhưng nếu số ô thực sự vẫn quá lớn thì thuật toán chưa đáp ứng bộ nhớ.

Ước lượng ít nhất:

```text
Số ô × kích thước một phần tử
```

và cộng các vùng cùng tồn tại, cấu trúc quản lý, danh sách phụ hoặc dữ liệu tạm nếu có.

Một lời giải danh sách kề cho đồ thị thưa thường cần bộ nhớ theo `n + m`, trong khi ma trận kề cần theo `n²`. Không chữa một mô hình bộ nhớ không phù hợp bằng cách bắt ngoại lệ cấp phát rồi tiếp tục như thể dữ liệu đã có.

Khi chẩn đoán, ghi kích thước ngay trước cấp phát và kiểm tra nó với giới hạn đề. Đừng tự chặn `n` về một số nhỏ để tránh lỗi rồi bỏ bớt dữ liệu mà vẫn in đáp án.

## 9. Python: traceback và ngoại lệ giúp chỉ ra lớp lỗi

Python thường biểu diễn nhiều lỗi chạy bằng ngoại lệ có traceback. Dòng cuối cho biết loại ngoại lệ và thông báo; các khung phía trên cho biết đường gọi tới đó.

| Ngoại lệ | Điều nên kiểm tra |
|---|---|
| `IndexError` | Chỉ số list hoặc chuỗi, container rỗng |
| `KeyError` | Khóa không có trong dictionary theo cách truy cập đang dùng |
| `RecursionError` | Chuỗi gọi vượt giới hạn; cơ sở, chu trình và độ sâu |
| `ZeroDivisionError` | Mẫu số, phép chia hoặc modulo |
| `ValueError` khi chuyển số | Token không đúng dạng, dữ liệu đọc lệch trường |
| `MemoryError` | Khối lượng cấp phát, vòng đời dữ liệu và mô hình bộ nhớ |

Nhãn Runtime Error của hệ thống chấm không tự cho biết ngoại lệ nào đã xảy ra. Nếu có thể tái tạo cục bộ, dùng traceback đầy đủ để phân loại.

### 9.1. Chỉ số âm có thể gây sai âm thầm

Trong Python, `a[-1]` là phần tử cuối nếu dãy không rỗng. Một lỗi đáng lẽ là “chưa có chỉ số”, dùng `-1`, có thể trở thành một lần đọc hợp lệ nhưng sai ý nghĩa, dẫn tới Wrong Answer thay vì `IndexError`.

Lát cắt cũng có quy tắc xử lý biên riêng và có thể tạo một dãy rỗng thay vì báo lỗi ngay. Nếu sau đó lấy phần tử đầu của dãy rỗng, traceback xuất hiện ở bước sau. Cần tìm nơi dữ liệu đã trở nên sai trước đó.

### 9.2. Không che nguyên nhân bằng bắt mọi ngoại lệ

Bọc toàn bộ chương trình trong một `try/except` rồi in một giá trị mặc định có thể làm mất traceback và tạo đáp án sai. Chỉ xử lý một ngoại lệ khi đặc tả có ý nghĩa xử lý phù hợp.

Tương tự, trong C++, `catch (...)` không phải cách biến mọi lỗi bộ nhớ hoặc hành vi không xác định thành một tình huống an toàn. Một lỗi truy cập không hợp lệ không được bảo đảm xuất hiện dưới dạng ngoại lệ C++ thông thường để bắt.

## 10. Dùng công cụ kiểm tra C++ trong môi trường tự thử

Một bản biên dịch phục vụ chẩn đoán có thể thêm thông tin nguồn và các kiểm tra động. Nếu môi trường có Clang cùng bộ runtime tương ứng, một lệnh mẫu là:

```text
clang++ -std=c++17 -O1 -g -Wall -Wextra -fsanitize=address,undefined -fno-omit-frame-pointer main.cpp -o main_debug
```

Đây là lệnh minh họa để người học sử dụng trong môi trường phù hợp, không phải báo cáo rằng nó đã được chạy cho một bài nộp cụ thể.

- AddressSanitizer giúp phát hiện các lỗi truy cập bộ nhớ như vượt vùng hoặc dùng vùng đã giải phóng; tùy chọn thông tin gỡ lỗi và giữ frame pointer hỗ trợ lần theo báo cáo. [Tài liệu AddressSanitizer](https://clang.llvm.org/docs/AddressSanitizer.html).
- UndefinedBehaviorSanitizer bổ sung các kiểm tra cho một số dạng hành vi không xác định, như tràn số nguyên có dấu, dịch bit không hợp lệ và một số truy cập hoặc con trỏ sai. Không phải mọi loại kiểm tra đều nằm trong cùng một nhóm tùy chọn. [Tài liệu UndefinedBehaviorSanitizer](https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html).

Phải dùng trình biên dịch và bước liên kết hỗ trợ các tùy chọn cùng runtime đó. Nếu môi trường không có hỗ trợ, chọn công cụ tương ứng đang có hoặc dùng các kiểm tra nguồn và debugger phù hợp; đừng coi lỗi thiếu runtime là bằng chứng thuật toán sai.

### 10.1. Đọc một báo cáo theo thứ tự

1. Loại lỗi được phát hiện.
2. Thao tác đọc hay ghi, kích thước thao tác nếu có.
3. Dòng mã nguồn liên quan đầu tiên trong chương trình của bạn.
4. Vùng nhớ đó được tạo ở đâu hoặc bị giải phóng ở đâu, nếu công cụ cung cấp.
5. Chuỗi gọi dẫn tới thao tác.

Các nhãn như `heap-buffer-overflow`, `stack-buffer-overflow`, `use-after-free` là gợi ý về loại vi phạm được phát hiện. Không tự điền một thông báo mẫu vào nhật ký như thể đó là báo cáo thật của lần chạy.

### 10.2. Không đồng nhất kiểm tra động với chứng minh

Sanitizer chỉ kiểm tra những lần chạy và những loại lỗi mà nó hỗ trợ. Chạy không có báo cáo trên vài ca không chứng minh mọi truy cập đều an toàn với mọi đầu vào.

Các công cụ trên cũng không tự phát hiện mọi trường hợp đọc một giá trị chưa khởi tạo. Cần kết hợp cảnh báo trình biên dịch, cách khởi tạo rõ ràng và lập luận về lần ghi trước lần đọc.

Bản có kiểm tra động dùng thêm tài nguyên và có thể có hành vi thời gian, bộ nhớ khác bản tối ưu thông thường. Dùng nó để tìm lỗi, rồi kiểm tra bản sẽ nộp với cấu hình phù hợp; không lấy số đo của hai chế độ khác nhau để so hiệu năng mà không ghi chú.

## 11. Kiểm tra điều kiện ngay tại nơi sử dụng

Trong lúc tự thử, có thể đặt các giả thiết dưới dạng kiểm tra:

```cpp
assert(0 <= index && index < n);
assert(!pending.empty());
```

Sau khi bảo đảm điều kiện, mới truy cập phần tử tương ứng. Cần đưa đúng header và không đặt các thao tác có tác dụng phụ bắt buộc bên trong `assert`, vì kiểm tra này có thể bị tắt ở một số cấu hình biên dịch.

Với vector, tạm dùng `at()` tại một điểm nghi ngờ có thể giúp phát hiện chỉ số ngoài miền bằng ngoại lệ kiểm tra biên. Nhưng đổi sang `at()` rồi bắt lỗi để bỏ qua phần tử không phải sửa thuật toán.

Các thông tin gỡ lỗi có ích gồm:

```text
chỉ số đang dùng
kích thước hiện tại của container
miền đầu mút mà hàm nhận
đỉnh hiện tại và cha
độ sâu logic
số phần tử đang chờ
số thứ tự test hoặc thao tác
```

Chỉ ghi lượng cần thiết. In mọi trạng thái của một ca rất lớn có thể làm thay đổi thời gian và lượng xuất, khiến việc khoanh vùng khó hơn. Tốt hơn là tìm một ca nhỏ hoặc ghi gần vị trí đầu tiên vi phạm bất biến.

## 12. Quy trình sửa Runtime Error theo bằng chứng

### Bước 1 — Giữ lại đúng phiên bản và đầu vào

Lưu mã nguồn đã gây lỗi, phiên bản công cụ, tùy chọn chạy và đầu vào có thể tái tạo. Nếu chỉ có kết quả chấm mà chưa có ca lỗi, ghi rõ điều đó; không tạo một nguyên nhân giả từ nhãn kết quả.

### Bước 2 — Tái tạo và lấy thông báo đầy đủ

Chạy lại trong môi trường tự thử phù hợp. Với Python, giữ traceback. Với C++, dùng bản có thông tin chẩn đoán hoặc công cụ kiểm tra khi có thể.

Một lần chạy thành công ở môi trường khác là thông tin bổ sung, không xóa bỏ lần lỗi đã có. Đặc biệt với hành vi không xác định, thay đổi môi trường có thể đổi biểu hiện.

### Bước 3 — Tìm thao tác sai đầu tiên

Nếu vùng nhớ đã bị ghi hỏng, lỗi cuối có thể chỉ là hậu quả. Ưu tiên báo cáo đầu tiên và lần theo giá trị dẫn đến chỉ số, kích thước hoặc tham chiếu không hợp lệ.

Ví dụ, không chỉ hỏi vì sao `a[index]` sai; hãy hỏi `index` được tạo từ phép trừ nào, có dùng sentinel chưa kiểm tra hoặc có đọc lệch input không.

### Bước 4 — Thu nhỏ ca nhưng giữ đúng miền đầu vào

Thử giảm số phần tử, cạnh hoặc thao tác mà vẫn tái tạo lỗi. Khi xóa một đỉnh, phải cập nhật cạnh và chỉ số để ca vẫn hợp lệ. Không dùng dãy rỗng để bác bỏ một bài đã bảo đảm không rỗng.

Với lỗi tài nguyên, kích thước lớn có thể là phần thiết yếu. Khi đó, thu nhỏ tới vùng còn quan sát được lỗi và ghi hình dạng dữ liệu, thay vì ép mọi lỗi về một ca vài phần tử.

### Bước 5 — Viết lại điều kiện hoặc bất biến bị vi phạm

Ví dụ:

```text
prefix cần n + 1 trạng thái
mọi đỉnh chỉ được đưa vào ngăn xếp một lần
tham chiếu không được dùng sau thao tác có thể cấp phát lại
mỗi lời gọi con phải tiến tới cơ sở
```

Một câu như vậy giải thích được vì sao bản sửa loại nguyên nhân, thay vì chỉ làm ca hiện tại hết crash.

### Bước 6 — Sửa và kiểm tra đúng phạm vi

Chạy lại ca lỗi và các ca biên liên quan: đầu, cuối, rỗng nếu hợp lệ, kích thước lớn, hình dây hoặc chu trình tùy đặc tả. Nếu sửa vòng đời trạng thái, thêm nhiều test liên tiếp.

Sau khi kiểm tra phù hợp đã qua, đối chiếu bản nộp với bản đã kiểm tra, bỏ dữ liệu gỡ lỗi không thuộc đầu ra và giữ ca lỗi làm kiểm thử hồi quy.

## 13. Những cách sửa che triệu chứng

### Tăng mảng thật lớn mà không xác định miền

Có thể làm một ca không chạm vùng lỗi, nhưng chưa giải thích vì sao chỉ số hợp lệ. Nếu thuật toán đang dùng nhầm chỉ số từ `1`, đọc sentinel như phần tử hoặc lặp thừa một lần, cần sửa đúng hợp đồng.

### Bắt ngoại lệ rồi tiếp tục với dữ liệu thiếu

Nếu một phép truy cập hoặc cấp phát thất bại, bỏ qua nó thường phá ý nghĩa trạng thái. Chỉ được tiếp tục khi có quy tắc xử lý được đặc tả và chứng minh hỗ trợ.

### Tăng giới hạn đệ quy không kiểm tra logic

Không sửa được lời gọi không giảm hoặc chu trình chưa đánh dấu. Với lời gọi hữu hạn nhưng sâu, vẫn cần xem tài nguyên và cân nhắc cách lặp.

### Tắt tối ưu rồi coi là đã sửa

Nếu hành vi thay đổi theo cấu hình biên dịch, có thể tồn tại lỗi chưa được giải quyết. Cần tìm vi phạm cụ thể, không coi một chế độ ít làm lộ lỗi là lời giải đúng.

### Chuyển số sang kiểu rộng nhưng giữ mô hình bộ nhớ quá lớn

Số ô được tính đúng có thể vẫn vượt bộ nhớ. Cần đổi cấu trúc hoặc thuật toán nếu giới hạn yêu cầu, không chỉ đổi kiểu phép nhân.

### Chỉ kiểm tra đầu ra trước lúc crash

Có thể những dòng đầu đúng nhưng chương trình chưa hoàn tất các truy vấn hoặc chưa gửi toàn bộ phần xuất. Một bài nộp phải hoàn thành toàn bộ yêu cầu và kết thúc phù hợp, không chỉ tạo một tiền tố đáp án đúng.

## 14. Bộ ca kiểm tra theo nhóm nguyên nhân

| Nhóm nghi ngờ | Ca nên tạo |
|---|---|
| Lệch một đơn vị | Một phần tử; truy vấn đầu, cuối và toàn dãy |
| Container rỗng | Không có ứng viên hoặc không có phần tử chờ nếu đề cho phép |
| Trạng thái giữa các test | Lớn–nhỏ–lớn; nhiều cạnh rồi ít cạnh |
| Chỉ số từ bảng ký hiệu | Ký hiệu đầu, cuối và mọi nhóm hợp lệ khác của đề |
| Đệ quy sâu | Cây hình dây dài |
| Chu trình không được chặn | Chu trình nhỏ nếu đồ thị tổng quát được cho phép |
| Cấp phát | Kích thước sát cận và tích các chiều |
| Tham chiếu vector | Trường hợp làm số phần tử tăng qua các lần cấp phát |
| Tràn tạo chỉ số hoặc kích thước | Giá trị sát giới hạn của biểu thức trung gian |

Ca thử phải đi cùng một giả thuyết. Nếu phát hiện lỗi, lưu đầu vào và bằng chứng; nếu chưa phát hiện, chỉ kết luận giả thuyết chưa được chứng minh bằng các ca đó, không khẳng định toàn bộ chương trình đã an toàn.

## 15. Bài tập tự luyện

### Bài 1 — Thiếu ô tiền tố

Mảng `prefix` có `n` ô nhưng vòng lặp ghi từ `prefix[1]` đến `prefix[n]`. Hãy nêu chính xác trạng thái bị thiếu và sửa theo ý nghĩa “tổng `k` phần tử đầu”. Vì sao chỉ đổi vòng lặp thành `i < n` chưa đủ?

### Bài 2 — Lỗi chỉ xuất hiện với dữ liệu lớn

Một chương trình đúng trên ca nhỏ nhưng Runtime Error trên ca lớn. Hãy nêu ba nguyên nhân khác nhau có thể phù hợp, thay vì kết luận ngay là stack overflow.

### Bài 3 — Chu trình ba đỉnh

DFS chỉ bỏ qua cha chạy trên tam giác. Vì sao có thể gọi lại đỉnh cũ? Nếu bài bảo đảm đồ thị là cây, tam giác có phải phản ví dụ hợp lệ cho bài đó không?

### Bài 4 — Tham chiếu cũ

Vì sao một `Frame&` lấy từ `vector` có thể mất hiệu lực sau `push_back`? Việc tham chiếu không phải `nullptr` có chứng minh dùng nó an toàn không?

### Bài 5 — Python và chỉ số `-1`

Một hàm tìm kiếm trả `-1` khi không thấy. Chương trình dùng ngay `a[result]` với một list không rỗng. Vì sao có thể nhận Wrong Answer thay vì `IndexError`?

### Bài 6 — Báo cáo có chữ “stack”

Giải thích sự khác nhau giữa truy cập vượt mảng cục bộ và một chuỗi đệ quy quá sâu. Vì sao không thể dùng cùng một cách sửa cho cả hai chỉ từ một từ trong thông báo?

### Bài 7 — Công cụ không báo lỗi

Bản có sanitizer chạy qua mười ca nhỏ mà không báo lỗi. Có thể kết luận mọi đầu vào hợp lệ đều không có lỗi bộ nhớ không? Bạn còn cần gì để có một lời giải đáng tin?

## 16. Gợi ý tự đối chiếu

**Bài 1.** Cần `prefix[0..n]`, tức `n + 1` trạng thái. Cấp `n + 1` ô và tính đủ đến `n`. Dừng trước `n` bỏ trạng thái tổng toàn dãy mà truy vấn có thể cần.

**Bài 2.** Có thể là đệ quy sâu, chỉ số vượt kích thước mảng đã cấp, hoặc cấp phát quá lớn. Cũng có thể phép tính trung gian tạo kích thước hoặc chỉ số bị tràn. Cần thêm báo cáo và ca tái tạo để phân biệt.

**Bài 3.** Sau khi đi qua ba cạnh, đỉnh bắt đầu không phải cha trực tiếp của lời gọi hiện tại nên có thể bị gọi lại. Với đồ thị tổng quát cần đánh dấu phù hợp. Tam giác không thuộc miền cây, nên không phải phản ví dụ hợp lệ cho thuật toán chỉ nhận cây theo đề.

**Bài 4.** Vector có thể chuyển phần tử sang vùng nhớ mới khi tăng dung lượng. Tham chiếu cũ không tự chuyển theo. Tính hợp lệ phụ thuộc vòng đời và quy tắc mất hiệu lực, không chỉ một phép kiểm tra địa chỉ.

**Bài 5.** Python hiểu `-1` là chỉ số phần tử cuối của list không rỗng. Cần kiểm tra kết quả tìm kiếm trước khi truy cập, thay vì mong thao tác sai ý nghĩa luôn phát sinh ngoại lệ.

**Bài 6.** Một trường hợp là vi phạm biên của một đối tượng; trường hợp kia là nhu cầu lời gọi vượt khả năng tài nguyên hoặc lời gọi không dừng. Cần sửa chỉ số và kích thước trong trường hợp đầu; kiểm tra cơ sở, chu trình, độ sâu và cách lặp trong trường hợp sau.

**Bài 7.** Không. Công cụ chỉ quan sát các lần chạy và lớp lỗi được hỗ trợ. Cần định nghĩa miền truy cập, chứng minh bất biến và điều kiện dừng, kiểm tra kiểu số cùng tài nguyên, rồi dùng các ca có mục đích để kiểm tra cài đặt.

## 17. Danh sách tự kiểm tra trước khi nộp lại

1. Đã có đầu vào hoặc điều kiện tái tạo lỗi rõ ràng chưa?
2. Mọi chỉ số, đầu mút và truy cập container rỗng có hợp lệ không?
3. Kích thước đã cấp phát có khớp định nghĩa trạng thái không?
4. Tham chiếu, con trỏ và iterator có còn hiệu lực tại lúc dùng không?
5. Mỗi lần đọc giá trị có một lần ghi đúng trước đó không?
6. Đệ quy có dừng và có độ sâu phù hợp trường hợp xấu nhất không?
7. Phép tính kích thước và tổng bộ nhớ có phù hợp giới hạn không?
8. Bản sửa có giải thích được bằng một điều kiện hoặc bất biến cụ thể không?
9. Đã kiểm tra lại ca lỗi và những biên liên quan trên đúng bản định nộp chưa?

Sửa Runtime Error hiệu quả là tìm điều kiện bị vi phạm đầu tiên rồi khôi phục nó. Khi có đầu vào tái tạo, báo cáo cụ thể và một bất biến rõ ràng, bạn có thể phân biệt lỗi truy cập, lỗi vòng đời và lỗi ngăn xếp mà không phải thử các thay đổi ngẫu nhiên.