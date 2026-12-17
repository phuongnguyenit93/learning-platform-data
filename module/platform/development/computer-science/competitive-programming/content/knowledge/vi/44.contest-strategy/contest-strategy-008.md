# Quản lý thư viện cá nhân theo quy định kỳ thi

Thư viện cá nhân là tập hợp đoạn mã, mẫu chương trình và ghi chú do người thi chuẩn bị để giảm thao tác lặp lại. Trong lập trình thi đấu, thư viện tốt giúp chuyển từ ý tưởng sang lời giải nhanh hơn, nhưng chỉ có giá trị khi **được phép sử dụng, đúng với bài đang giải và đủ quen thuộc để kiểm soát**.

Một cấu trúc dữ liệu đã kiểm thử vẫn có thể gây Wrong Answer nếu dùng sai quy ước chỉ số. Một bộ mã rất hữu ích ở nhà có thể không được mang vào phòng thi. Vì vậy, quản lý thư viện là một phần của chiến thuật thi đấu, không chỉ là việc gom mã vào một thư mục.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Chuyển quy định của một kỳ thi thành danh sách kiểm tra cụ thể cho tài liệu và mã chuẩn bị trước.
- Tách kho học tập đầy đủ khỏi gói thư viện thực sự được mang đi thi.
- Viết hồ sơ sử dụng cho từng đoạn mã: chức năng, điều kiện áp dụng, giao diện, độ phức tạp và giới hạn số học.
- Chọn, kiểm thử và đóng băng một phiên bản nhỏ, dễ tra cứu.
- Tích hợp đoạn mã vào lời giải mà không bỏ qua chứng minh, phân tích tài nguyên và kiểm thử.
- Đọc phản hồi của hệ thống chấm để xác định lỗi nằm ở thuật toán, cách sử dụng hay phần cài đặt.

Bài học không giả định mọi kỳ thi có cùng quy chế. Những tình huống quy định bên dưới đều là ví dụ giả định, không phải mô tả quy định hiện hành của một hệ thống thi cụ thể.

## 2. Quy định là cổng kiểm tra đầu tiên

### 2.1. “Có sẵn trên máy” không có nghĩa là “được dùng”

Cần phân biệt ít nhất bốn quyền:

1. Được mang hoặc lưu tài liệu.
2. Được xem tài liệu trong giờ thi.
3. Được sao chép mã từ tài liệu vào bài nộp.
4. Được sử dụng công cụ, mạng hoặc dịch vụ để tạo hay tìm thêm mã.

Một quy định cho phép tài liệu giấy không tự động cho phép tệp mã điện tử. Việc máy thi có trình duyệt, trình soạn thảo hoặc kết nối mạng cũng không chứng minh người thi được dùng mọi chức năng của chúng.

Tương tự, giấy phép của một dự án mã nguồn mở và quy chế thi giải quyết hai vấn đề khác nhau. Giấy phép có thể cho phép tái sử dụng mã, nhưng ban tổ chức vẫn có thể cấm mã chuẩn bị trước. Ngược lại, được phép mang mã vào thi không xóa nghĩa vụ ghi nguồn hoặc các điều kiện giấy phép liên quan.

### 2.2. Lập phiếu tuân thủ cho đúng kỳ thi

Đọc quy chế chính thức và các thông báo bổ sung áp dụng cho đúng vòng thi. Ghi lại phiên bản hoặc ngày kiểm tra, thay vì dựa vào điều bạn nhớ từ năm trước.

