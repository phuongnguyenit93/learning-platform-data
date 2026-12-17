# Quản lý bộ đệm, thứ tự và chi phí kết hợp

Trong chia để trị, bước kết hợp thường đọc kết quả của các phần con rồi ghi một kết quả lớn hơn. Nếu ghi đè dữ liệu chưa đọc, dùng vùng đệm sai chỉ số hoặc khởi tạo lại một mảng lớn ở mọi nút, một thuật toán có ý tưởng đúng vẫn có thể sai hoặc vượt giới hạn.

Cần thiết kế cùng lúc ba hợp đồng: mỗi lời gọi trả dữ liệu theo thứ tự nào, vùng nào được đọc hoặc ghi ở từng pha và chi phí kết hợp tính theo độ dài đoạn hay theo toàn bài. Bài học dùng merge sort làm ví dụ chính, rồi liên hệ với đếm cặp và xử lý ngoại tuyến.

## 1. Vùng đệm là nơi giữ kết quả trong khi nguồn còn cần được đọc

Giả sử hai nửa đã sắp:

```text
Nguồn: [2,5 | 1,4]
```

Kết quả trộn cần bắt đầu bằng `1`. Nếu ghi ngay `1` vào ô đầu của chính mảng nguồn, giá trị `2` chưa được lấy có thể bị mất.

Một vùng đệm riêng cho phép:

```text
Đọc hai nửa nguồn
→ ghi đoạn đã trộn vào buffer
→ sau khi đọc xong nguồn, chép kết quả về
```

Không phải mọi thao tác tại chỗ đều sai; có các thuật toán trộn tại chỗ với cơ chế riêng. Nhưng một phép trộn hai con trỏ thông thường cần bảo vệ những phần tử nguồn chưa dùng. Không được chỉ đổi tên mảng đích thành mảng nguồn rồi giữ nguyên chứng minh.

## 2. Hợp đồng của một lời gọi merge sort

Chọn đoạn nửa mở `[left,right)` theo chỉ số từ `0`:

```text
0 ≤ left ≤ right ≤ n
```

Hợp đồng hàm:

- Khi trả về, `values[left..right)` đã được sắp không giảm theo khóa.
- Mọi bản ghi của đoạn được giữ đúng một lần.
- Các bản ghi bằng khóa giữ thứ tự tương đối nếu yêu cầu ổn định.
- Các phần ngoài đoạn không bị thay đổi ngoài hợp đồng.
- `buffer` có đủ phần tử để truy cập cùng miền chỉ số.

Bộ đệm không cần chứa dữ liệu có ý nghĩa trước khi bước gộp bắt đầu, nếu bước gộp ghi đầy đủ mọi ô sẽ đọc lại.

Lời gọi cha chỉ được giả sử những hậu điều kiện này sau khi lời gọi con hoàn tất. Không giả sử cả mảng toàn cục đã sắp khi mới xử lý một phần con.

### Chọn thống nhất chỉ số bộ đệm

Có hai cách hợp lệ:

```text
Buffer toàn cục theo chỉ số thật: ghi buffer[left..right)
Buffer cục bộ theo chỉ số tương đối: ghi buffer[0..right-left)
```

Cách thứ hai cần chuyển vị trí khi chép lại. Trộn hai quy ước, chẳng hạn ghi theo chỉ số cục bộ rồi đọc theo chỉ số toàn cục, tạo lỗi dù kích thước tổng có vẻ đủ.

Trong mã chính, dùng một buffer cỡ `n` và cùng chỉ số với mảng nguồn.

## 3. Cấp một lần, tái sử dụng theo từng đoạn

Tạo:

```cpp
vector<Item> buffer(values.size());
```

rồi truyền cùng vùng đó qua các lời gọi.

Hai lời gọi con xử lý hai đoạn rời nhau. Sau khi con trái kết thúc, con phải có thể dùng phần buffer của nó. Sau cả hai con, cha ghi đè toàn đoạn buffer của cha vì dữ liệu tạm cũ không còn cần.