| Hạng mục cần xác nhận | Câu hỏi thực tế |
|---|---|
| Tài liệu chuẩn bị trước | Có được dùng không? Chỉ tài liệu giấy hay cả tệp điện tử? |
| Giới hạn hình thức | Số trang, khổ giấy, cỡ chữ, số bản, cách đóng tập hoặc định dạng tệp có bị giới hạn không? |
| Nội dung | Được chứa mã nguồn, công thức, lời giải mẫu, chú thích hay chỉ một số loại nội dung? |
| Nguồn và quyền sử dụng | Có yêu cầu tự viết, đăng ký trước, ghi tác giả hoặc khai báo nguồn không? |
| Thời điểm nộp và sửa | Phải gửi tài liệu trước hạn nào? Sau khi duyệt có được thay đổi không? |
| Mã điện tử | Có được tải vào máy thi, mở tệp, sao chép hoặc dùng mẫu chương trình không? |
| Mạng và công cụ | Những trang, phần mềm, công cụ sinh mã hoặc AI nào được phép? Quyền ngoại tuyến có khác trực tuyến không? |
| Làm việc nhóm | Những thành viên nào được trao đổi và dùng chung tài liệu? Có cấm trao đổi ngoài đội không? |
| Môi trường | Ngôn ngữ, phiên bản trình biên dịch, thư viện chuẩn và giới hạn tài nguyên là gì? |

Với mỗi dòng, đánh dấu **đã xác nhận**, **không được phép** hoặc **chưa rõ**, kèm nguồn quy định. “Không thấy cấm” không nên được chuyển thành “chắc chắn được phép”.

Nếu một điểm còn mơ hồ, cần xin giải thích qua kênh chính thức trước kỳ thi. Trong lúc chưa có câu trả lời, chuẩn bị phương án không phụ thuộc vào tài liệu hoặc công cụ đó. Không tự suy diễn một ngoại lệ để tiếp tục dùng.

### 2.3. Ba tình huống giả định

- **Chỉ cho phép một tập tài liệu in đã duyệt:** chuẩn bị đúng tập giấy đó. Không mở kho mã trên máy cá nhân để thay thế bản in.
- **Cho phép một thư mục mã được nộp trước:** chỉ dùng phiên bản và thao tác mà quy chế cho phép. Không mặc nhiên đồng bộ thư mục với kho cá nhân trong giờ thi.
- **Cấm tài liệu và mã chuẩn bị trước:** dùng thư viện để luyện tập trước ngày thi, nhưng không mang vào hoặc truy cập trong giờ thi. Việc đã thuộc cách cài đặt không cho phép mở lại bản mã bị cấm.

Nếu vô tình gặp một tệp hoặc công cụ ngoài phạm vi cho phép, ngừng sử dụng và làm theo quy trình báo cáo của kỳ thi. Không tìm cách che giấu hoặc tận dụng quyền truy cập ngoài dự kiến.

## 3. Tách kho học tập khỏi gói mang đi thi

Kho học tập có thể rất lớn: nhiều cách cài đặt cùng một thuật toán, bài thử nghiệm, ghi chú lỗi và tài liệu tham khảo. Gói mang đi thi phải nhỏ hơn, có chủ đích và tuân thủ quy định riêng của sự kiện.

Một cấu trúc minh họa:

```text
personal-library/
  learning/                 # thử nghiệm, chưa dành để dùng trực tiếp
  tested/                   # các đoạn mã đã có hồ sơ và bộ kiểm thử
  contest-packs/
    event-A/
      index.txt             # chỉ mục của phiên bản được chọn
      snippets/             # chỉ có nếu kỳ thi cho phép mã điện tử
      notebook.pdf          # chỉ có nếu hình thức này được cho phép
```

Đây là mô hình tổ chức, không phải yêu cầu phải tạo đủ các loại tệp. Nếu chỉ được mang giấy, gói mang đi thi có thể chỉ là tập in. Nếu không được mang thư viện, không tạo một gói truy cập trong giờ thi.

### 3.1. Chọn theo khả năng sử dụng, không theo số lượng

Một đoạn mã nên được đưa vào gói thi khi:

- Bạn nhận ra được bài toán nào cần nó.
- Bạn giải thích được vì sao thuật toán đúng và vì sao độ phức tạp phù hợp.
- Bạn hiểu đầu vào, đầu ra, quy ước chỉ số và những trường hợp không hỗ trợ.
- Bạn có thể kiểm tra lại một ví dụ nhỏ mà không cần đoán.
- Chi phí tra cứu và tích hợp thấp hơn việc tự cài lại.

Không nên thêm một thuật toán chỉ vì nó trông nâng cao. Trong áp lực thời gian, mã lạ có thể làm chậm hơn: phải đọc giao diện, sửa kiểu dữ liệu, xử lý xung đột và chẩn đoán lỗi mà bạn chưa từng gặp.

Với phần cơ bản, một bản cài đặt quen thuộc thường tốt hơn nhiều biến thể gần giống nhau. Chỉ giữ các biến thể riêng khi khác biệt thật sự quan trọng, chẳng hạn đồ thị có hướng so với vô hướng, hoặc truy vấn tổng so với truy vấn giá trị nhỏ nhất.

### 3.2. Trạng thái kỹ thuật khác trạng thái tuân thủ

Có thể dùng hai nhãn độc lập:

| Nhãn | Ý nghĩa |
|---|---|
| Nháp / đã kiểm thử / sẵn sàng dùng | Mức độ tin cậy kỹ thuật của đoạn mã |
| Chưa xét / được phép cho sự kiện X / không được phép cho sự kiện X | Khả năng sử dụng trong một kỳ thi cụ thể |

“Đã kiểm thử” không đồng nghĩa “được phép mang vào”. “Được phép mang vào” cũng không đồng nghĩa “đã đúng”.

Không dùng một nhãn chung như `approved` cho mọi sự kiện. Sự phê duyệt hoặc xác nhận, nếu có, phải gắn với đúng kỳ thi, đúng phiên bản và đúng hình thức tài liệu.

## 4. Mỗi đoạn mã cần một hợp đồng sử dụng

Tên tệp `fenwick.cpp` chưa đủ để sử dụng an toàn. Người đọc cần biết cây lưu gì, chỉ số bắt đầu từ đâu và truy vấn trả về đoạn nào.

Một hồ sơ gọn có thể gồm:

```text
Tên: Fenwick cho tổng
Chức năng: cộng delta vào một vị trí, lấy tổng đoạn
Chỉ số bên ngoài: 0-based
Đoạn truy vấn: [l, r), gồm l và không gồm r
Khởi tạo: n phần tử bằng 0
Điều kiện: n >= 1; chỉ số hợp lệ; không tràn long long
Chi phí: tạo O(n), cập nhật O(log n), truy vấn O(log n)
Bộ nhớ: O(n)
Phụ thuộc: vector, cassert; C++17
Không hỗ trợ trực tiếp: gán giá trị, cập nhật cả đoạn, truy vấn min
Kiểm thử: n=1, biên, delta âm, cập nhật lặp, so với mảng ngây thơ
```

### 4.1. Những chi tiết nên ghi rõ

- **Kiểu dữ liệu:** trọng số, tổng và tích dùng kiểu nào? Giá trị đặc biệt biểu diễn vô cực là gì?
- **Điều kiện áp dụng:** có cần trọng số không âm, dữ liệu đã sắp xếp hoặc phép toán có nghịch đảo không?
- **Quy ước:** đỉnh từ 0 hay 1, đoạn đóng hay nửa mở, cạnh song song có được chấp nhận không?
- **Tác dụng phụ:** hàm có sắp xếp lại mảng, xóa đồ thị hoặc thay đổi dữ liệu đầu vào không?
- **Vòng đời:** gọi nhiều bộ test có cần khởi tạo lại trạng thái không?
- **Phụ thuộc:** phải có những cấu trúc, hàm hoặc tiêu đề nào trước nó?
- **Tài nguyên:** độ phức tạp tính cả bước khởi tạo; bộ nhớ tính cả bảng phụ, ngăn xếp đệ quy và dữ liệu bài toán.

Đặc biệt, “chạy nhanh” không phải một hợp đồng. Hãy ghi rõ chi phí theo các tham số như `n`, `m`, số truy vấn và kích thước miền giá trị.

### 4.2. Ví dụ đoạn mã có giao diện rõ ràng

Đoạn sau dùng C++17, chỉ số ngoài từ 0, tổng đoạn dạng `[l, r)`. Điều kiện sử dụng là `n >= 1`, kích thước phù hợp với kiểu `int`, các phép tính chỉ số không tràn và mọi tổng trung gian nằm trong miền của `long long`.