Không cần mỗi nút giữ một bản kết quả riêng tồn tại mãi sau khi trả về, nếu kết quả cuối đã nằm ở đúng đoạn trong mảng chính.

### Không cần xóa buffer về không ở mỗi nút

Nếu bước trộn sẽ gán đủ `right-left` ô, các giá trị cũ trong buffer không ảnh hưởng. Xóa trước chỉ thêm công việc.

Một thao tác reset toàn bộ `n` ô tại mọi nút đặc biệt nguy hiểm. Cây có `O(n)` nút, nên riêng phần xóa có thể thành `O(n²)`, thay vì `O(n log n)` như dự kiến cho merge sort.

Điều cần chứng minh là mọi ô được đọc đã được ghi đúng trong lần sử dụng hiện tại, không phải mọi ô của toàn bộ vùng nhớ đều bằng một giá trị mặc định trước mọi lời gọi.

## 4. Cài đặt C++17 với các bản ghi có khóa bằng nhau

### Đặc tả minh họa

Cho `0 ≤ n ≤ 200000` bản ghi. Mỗi bản ghi có một khóa nguyên với trị tuyệt đối không quá `10⁹`. Cần sắp theo khóa tăng và giữ thứ tự đầu vào của các bản ghi có cùng khóa.

Mã gắn mỗi bản ghi với `original_id` một gốc để quan sát tính ổn định. Nó in khóa và chỉ số gốc sau sắp.

```cpp
#include <iostream>
#include <vector>
using namespace std;

struct Item {
    long long key;
    int original_id;
};

void merge_sort(
    vector<Item>& values,
    vector<Item>& buffer,
    int left,
    int right
) {
    if (right - left <= 1) return;

    int middle = left + (right - left) / 2;
    merge_sort(values, buffer, left, middle);
    merge_sort(values, buffer, middle, right);

    if (values[middle - 1].key <= values[middle].key) {
        return;
    }

    int i = left;
    int j = middle;
    int out = left;

    while (i < middle && j < right) {
        if (values[i].key <= values[j].key) {
            buffer[out++] = values[i++];
        } else {
            buffer[out++] = values[j++];
        }
    }
    while (i < middle) buffer[out++] = values[i++];
    while (j < right) buffer[out++] = values[j++];

    for (int position = left; position < right; ++position) {
        values[position] = buffer[position];
    }
}

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    int n;
    cin >> n;
    vector<Item> values(n);
    for (int i = 0; i < n; ++i) {
        cin >> values[i].key;
        values[i].original_id = i + 1;
    }

    vector<Item> buffer(n);
    merge_sort(values, buffer, 0, n);

    for (const Item& item : values) {
        cout << item.key << ' ' << item.original_id << '\n';
    }
}
```

Ca tự đối chiếu:

```text
5
3 1 3 1 2
```

Kết quả:

```text
1 2
1 4
2 5
3 1
3 3
```

Hai bản ghi khóa `1` giữ chỉ số `2` trước `4`; hai bản ghi khóa `3` giữ chỉ số `1` trước `3`. Đây là ca để tự chạy, không phải báo cáo đã thực thi.

### Bộ đệm phải có kích thước thật

`reserve(n)` chỉ dự trữ dung lượng, không tạo `n` phần tử. Nếu buffer có kích thước `0`, truy cập `buffer[out]` vẫn không hợp lệ dù đã reserve.

Mã dùng `vector<Item> buffer(n)` để các phần tử tồn tại. Nếu chọn cách append vào buffer cục bộ, phải đổi hợp đồng chỉ số và thao tác tương ứng.

## 5. Vì sao phép trộn ghi đầy đủ đúng một đoạn?

Ban đầu `i = left`, `j = middle`, `out = left`. Mỗi bước lấy đúng một phần tử chưa dùng từ một trong hai nửa và tăng `out` một đơn vị.

Khi một phía hết, hai vòng cuối lấy toàn bộ phần còn lại của phía kia. Tổng số phần tử hai nửa là `right-left`, nên cuối cùng:

```text
out = right
```

Mọi ô `buffer[left..right)` đã được gán đúng một lần. Không có ô ngoài đoạn được đọc lại để chép kết quả.