```cpp
#include <cassert>
#include <vector>

class FenwickSum {
    int n_;
    std::vector<long long> bit_;

public:
    explicit FenwickSum(int n) : n_(n), bit_(n + 1, 0) {
        // Hợp đồng: bên gọi truyền n hợp lệ trước khi khởi tạo.
        assert(n >= 1);
    }

    void add(int pos, long long delta) {
        assert(0 <= pos && pos < n_);
        for (int i = pos + 1; i <= n_; i += i & -i) {
            bit_[i] += delta;
        }
    }

    long long prefix_sum(int r) const {
        assert(0 <= r && r <= n_);
        long long result = 0;
        for (int i = r; i > 0; i -= i & -i) {
            result += bit_[i];
        }
        return result;  // tổng [0, r)
    }

    long long range_sum(int l, int r) const {
        assert(0 <= l && l <= r && r <= n_);
        return prefix_sum(r) - prefix_sum(l);
    }
};
```

Ví dụ sử dụng:

```cpp
FenwickSum fw(5);
fw.add(0, 4);
fw.add(2, -2);
fw.add(4, 7);

// Mảng hiện tại: [4, 0, -2, 0, 7]
assert(fw.prefix_sum(0) == 0);
assert(fw.prefix_sum(3) == 2);
assert(fw.range_sum(1, 5) == 5);
assert(fw.range_sum(0, 5) == 9);
assert(fw.range_sum(2, 2) == 0);
```

Mỗi ô `bit_[i]` lưu tổng một đoạn kết thúc tại chỉ số nội bộ `i`, có độ dài bằng bit 1 thấp nhất của `i`. Khi lấy tổng tiền tố, vòng lặp ghép các đoạn không giao nhau. Đây là lý do truy vấn tổng đoạn lấy được bằng hiệu hai tổng tiền tố.

Các điểm cần hiểu trước khi chép:

- `add(pos, delta)` là **cộng thêm**, không phải gán. Muốn đổi giá trị hiện tại từ 8 thành 3 thì cần cộng `-5`, đồng thời phải biết giá trị cũ.
- Dữ liệu âm vẫn dùng được cho tổng. Điều này không có nghĩa mọi thao tác mở rộng của Fenwick đều hoạt động với số âm.
- Các `assert` hỗ trợ phát hiện lỗi khi kiểm thử, nhưng có thể bị vô hiệu hóa khi biên dịch. Chúng không thay thế việc bảo đảm tiền điều kiện.
- Với `n <= 200000`, khởi tạo bằng 0, tối đa `200000` lần cộng và `|delta| <= 10^9`, tổng trị tuyệt đối của các lần cộng không vượt `2 × 10^14`. Đây là một cách chặn an toàn cho tổng trong ví dụ giới hạn này, không phải giới hạn chung cho mọi đề.
- Nếu đổi sang một kiểu dữ liệu hoặc chức năng khác, phải xét lại hợp đồng và kiểm thử; không coi đó chỉ là thao tác đổi tên.

## 5. Kiểm thử trước khi đóng gói

Mục tiêu không phải chứng minh mọi chương trình bằng chạy thử, mà là loại bỏ những lỗi cài đặt có thể phát hiện trước cuộc thi. Chứng minh thuật toán và kiểm thử bổ sung cho nhau.

### 5.1. Các lớp kiểm thử

**Lớp 1: Kiểm tra độc lập.** Đoạn mã phải biên dịch cùng đúng các phụ thuộc đã ghi, không vô tình dựa vào một macro hoặc biến toàn cục từ tệp khác.

**Lớp 2: Ca biên có đáp án biết trước.** Chọn theo hợp đồng, không chỉ dùng ví dụ “đẹp”.

| Ca thử Fenwick | Thao tác | Kết quả mong đợi |
|---|---|---|
| Kích thước nhỏ nhất | `n=1`, chưa cập nhật | Tổng `[0,1)` bằng 0 |
| Phần tử đầu | `n=1`, cộng 6 vào vị trí 0 | Tổng `[0,1)` bằng 6 |
| Cập nhật lặp | Tiếp tục cộng -8 vào vị trí 0 | Tổng `[0,1)` bằng -2 |
| Đoạn rỗng | Với mọi `l` hợp lệ, hỏi `[l,l)` | 0 |
| Hai biên | Cộng ở vị trí 0 và `n-1` | Truy vấn cả mảng chứa cả hai |
| Bộ dữ liệu mới | Tạo một đối tượng mới cùng kích thước | Không giữ dữ liệu đối tượng cũ |

**Lớp 3: So sánh với cách đơn giản.** Với mảng nhỏ, giữ thêm một mảng thông thường. Sau mỗi cập nhật ngẫu nhiên hợp lệ, so sánh tổng của mọi đoạn hoặc nhiều đoạn ngẫu nhiên giữa hai cách. Lưu hạt giống sinh ngẫu nhiên khi có lỗi để tái hiện đúng ca đó.

**Lớp 4: Kiểm tra giới hạn.** Dùng kích thước lớn và mẫu thao tác bất lợi để đo thời gian, bộ nhớ, nguy cơ tràn số hoặc tràn ngăn xếp. Mã chạy nhanh trên mảng 10 phần tử chưa nói được điều gì về giới hạn đề.

**Lớp 5: Kiểm tra tích hợp.** Ghép các đoạn thường đi cùng nhau vào một chương trình, kiểm tra trùng tên, macro, kiểu dữ liệu, nhiều bộ test và luồng nhập xuất.

Việc chuẩn bị công cụ kiểm thử trước kỳ thi và việc sử dụng chúng trong giờ thi là hai vấn đề khác nhau. Trong giờ thi, chỉ dùng công cụ và tài nguyên đã được quy chế cho phép.

### 5.2. Kiểm thử cùng môi trường dự kiến

Phiên bản trình biên dịch, chuẩn ngôn ngữ và các tùy chọn có thể làm lộ lỗi vốn bị che ở máy cá nhân. Chuẩn bị với môi trường gần môi trường thi nhất có thể xác nhận được.

Không dựa vào tiêu đề riêng của một trình biên dịch nếu môi trường đích không bảo đảm hỗ trợ. Không dùng phần mở rộng ngôn ngữ chỉ vì nó từng chạy được ở một hệ thống chấm khác.

Nếu môi trường thi chưa được công bố rõ, ghi lại giả định và chuẩn bị phương án có tính tương thích cao hơn. Đừng biến một giả định thành sự bảo đảm trong chỉ mục.

## 6. Đóng băng phiên bản và thiết kế cách tra cứu

### 6.1. Một phiên bản có thể nhận diện được

Trước thời hạn mà quy chế yêu cầu, chốt gói mang đi thi:

1. Chọn đúng các đoạn mã và ghi chú cần thiết.
2. Chạy lại bộ kiểm thử cho phiên bản đã chọn.
3. Tạo chỉ mục và kiểm tra các trang hoặc tệp đích.
4. Kiểm tra điều kiện nguồn, giới hạn tài liệu và hình thức đăng ký.
5. Gắn mã phiên bản hoặc dấu thời gian; có thể dùng mã kiểm tra nội dung để đối chiếu tệp điện tử.
6. Kiểm tra bản thực tế sẽ dùng: mở tệp cuối cùng hoặc đọc bản in, không chỉ xem bản soạn thảo.

Nếu có bước duyệt tài liệu, chỉ dùng đúng bản đã được chấp nhận và chỉ sửa theo quyền mà ban tổ chức cho phép. Không ghi thêm sau khi duyệt nếu điều đó bị cấm.

Một sửa đổi nhỏ vẫn có thể làm sai thư viện. Nếu còn được phép sửa, hãy kiểm thử lại phần bị ảnh hưởng, cập nhật phiên bản và kiểm tra lại toàn bộ gói. Không để bản trên máy, bản in và bản đã đăng ký âm thầm khác nhau.

### 6.2. Chỉ mục cần giúp tìm đúng biến thể

Một chỉ mục hữu ích có thể như sau:

| Mục | Từ khóa nhận diện | Quy ước nổi bật |
|---|---|---|
| Fenwick tổng | Cộng một điểm, tổng đoạn | 0-based, `[l,r)`, `long long` |
| DSU | Gộp tập, kiểm tra liên thông | Khởi tạo lại cho từng test |
| BFS | Đường đi ít cạnh | Đồ thị không trọng số |
| Lũy thừa mô-đun | Số mũ không âm | Kiểm tra tràn ở phép nhân |

Nếu bản giấy có số trang, chỉ mục phải trỏ đúng trang của bản in cuối. Nếu tài liệu được phép tra cứu điện tử, tên tệp và tên hàm nên thống nhất. Không phụ thuộc vào một trang web hoặc đường dẫn mạng khi quyền truy cập chưa được xác nhận.

Nên giữ chú thích ngắn nhưng có ý nghĩa như `[l,r)`, “cạnh có hướng” hoặc “không hỗ trợ trọng số âm”. Không xóa toàn bộ chú thích chỉ để tăng mật độ mã.

### 6.3. Diễn tập trong đúng điều kiện

Làm một buổi thi thử với đúng gói đã chốt:

- Chỉ dùng hình thức tài liệu dự kiến được phép.
- Tính cả thời gian tìm, chép và điều chỉnh đoạn mã.
- Chạy thử với cùng cách nhập xuất và số bộ test.
- Ghi lại chỗ tra cứu chậm, giao diện dễ hiểu sai và thành phần chưa từng dùng.

Nếu mất quá nhiều thời gian để tìm một hàm, đó là lỗi thiết kế gói thư viện. Nếu tìm được nhưng không biết khi nào dùng, đó là lỗ hổng hiểu thuật toán. Hai vấn đề cần hai cách sửa khác nhau.

## 7. Quy trình sử dụng trong giờ thi

Khi gặp một bài có vẻ cần thư viện, đi theo thứ tự sau.

### Bước 1: Chốt bài toán con và ràng buộc

Nêu rõ cần xử lý thao tác gì, có bao nhiêu phần tử, truy vấn và bộ test. Ví dụ: cập nhật cộng tại một vị trí, truy vấn tổng đoạn, `n,q <= 200000`.

Không chọn cấu trúc dữ liệu vì nhận ra vài từ khóa. Nếu đề yêu cầu cập nhật cả đoạn, đoạn Fenwick cộng một điểm ở trên chưa trực tiếp đáp ứng hợp đồng.

### Bước 2: Kiểm tra quyền sử dụng

Mở hoặc chép tài liệu chỉ bằng cách được quy chế cho phép. Không tự tải phiên bản mới, truy cập kho trực tuyến hoặc dùng công cụ tạo mã ngoài phạm vi được phép.

### Bước 3: Đối chiếu hợp đồng

Kiểm tra chỉ số, dạng đoạn, dấu của dữ liệu, số học, khởi tạo và các phụ thuộc. Với đề dùng đoạn đóng 1-based `[L,R]`, giao diện 0-based nửa mở nhận `range_sum(L-1, R)`, không phải `range_sum(L-1, R-1)`.

Với cập nhật tại vị trí 1-based `P`, gọi `add(P-1, delta)`. Ghi phép chuyển đổi tại nơi đọc dữ liệu để tránh chuyển hai lần.

### Bước 4: Tính chi phí cho toàn lời giải

Fenwick cần `O(n)` để cấp phát và điền 0. Nếu nạp mảng ban đầu bằng cách gọi `add` cho từng phần tử, riêng phần nạp là `O(n log n)`. Với `q` truy vấn, tổng thời gian theo cách nạp này là `O((n+q) log n)`, bộ nhớ là `O(n)`.

Không chỉ tính chi phí của một lời gọi. Xét cả số bộ test, mảng phụ và dữ liệu đầu vào đang giữ trong bộ nhớ.

### Bước 5: Chép tối thiểu, sửa có kiểm soát

Chỉ lấy phần cần dùng và phụ thuộc của nó. Đừng chép cả kho mã để rồi phải xử lý hàng loạt tên trùng.

Giữ giao diện đã quen thuộc nếu có thể. Nếu phải sửa một thuật toán hoặc quy ước, coi phần sửa như mã mới cần kiểm tra. Tránh vừa đổi kiểu, đổi chỉ số, đổi tên và thêm tính năng cùng lúc.