Hai nửa nguồn đều không giảm. Mỗi bước chọn đầu nhỏ hơn trong hai phần chưa dùng, nên đầu ra không giảm và không bỏ sót bản ghi.

Vì cả hai nguồn chỉ được đọc trong pha trộn và mảng chính chưa bị chép đè cho tới khi trộn xong, không có phần tử chưa đọc bị phá.

Đó là lý do có thể dùng buffer chứa dữ liệu cũ: mọi phần cần đọc của lần này đã được ghi đầy đủ trước khi đọc.

## 6. Tính ổn định phụ thuộc dấu bằng

Khi hai đầu có khóa bằng nhau, mã lấy bản ghi trái trước:

```cpp
if (values[i].key <= values[j].key)
```

Mọi bản ghi trái xuất hiện trước các bản ghi phải theo thứ tự đầu vào của miền hiện tại. Hai nửa con đã giữ ổn định, nên lấy trái trước khi bằng nhau giữ thứ tự tương đối toàn đoạn.

Nếu đổi thành `<` và lấy phải khi bằng nhau, giá trị khóa vẫn được sắp đúng, nhưng thứ tự các bản ghi cùng khóa qua biên có thể bị đảo. Đây không phải một lỗi nếu hợp đồng không cần ổn định, nhưng sai với đặc tả minh họa.

Nếu đã thêm `original_id` vào comparator như một khóa phụ, bạn đang sắp theo một quan hệ đầy đủ hơn. Nó có thể tạo thứ tự đầu vào trong trường hợp cụ thể, nhưng cần phân biệt đó với tính ổn định theo khóa chính.

### Đừng suy rộng quy tắc bằng nhau cho mọi bài đếm

Trong đếm nghịch thế nghiêm ngặt `a[i] > a[j]`, lấy trái khi bằng nhau giúp không đếm cặp bằng nhau. Nhưng một quan hệ khác có thể cần đếm dấu `≤` hoặc xử lý cập nhật trước truy vấn ở cùng khóa.

Tính ổn định của bước sắp và luật chấp nhận đóng góp trong bước đếm là hai nghĩa vụ liên quan nhưng không đồng nhất. Viết điều kiện của bài trước rồi chọn thứ tự và dấu tương ứng.

## 7. Điều kiện bỏ qua merge cần đúng hậu điều kiện

Mã có tối ưu:

```cpp
if (values[middle - 1].key <= values[middle].key) return;
```

Hai nửa đã sắp. Nếu phần tử lớn nhất trái không lớn hơn phần tử nhỏ nhất phải, toàn đoạn nối đã không giảm. Các bản ghi bằng nhau qua biên vẫn có trái trước phải, nên cũng giữ ổn định.

Vì kết quả cần nằm trong `values`, dữ liệu hiện tại đã thỏa hậu điều kiện, có thể bỏ trộn và chép lại. Trên dữ liệu đã sắp, cây vẫn thăm các nút nhưng nhiều bước kết hợp chỉ làm một so sánh, có thể giảm công việc so với trường hợp xấu nhất.

### Bỏ merge không đồng nghĩa bỏ mọi công việc đếm chéo

Nếu hàm còn đếm cặp `a[i] > 2·a[j]`, việc cả đoạn đã không giảm không bảo đảm không có cặp hợp lệ khi có số âm. Ví dụ `[-5,-3]` đã tăng nhưng `-5 > -6` đúng.

Một điều kiện cho phép bỏ việc sắp lại chưa tự cho phép bỏ bước tính thông tin khác. Trong bài đếm hoặc CDQ, phải chứng minh riêng rằng đóng góp chéo bằng `0` hoặc đã được tính.

### Đích nằm ở buffer khác thì phải xét lại

Nếu hợp đồng yêu cầu kết quả nằm ở một mảng đích khác nguồn, thấy nguồn đã sắp chưa đủ để trả ngay: đích có thể vẫn cũ. Phải chép hoặc có một bất biến khác bảo đảm đích đã đúng.

Tối ưu return sớm chỉ đúng theo vị trí mà kết quả được cam kết tồn tại.