### Bước 6: Tự tạo ca kiểm thử trước khi nộp

Tối thiểu cần có:

- Ca nhỏ nhất hợp lệ.
- Ca chạm phần tử hoặc đỉnh đầu và cuối.
- Ca mà phép toán xuất hiện nhiều lần.
- Ca làm lộ việc chưa xóa trạng thái giữa các bộ test.
- Ca kiểm tra giá trị lớn và dấu âm nếu được phép.
- Một ví dụ tự tính bằng tay.

Nếu mẫu của đề qua nhưng ca tự tạo sai, đừng nộp thêm chỉ để “xem hệ thống nói gì”. Trước hết tái hiện lỗi cục bộ bằng công cụ được phép.

## 8. Đọc kết quả chấm mà không đổ lỗi nhầm

| Phản hồi | Những nơi cần kiểm tra liên quan thư viện |
|---|---|
| Compilation Error | Thiếu tiêu đề, chuẩn ngôn ngữ, hàm chưa khai báo, xung đột tên hoặc macro |
| Wrong Answer | Sai biến thể thuật toán, sai chỉ số, sai dạng đoạn, cộng nhầm thành gán, tràn số, chưa khởi tạo lại |
| Time Limit Exceeded | Độ phức tạp không phù hợp, chi phí khởi tạo lặp, thao tác bị gọi quá nhiều, nhập xuất quá chậm |
| Memory Limit Exceeded | Chép dư cấu trúc lớn, nhiều bản sao, cấp phát theo giới hạn không cần thiết, không giải phóng theo vòng đời |
| Runtime Error | Truy cập ngoài mảng, dùng đối tượng sai vòng đời, chia cho 0, ngăn xếp đệ quy quá sâu |

Tên phản hồi và thông tin chi tiết có thể khác giữa các hệ thống chấm. Chúng là dấu hiệu để điều tra, không phải kết luận duy nhất về nguyên nhân.

Một cách khoanh vùng hiệu quả:

1. Tái hiện bằng ca nhỏ có đáp án rõ.
2. Kiểm tra đầu vào đã chuyển đúng vào giao diện thư viện chưa.
3. So kết quả riêng của cấu trúc dữ liệu với cách tính đơn giản.
4. Nếu thư viện đúng trên ca đó, kiểm tra phần mô hình hóa bài toán và logic bao quanh.
5. Nếu phát hiện lỗi thư viện, sửa tối thiểu rồi chạy lại các ca liên quan, theo đúng quyền sửa mã trong cuộc thi.

Không mặc định rằng “đoạn này đã Accepted trước đây nên không thể sai”. Lần trước có thể dùng quy ước, miền dữ liệu hoặc ngữ cảnh khác.

## 9. Sau cuộc thi: biến lỗi thành tài sản dùng lại

Sau khi quy chế cho phép xem lại và chia sẻ, đưa ca lỗi đã rút gọn vào bộ kiểm thử của kho học tập. Phân loại nguyên nhân:

- **Lỗi thuật toán:** phương pháp không đúng cho điều kiện bài.
- **Lỗi cài đặt:** đoạn mã không thực hiện đúng hợp đồng.
- **Lỗi tích hợp:** chuyển chỉ số, kiểu hoặc vòng đời sai.
- **Lỗi tài liệu:** hợp đồng thiếu một điều kiện quan trọng.
- **Lỗi tra cứu:** có đúng đoạn cần dùng nhưng không tìm được kịp.

Sửa cả nơi gây lỗi. Nếu thiếu ghi chú khiến cả đội hiểu sai, chỉ sửa mã mà không sửa hồ sơ sẽ giữ nguyên nguy cơ tái diễn.

Giữ được phiên bản đã dùng để đối chiếu, nhưng không đánh dấu phiên bản cũ là bản khuyến nghị nếu đã biết lỗi. Việc công khai mã, lời giải hoặc dữ liệu sau thi vẫn phải tuân theo thời điểm và giới hạn chia sẻ của kỳ thi.