## 8. Phân tích chi phí theo từng mức

Với đoạn dài `m`, bước trộn ghi `m` bản ghi vào buffer rồi chép `m` bản ghi về mảng chính. Đó là hai lượt tuyến tính, nên vẫn là `O(m)`, không phải `O(m²)`.

Với phép chia gần đôi:

```text
T(n) = T(⌊n/2⌋) + T(⌈n/2⌉) + O(n)
```

Ở mỗi mức, các đoạn rời nhau có tổng độ dài `n`, nên công việc gộp toàn mức là `O(n)`. Có `O(log n)` mức, tổng `O(n log n)` trường hợp xấu nhất.

Không tính mỗi vòng trong bước gộp thành một hệ số nhân độc lập: các vòng trộn và chép chạy nối tiếp. Ngược lại, nếu bên trong mỗi lần lấy phần tử lại tìm hoặc dịch một đoạn dài, chi phí có thể thực sự tăng thêm một hệ số.

Ví dụ làm sai mô hình tuyến tính:

- Xóa phần tử đầu một mảng động bằng thao tác phải dịch phần còn lại.
- Chèn từng phần tử vào giữa một vector đã sắp.
- Tìm lại vị trí bằng quét từ đầu cho mỗi phần tử.
- Xóa buffer toàn miền `n` trong mỗi nút nhỏ.
- Sắp lại toàn đoạn bằng một thao tác `O(m log m)` tại mọi bước gộp mà chưa tính thêm.

Chi phí phải xuất phát từ thao tác thực tế của mã, không chỉ tên gọi “merge”.

## 9. Bộ nhớ đỉnh khác tổng lượng cấp phát

Mã chính có:

- Mảng `values`: `O(n)` bản ghi.
- Một buffer: `O(n)` bản ghi.
- Chuỗi gọi: `O(log n)` khung nhỏ.

Tổng bộ nhớ theo bậc là `O(n)`. Cây đệ quy có nhiều nút, nhưng không giữ mọi khung của toàn cây cùng lúc. Hai con được xử lý rồi kết thúc theo thứ tự trước khi cha gộp.

Nếu mỗi lời gọi tạo các vector con, cần xem cụ thể những vùng nào còn sống khi gọi sâu. Tổng số phần tử được sao chép qua mọi mức có thể là `O(n log n)`, nhưng điều đó chưa tự có nghĩa bộ nhớ đỉnh cũng bằng tổng cấp phát của cả lần chạy.

Ngược lại, nếu bạn lưu mọi bản kết quả con trong một cấu trúc để dùng về sau, các vùng có thể sống đồng thời và bộ nhớ đỉnh thực sự tăng. Không dùng một kết luận chung cho mọi cách viết đệ quy có slice.

### Kích thước bản ghi

Một `Item` có `long long` và `int` không nhất thiết chiếm đúng tổng các kích thước trường do có thể có padding để căn chỉnh. Khi dự tính số byte, dùng thông tin kiểu và môi trường thật, không chỉ đếm số trường.

Bộ nhớ của container, dung lượng dư, đầu vào thô và chuỗi kết quả cũng có thể cùng tồn tại. Số phần tử của buffer chỉ là một phần của bộ nhớ toàn tiến trình.

## 10. Luân phiên nguồn–đích để tránh chép về mỗi mức

Một biến thể merge sort cho phép hai mảng đổi vai trò sau mỗi mức. Ý tưởng:

```text
Con sắp kết quả vào mảng mà cha sẽ đọc làm nguồn.
Cha trộn từ nguồn đó sang mảng đích của mình.
```

Mẫu đệ quy dưới đây giả sử ban đầu cả hai vùng chứa cùng dữ liệu đầu vào. Trong mỗi lời gọi, các con đổi vai trò nguồn–đích.