## 10. Bài tập tự kiểm tra

### Tình huống

Một kỳ thi giả định chỉ cho mang một tập tài liệu giấy đã đăng ký; không cho truy cập kho mã trực tuyến hoặc dùng tệp mã cá nhân. Trong tập giấy đã được chấp nhận có đoạn Fenwick ở mục 4.

Bài thi yêu cầu:

- Mảng `n` phần tử ban đầu bằng 0, `1 <= n <= 200000`.
- Có tối đa `200000` thao tác.
- Cập nhật: cộng `delta` vào phần tử thứ `P`, đánh số từ 1, với `|delta| <= 10^9`.
- Truy vấn: lấy tổng đoạn đóng `[L,R]`, cũng đánh số từ 1.
- Mọi chỉ số đầu vào đều hợp lệ.

Hãy trả lời:

1. Có được mở kho cá nhân để sao chép đoạn mã nhanh hơn không?
2. Cập nhật và truy vấn được chuyển sang giao diện Fenwick thế nào?
3. `long long` có đủ cho các tổng trong tình huống này không? Nêu chặn cụ thể.
4. Độ phức tạp tổng là gì nếu không có mảng ban đầu cần nạp?
5. Với `n=5`, thực hiện cập nhật `(1,+4)`, `(3,-2)`, `(5,+7)`, kết quả truy vấn `[2,5]` và `[1,5]` là gì?
6. Nếu tìm thấy một bản sửa mới trên mạng trong giờ thi thì xử lý ra sao?

### Tự đối chiếu

1. Không. Tình huống chỉ cho tập giấy đã đăng ký; quyền dùng nội dung bản giấy không mở rộng sang truy cập kho mã.
2. Gọi `add(P-1, delta)` và `range_sum(L-1, R)`.
3. Đủ. Tổng trị tuyệt đối của tối đa `200000` lần cộng không quá `2 × 10^14`, thấp hơn giới hạn của số nguyên có dấu 64-bit. Các ô Fenwick và tổng tiền tố đều được chặn bởi tổng trị tuyệt đối này.
4. `O(n + q log n)` thời gian, `O(n)` bộ nhớ. Khởi tạo đối tượng vẫn tốn `O(n)`, dù mảng bắt đầu bằng 0.
5. Mảng là `[4,0,-2,0,7]`; hai kết quả lần lượt là 5 và 9.
6. Không truy cập hoặc sử dụng bản đó. Nếu nghi ngờ bản giấy có lỗi, kiểm tra và xử lý bằng những thao tác quy chế cho phép; không lấy nhu cầu sửa lỗi làm lý do vượt quy định.

## 11. Checklist trước khi thi

- [ ] Đã kiểm tra quy chế của đúng kỳ thi và vòng thi.
- [ ] Mọi điểm chưa rõ về tài liệu, mã chuẩn bị trước và công cụ đã được xử lý thận trọng.
- [ ] Gói mang đi thi chỉ chứa nội dung, hình thức và phiên bản được phép.
- [ ] Mỗi đoạn mã có hợp đồng và phụ thuộc rõ ràng.
- [ ] Đã kiểm thử ca biên, so sánh với cách đơn giản và kiểm tra tích hợp.
- [ ] Đã kiểm tra số học, thời gian và bộ nhớ theo giới hạn sử dụng.
- [ ] Bản in hoặc tệp cuối cùng khớp với phiên bản đã kiểm tra và đăng ký khi được yêu cầu.
- [ ] Chỉ mục giúp tìm nhanh đúng biến thể.
- [ ] Đã diễn tập sử dụng trong điều kiện tương tự kỳ thi.
- [ ] Có phương án tự cài đặt khi thư viện không được phép dùng hoặc không phù hợp.

Nguyên tắc kết thúc: **mang ít thứ hơn nhưng hiểu rõ hơn, kiểm thử kỹ hơn và tuân thủ chính xác hơn**. Thư viện hỗ trợ tốc độ cài đặt; trách nhiệm chọn thuật toán, chứng minh, kiểm tra ràng buộc và tuân thủ quy chế vẫn thuộc về người thi.