```cpp
void split_merge(vector<Item>& source, vector<Item>& target,
                 int left, int right) {
    if (right - left <= 1) return;

    int middle = left + (right - left) / 2;
    split_merge(target, source, left, middle);
    split_merge(target, source, middle, right);

    int i = left;
    int j = middle;
    for (int out = left; out < right; ++out) {
        if (i < middle
            && (j >= right || source[i].key <= source[j].key)) {
            target[out] = source[i++];
        } else {
            target[out] = source[j++];
        }
    }
}

// Cach goi cho ket qua cuoi nam trong values:
vector<Item> source = values;
split_merge(source, values, 0, static_cast<int>(values.size()));
```

Ở các đoạn cơ sở, hai mảng đã có cùng phần tử gốc nhờ khởi tạo và việc các đoạn anh em không ghi chéo, nên không cần tạo kết quả mới. Các mức phía trên nhận hai nửa đã sắp ở mảng nguồn đúng vai trò.

Mỗi bước gộp chỉ ghi từ nguồn sang đích, không thêm một lượt chép về trong cùng nút. Bậc thời gian vẫn `O(n log n)`, bộ nhớ vẫn `O(n)`; đây là thay đổi hằng số và hợp đồng lưu kết quả.

### Không chép tối ưu return từ phiên bản khác sang

Nếu hai nửa trong `source` đã nối đúng thứ tự, bỏ merge vẫn cần bảo đảm `target[left..right)` đã có cùng kết quả. Nó có thể chưa được cập nhật theo những lần sắp con.

Một nhánh nhanh phù hợp có thể chép nguồn sang đích, hoặc dùng một thiết kế khác có chứng minh. Trả ngay chỉ vì nguồn đã sắp có thể vi phạm vị trí kết quả mà cha trông đợi.

Biến thể này khó theo dõi hơn mã buffer–chép lại cơ bản. Chỉ dùng khi hợp đồng được hiểu rõ và đã kiểm tra, không đổi chỉ để giảm một vòng lặp mà chưa tính rủi ro sai nguồn.

## 11. Phiên bản lặp theo độ rộng đoạn

Có thể tránh lời gọi đệ quy bằng merge sort từ dưới lên:

1. Coi từng phần tử là một đoạn đã sắp dài `1`.
2. Trộn các cặp đoạn dài `1` thành đoạn dài `2`.
3. Trộn các cặp đoạn dài `2` thành đoạn dài tối đa `4`.
4. Tiếp tục tăng độ rộng cho tới phủ toàn mảng.

Nguồn và buffer có thể đổi vai trò sau mỗi lượt. Mỗi lượt phải ghi đủ mọi phần tử của mảng đích, bao gồm đoạn lẻ cuối không có bạn trộn.

Nếu chỉ trộn các cặp đủ hai đoạn rồi bỏ phần dư, sau khi đổi nguồn–đích phần cuối có thể là dữ liệu cũ hoặc chưa hợp lệ. Cần chép đoạn lẻ hoặc tổ chức vòng gộp để nó cũng được chuyển đúng.

Số lượt vẫn logarithm, tổng công việc mỗi lượt tuyến tính. Khi nhân đôi độ rộng hoặc tính `left + 2·width`, kiểm tra miền kiểu số theo giới hạn thay vì giả định phép cộng chỉ số luôn an toàn.

Cách lặp thay cơ chế điều phối nhưng không tự sửa sai thứ tự nguồn–đích hoặc bỏ sót phần dư. Các hậu điều kiện sau mỗi lượt có vai trò tương tự hậu điều kiện lời gọi trong bản đệ quy.

## 12. Chi phí kết hợp trong đếm cặp và xử lý ngoại tuyến

Trong đếm cặp có thứ tự, bước kết hợp thường có hai pha:

```text
Đếm đóng góp trái → phải khi hai tập còn phân biệt
Trộn theo khóa để trả thứ tự cho cha
```

Nếu trộn trước rồi dùng `middle` cũ như ranh giới nguồn gốc, cặp có thể bị đếm sai. Buffer chỉ bảo vệ dữ liệu vật lý; nó không tự bảo vệ ý nghĩa “bên trái theo thứ tự gốc”.

Trong một bước dùng Fenwick tạm, còn có pha hoàn tác:

```text
Thêm những nguồn hợp lệ
Hỏi cho các đích
Hoàn tác đúng những nguồn đã thêm
Trộn hoặc thay đổi thứ tự theo hợp đồng
```

Nếu danh sách nguồn được nhớ bằng chỉ số hiện tại, hoàn tác phải diễn ra trước khi các chỉ số đó trỏ sang những sự kiện khác do merge. Nếu nhớ danh tính độc lập, có thể có cách tổ chức khác, nhưng phải phát biểu rõ.

Chi phí một nút có thể là `O(m log n)` thay vì `O(m)`, vì mỗi nguồn và đích gọi cấu trúc logarithm. Với `O(log n)` mức, tổng có thể là `O(n log² n)`.

Quản lý buffer giúp tránh sao chép thừa, nhưng không xóa hệ số logarithm của cấu trúc hỗ trợ. Phải phân tích cả các thao tác nằm bên trong bước kết hợp.

## 13. Vòng đời dữ liệu và tham chiếu

Trong C++, các nguồn lỗi thường gặp gồm:

- Truyền vector theo giá trị ngoài ý muốn, tạo bản sao ở nhiều lời gọi.
- Giữ tham chiếu tới phần tử rồi `push_back` làm vector có thể cấp phát lại.
- Trả tham chiếu tới buffer cục bộ đã hết vòng đời.
- Hai tên cùng chỉ một vùng nhưng được chứng minh như hai vùng độc lập.
- Xóa hoặc đổi kích thước container trong lúc iterator còn được dùng.

Mã chính tạo buffer trước, không đổi kích thước trong đệ quy và truyền tham chiếu, nên miền truy cập ổn định theo kích thước đã cấp.

Trong Python, slice thường tạo một list mới. Nếu mỗi lời gọi dùng `left = values[:middle]`, `right = values[middle:]`, chi phí sao chép thuộc thuật toán thực tế. Dùng chỉ số và một buffer chung có thể làm chi phí rõ hơn, nhưng cần quản lý đúng vùng ghi.

Không dùng `pop(0)` của list để lấy đầu phần trộn nếu đang dựa vào bước gộp tuyến tính: các lần dịch phần tử có thể làm tổng chi phí lớn hơn. Chỉ số đọc riêng cho từng nửa tránh việc thay đổi container nguồn.

## 14. Kiểm thử cả dữ liệu, thứ tự và vị trí kết quả

Một kiểm thử chỉ xác nhận các khóa không giảm chưa đủ. Mã có thể làm mất một bản ghi hoặc lặp một bản ghi mà khóa vẫn có thứ tự.

Nên kiểm tra:

1. Đầu ra không giảm theo khóa.
2. Đa tập bản ghi giữ nguyên, không thiếu hoặc thêm.
3. Trong từng nhóm cùng khóa, thứ tự gốc được giữ nếu hợp đồng cần ổn định.
4. Với giao diện đoạn, phần ngoài đoạn không đổi.
5. Kết quả nằm ở đúng vector hoặc buffer đã cam kết.

Các ca nhắm vào buffer và lịch gộp:

| Ca | Điều muốn kiểm tra |
|---|---|
| Rỗng, một phần tử | Cơ sở và không truy cập biên không tồn tại |
| Hai phần tử ngược thứ tự | Trộn nhỏ nhất |
| Mọi khóa bằng nhau | Ổn định và dấu bằng |
| Dãy đã sắp | Nhánh bỏ merge có đúng đích không |
| Dãy giảm | Nhiều phần tử lấy từ phải trước |
| Kích thước lẻ | Chia không đều và phần dư |
| Kích thước không là lũy thừa hai | Bản lặp và luân phiên nguồn–đích |
| Nhiều lần gọi đoạn khác nhau | Không đọc buffer cũ ngoài vùng vừa ghi |
| Bản ghi có id khác nhau nhưng cùng khóa | Không lẫn giữa giá trị và danh tính |

Với miền nhỏ, đối chiếu với một cách sắp ổn định độc lập theo hợp đồng hoặc một oracle trực tiếp. Khi có lỗi, ghi cả hai nửa nguồn, vùng buffer đã ghi và vùng đích sau chép; điều này thường chỉ ra ngay sai quy ước chỉ số.

## 15. Đo và diễn giải một tối ưu kết hợp

Khi so các phiên bản buffer cơ bản, luân phiên hai mảng hoặc tạo vector con:

- Dùng cùng dữ liệu và cùng bản ghi.
- Giữ yêu cầu ổn định cùng đầu ra.
- Ghi compiler/interpreter, tùy chọn và lệnh chạy.
- Phân biệt thời gian sắp với thời gian đọc, xuất nếu đang đo theo pha.
- Ghi bộ nhớ đỉnh theo phạm vi công cụ và đơn vị.
- Xác nhận tính đúng trước khi dùng số đo để chọn bản nộp.

Không ghi một mức nhanh hơn cố định cho mọi môi trường. Bỏ một lượt chép có thể giảm công việc truyền dữ liệu trong thiết kế đó, nhưng mức chênh lệch thực còn phụ thuộc bản ghi, bộ nhớ và cách thực thi.

Một bản có công cụ kiểm tra lỗi hoặc cảnh báo runtime không cùng điều kiện với bản tối ưu dùng để đo hiệu năng. Dùng công cụ chẩn đoán để tìm truy cập sai, sau đó kiểm tra đúng bản định nộp bằng các phép đo phù hợp.

Nếu một phiên bản dừng sớm hoặc bỏ phần dư, nó chưa hoàn thành cùng công việc và không được coi là nhanh hơn hợp lệ.

## 16. Khoanh vùng lỗi từ kết quả chấm

Nếu Wrong Answer:

- Mỗi lời gọi có trả đúng thứ tự mà cha trông đợi không?
- Có ghi đè nguồn trước lần đọc cuối không?
- Chỉ số buffer là toàn cục hay tương đối, có bị trộn không?
- Có chép đủ đoạn, kể cả đuôi một phía hoặc đoạn lẻ cuối không?
- Tính ổn định hoặc quy tắc hòa có đúng yêu cầu không?
- Một nhánh return sớm có đặt kết quả đúng mảng đích không?

Nếu Runtime Error, kiểm tra kích thước thật của buffer, `reserve`/`resize`, con trỏ đọc khi một nửa đã hết và tham chiếu mất hiệu lực. Nếu Time Limit Exceeded, tính phần xóa toàn miền, sao chép, dịch đầu hoặc sắp lại ở từng nút.

Nếu Memory Limit Exceeded, liệt kê các vùng còn sống đồng thời, không chỉ buffer đang nhìn thấy. Một bản sao đầu vào, danh sách con và đầu ra đã lưu có thể làm đỉnh khác xa phần ước lượng ban đầu.

Tên chấm là điểm bắt đầu. Một ca hai hoặc ba phần tử có vết đọc–ghi rõ thường giúp tìm nguyên nhân nhanh hơn thay đổi cấu trúc đệm theo cảm giác.

## 17. Bài tập tự luyện

### Bài 1 — Ghi đè nguồn

Với hai nửa `[2,5]`, `[1,4]`, nếu ghi `1` ngay vào ô đầu mảng nguồn trước khi đọc hết, giá trị nào có thể bị mất? Buffer riêng giải quyết điều gì?

### Bài 2 — Reserve không tạo phần tử

Một vector rỗng được `reserve(n)` rồi ghi `buffer[0]`. Vì sao vẫn không hợp lệ? Hai cách tạo đủ phần tử hoặc thêm dữ liệu phù hợp là gì?

### Bài 3 — Tính ổn định

Hai bản ghi cùng khóa, một ở trái và một ở phải. Vì sao lấy phải trước khi bằng nhau vẫn có thể sắp đúng giá trị nhưng vi phạm hợp đồng ổn định?

### Bài 4 — Reset toàn miền

Tại sao xóa toàn buffer cỡ `n` tại mỗi trong `O(n)` nút có thể tạo `O(n²)` công việc? Nếu merge ghi đủ đoạn cần dùng, cần reset những ô nào trước đó?

### Bài 5 — Nguồn đã sắp, đích chưa chắc

Trong phiên bản luân phiên nguồn–đích, vì sao không thể chỉ chép lệnh return sớm khi hai nửa nguồn đã nối đúng thứ tự? Hậu điều kiện ở đâu có thể bị vi phạm?

### Bài 6 — Chi phí thật của merge

Một bước gộp ghi `m` phần tử rồi chép `m` phần tử về. Cận là `O(m)` hay `O(m²)`? Nếu thay bằng chèn từng phần tử vào đầu một vector, cần xem thêm chi phí nào?

### Bài 7 — Đếm rồi gộp

Vì sao một thuật toán đếm cặp theo thời gian phải tính đóng góp chéo trước khi trộn mất ranh giới nguồn gốc? Nếu còn hoàn tác theo chỉ số hiện tại, thứ tự nào cần được bảo vệ?

## 18. Gợi ý tự đối chiếu

**Bài 1.** Giá trị `2` chưa dùng ở đầu trái có thể bị thay bằng `1`. Buffer giữ kết quả mới tách khỏi nguồn còn phải đọc, rồi mới chép sau khi an toàn.

**Bài 2.** Dung lượng không phải kích thước. Tạo `vector<Item> buffer(n)` hoặc `resize(n)` để ghi theo chỉ số; nếu thiết kế append, dùng `push_back` với hợp đồng chỉ số tương ứng.

**Bài 3.** Mọi bản ghi trái vốn đứng trước bản ghi phải trong đoạn gốc. Đảo hai bản ghi bằng khóa thay thứ tự tương đối dù dãy khóa vẫn không giảm.

**Bài 4.** Mỗi lần reset tốn `O(n)` độc lập độ dài nút, nhân số nút tuyến tính. Không cần reset phần đã được chứng minh sẽ ghi đầy đủ trước khi đọc trong merge hiện tại.

**Bài 5.** Kết quả được cam kết nằm ở đích, còn kiểm tra chỉ xác nhận nguồn đúng. Nếu đích vẫn cũ, cha sẽ đọc sai; cần chép hoặc một bất biến khác đủ mạnh.

**Bài 6.** Hai lượt nối tiếp cộng chi phí thành `O(m)`. Chèn đầu có thể phải dịch nhiều phần tử ở mỗi lần, làm bước gộp tăng tới bậc cao hơn tùy cách cài đặt.

**Bài 7.** Trước trộn, hai vùng xác định đúng các tập thời gian trái và phải; sau trộn chúng xen theo khóa phụ. Hoàn tác dùng chỉ số nguồn đã thêm phải diễn ra trước khi vị trí đó đổi danh tính, hoặc phải có cách giữ danh tính độc lập được chứng minh.

## 19. Danh sách tự kiểm tra trước khi nộp

1. Mỗi lời gọi trả kết quả theo thứ tự nào và nằm ở đâu?
2. Nguồn, đích và buffer có miền truy cập đủ và quy ước chỉ số thống nhất không?
3. Mọi ô buffer được đọc có được ghi đúng trong lần sử dụng hiện tại không?
4. Có nguồn chưa đọc nào bị ghi đè hoặc tham chiếu nào mất hiệu lực không?
5. Dấu bằng có đúng tính ổn định và luật đóng góp của bài không?
6. Nhánh return sớm có đáp ứng cả vị trí kết quả lẫn thông tin cần tính không?
7. Chi phí kết hợp có tính thao tác reset, dịch và sao chép thật không?
8. Bộ nhớ đỉnh có phân biệt với tổng lượng cấp phát qua mọi lời gọi không?
9. Bản lặp hoặc luân phiên có chuyển đủ phần dư và chọn đúng mảng kết quả cuối không?
10. Đã kiểm tra thứ tự, đa tập bản ghi, ổn định và các kích thước lẻ trên miền nhỏ chưa?

Bộ đệm hiệu quả không chỉ là một vùng nhớ thêm vào. Nó là một phần của hợp đồng đọc–ghi và vòng đời dữ liệu trong bước kết hợp. Khi hợp đồng rõ, bạn có thể tái sử dụng vùng lưu, giảm chép thừa và giữ đúng thứ tự mà không phá cơ sở chứng minh của chia để trị.