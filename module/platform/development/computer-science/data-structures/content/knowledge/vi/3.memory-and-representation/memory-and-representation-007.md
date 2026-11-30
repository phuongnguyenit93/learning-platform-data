# Quyền sở hữu, vòng đời và giải phóng tài nguyên

Khi xây dựng một cấu trúc dữ liệu, ta không chỉ quyết định **các phần tử nằm ở đâu** và **truy cập chúng thế nào**. Ta còn phải trả lời: **Ai chịu trách nhiệm quản lý chúng? Khi nào chúng còn hợp lệ? Khi không còn cần nữa, ai giải phóng bộ nhớ và các tài nguyên liên quan?** Những câu hỏi này quyết định mức độ an toàn, hiệu năng và tính dễ bảo trì của chương trình.

Đây là bài thuộc chương **Bộ nhớ và biểu diễn** của học phần **COMPUTER_SCIENCE_DATA_STRUCTURES**. Học phần xây dựng nền tảng qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; đồng thời học bất biến, thao tác và độ phức tạp về thời gian, bộ nhớ để chọn cấu trúc phù hợp. Bài này tập trung vào quan hệ giữa **quyền sở hữu (ownership)**, **vòng đời (lifetime)** và **giải phóng tài nguyên (resource release)** khi biểu diễn và thao tác trên các cấu trúc đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **đối tượng**, **tham chiếu/con trỏ**, **tài nguyên**, **quyền sở hữu** và **vòng đời**.
2. Giải thích khi nào một tham chiếu còn hợp lệ, khi nào xuất hiện *dangling reference*, *use-after-free*, *double free* hoặc rò rỉ tài nguyên.
3. So sánh cách quản lý vòng đời trong C, C++ (RAII), Rust (ownership/borrowing) và Python (quản lý bộ nhớ tự động).
4. Xác định ai sở hữu vùng nhớ của mảng động, các nút trong danh sách liên kết, cây, đồ thị và dữ liệu lưu trong stack/queue.
5. Phân tích chi phí sao chép, di chuyển, hủy phần tử và giải phóng cấu trúc dữ liệu.
6. Thiết kế giao diện sử dụng tài nguyên an toàn ngay cả khi thao tác thất bại giữa chừng.

## 2. Bốn khái niệm cần tách bạch

### 2.1. Đối tượng và vùng lưu trữ

**Đối tượng (object)** là một thực thể dữ liệu của chương trình. Đối tượng có thể nằm trong vùng nhớ của một biến cục bộ, trong vùng cấp phát động, hoặc là phần tử của một cấu trúc dữ liệu khác. **Vùng lưu trữ (storage)** là chỗ chứa những byte cần thiết để biểu diễn đối tượng. Vòng đời đối tượng không phải lúc nào cũng trùng hoàn toàn với thời gian tồn tại của vùng lưu trữ: trong C++, một vùng nhớ có thể được cấp phát trước khi đối tượng được tạo và được giữ lại sau khi đối tượng bị hủy.

Trong cách nói thông dụng, **stack memory** thường chứa các khung lời gọi hàm và nhiều biến cục bộ; **heap memory** thường là vùng dùng cho cấp phát động. Cách tổ chức chính xác phụ thuộc ngôn ngữ, trình biên dịch và môi trường chạy. Đặc biệt, **heap trong quản lý bộ nhớ** không phải **heap nhị phân** dùng làm cấu trúc dữ liệu ưu tiên; chúng chỉ trùng tên.

### 2.2. Tài nguyên

**Tài nguyên (resource)** không giới hạn ở bộ nhớ. Một đối tượng có thể quản lý một tệp đang mở, kết nối mạng, kết nối cơ sở dữ liệu, khóa đồng bộ, vùng nhớ GPU hoặc một bộ đệm. Ngay cả khi bộ thu gom rác tự giải phóng bộ nhớ đối tượng, tài nguyên bên ngoài có thể vẫn cần được **đóng/trả lại đúng thời điểm**.

### 2.3. Quyền sở hữu

**Quyền sở hữu** là quy ước chỉ ra thành phần nào chịu trách nhiệm cuối cùng cho vòng đời của đối tượng hoặc tài nguyên. Các mô hình thường gặp:

| Mô hình | Ý nghĩa | Cách giải phóng thường gặp |
|---|---|---|
| Sở hữu độc quyền (*unique ownership*) | Một chủ sở hữu chịu trách nhiệm quản lý | Khi chủ sở hữu hết vòng đời hoặc được yêu cầu giải phóng |
| Sở hữu chia sẻ (*shared ownership*) | Nhiều chủ cùng kéo dài vòng đời đối tượng | Khi không còn chủ sở hữu hợp lệ, theo quy tắc quản lý chia sẻ |
| Mượn/tham chiếu không sở hữu (*borrow/non-owning reference*) | Được quyền truy cập đối tượng trong giới hạn nhất định | Không tự giải phóng đối tượng được tham chiếu |
| Quản lý bởi môi trường chạy (*managed memory*) | Runtime theo dõi đối tượng còn có thể sử dụng | Thu hồi tự động theo cơ chế runtime; tài nguyên ngoài vẫn cần quản lý riêng |

“Ai có con trỏ” **không đồng nghĩa** “ai sở hữu”. Nhiều biến có thể cùng trỏ đến một đối tượng nhưng chỉ một biến có trách nhiệm gọi hàm giải phóng; hoặc nhiều biến cùng tham gia sở hữu theo một giao thức cụ thể.

### 2.4. Vòng đời và phạm vi

**Vòng đời (lifetime)** là khoảng thời gian đối tượng tồn tại hợp lệ theo quy tắc của ngôn ngữ và cơ chế quản lý. **Phạm vi (scope)** là vùng mã nơi một tên có thể được tham chiếu. Hai khái niệm liên quan nhưng không giống nhau:

- Một tên cục bộ có thể hết phạm vi nhưng đối tượng vẫn sống vì đã chuyển quyền sở hữu hoặc có đối tượng khác giữ tham chiếu sở hữu.
- Một biến con trỏ có thể vẫn còn trong phạm vi nhưng đối tượng mà nó trỏ tới đã bị giải phóng; dùng con trỏ khi đó không hợp lệ.
- Một đối tượng có thể sống hết chương trình, hoặc chỉ sống trong một khối lệnh, tùy cơ chế lưu trữ và sở hữu.

## 3. Vòng đời của tài nguyên: cấp phát, sử dụng và kết thúc

Hãy xem vòng đời lý tưởng của một vùng nhớ cấp phát động hoặc một tài nguyên khác:

```mermaid
flowchart LR
    A["Chưa được cấp phát"] -->|Cấp phát / mở / tạo| B["Đang được sở hữu"]
    B -->|Truy cập hợp lệ| B
    B -->|Chuyển quyền sở hữu| C["Chủ sở hữu mới"]
    C -->|Truy cập hợp lệ| C
    B -->|Giải phóng / đóng / hủy| D["Đã kết thúc vòng đời"]
    C -->|Giải phóng / đóng / hủy| D
```

Trên các nhánh hợp lệ, chương trình phải duy trì ba bất biến quan trọng:

1. **Không truy cập ngoài vòng đời:** chỉ đọc hoặc ghi qua một tham chiếu nếu đối tượng vẫn còn hợp lệ và thao tác đó được cho phép.
2. **Giải phóng đúng trách nhiệm:** tài nguyên được trả lại theo giao thức của nó, thường **đúng một lần** đối với tài nguyên sở hữu độc quyền.
3. **Không làm mất khả năng giải phóng:** mọi tài nguyên còn đang sở hữu phải có một đường xử lý rõ ràng để giải phóng, kể cả khi có lỗi xảy ra.

Các lỗi điển hình:

| Lỗi | Điều gì xảy ra? | Hậu quả có thể có |
|---|---|---|
| *Memory/resource leak* | Mất đường giải phóng khi tài nguyên vẫn được giữ | Bộ nhớ, handle hoặc kết nối tăng theo thời gian |
| *Use-after-free* | Truy cập đối tượng sau khi đã giải phóng | Hành vi không xác định trong C/C++; lỗi nghiêm trọng về an toàn bộ nhớ |
| *Double free* | Giải phóng cùng vùng nhớ sai quy tắc nhiều lần | Hành vi không xác định, có thể hỏng bộ cấp phát |
| *Dangling pointer/reference* | Tham chiếu còn tồn tại nhưng đối tượng đích đã hết vòng đời | Dễ dẫn đến truy cập không hợp lệ |
| *Premature release* | Đóng/giải phóng tài nguyên khi vẫn còn người dùng hợp lệ | Các thao tác tiếp theo thất bại hoặc mất an toàn |
| *Retention leak* | Đối tượng không còn cần về mặt nghiệp vụ nhưng vẫn được tham chiếu | Runtime không thể thu hồi, dù không có con trỏ bị mất |

**Rò rỉ tài nguyên** và **tham chiếu treo** là hai hướng lỗi khác nhau: một bên *không giải phóng khi nên giải phóng*, bên kia *vẫn truy cập sau khi đã giải phóng*. Một thiết kế an toàn phải tránh cả hai.

## 4. Quản lý thủ công trong C: ai cấp phát thì phải biết ai giải phóng

Trong C, chương trình có thể yêu cầu vùng nhớ động bằng `malloc`/`calloc` và trả lại bằng `free`. Các hàm này **không tự bảo vệ** bạn trước việc sử dụng con trỏ sau giải phóng, gọi `free` sai đối tượng hoặc quên giải phóng.

```c
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    size_t count = 4;
    int *values = malloc(count * sizeof *values);
    if (values == NULL) {
        return 1;  // Cấp phát thất bại.
    }

    for (size_t i = 0; i < count; ++i) {
        values[i] = (int)(i * 10);
    }

    printf("%d\n", values[2]);  // 20: còn hợp lệ.

    free(values);
    values = NULL;               // Tránh dùng lại qua biến này.
    return 0;
}
```

Ở đây, biến `values` giữ địa chỉ vùng nhớ được cấp phát. Chương trình chịu trách nhiệm **không làm mất địa chỉ sở hữu** trước khi `free` và **không truy cập vùng nhớ** sau `free`. Việc đặt `values = NULL` giúp tránh nhầm lẫn với **chính biến này**, nhưng **không làm vô hiệu** những bản sao của con trỏ đã được truyền cho nơi khác.

Ví dụ sai:

```c
int *alias = values;  // alias và values cùng chỉ đến một vùng nhớ.
free(values);
/* KHÔNG ĐƯỢC: *alias = 42;  // alias đang treo. */
/* KHÔNG ĐƯỢC: free(alias);   // giải phóng lần hai. */
```

Đoạn trên chỉ minh họa lỗi con trỏ; nó không phải một đoạn chương trình độc lập để chạy sau ví dụ trước. Trong C, **giao thức sở hữu thường do người viết API quy định và người gọi phải tuân thủ**. Ví dụ, cần trả lời khi nhận một con trỏ: “Hàm này chỉ đọc tạm thời, giữ lại con trỏ, hay nhận trách nhiệm gọi `free`?”. Một giao diện không diễn đạt rõ quy tắc này sẽ dễ gây lỗi.

Ngoài ra, kích thước cần cấp phát có thể vượt giới hạn của `size_t` khi tính `count * sizeof *values`; với dữ liệu đầu vào không đáng tin cậy phải kiểm tra tràn số trước khi nhân. Khi có nhiều tài nguyên được cấp phát theo thứ tự, mọi đường thoát do lỗi cũng phải giải phóng các tài nguyên đã cấp phát thành công.

## 5. C++: gắn tài nguyên vào vòng đời đối tượng bằng RAII

**RAII (Resource Acquisition Is Initialization)** là cách gắn quyền sở hữu tài nguyên vào một đối tượng. Khi đối tượng sở hữu kết thúc vòng đời, **destructor** của nó giải phóng tài nguyên. Trong mã C++ thông dụng, nên dùng `std::vector`, `std::unique_ptr`, `std::shared_ptr` hoặc kiểu quản lý tài nguyên phù hợp thay vì quản lý `new`/`delete` rải rác.

Ví dụ: một cây nhị phân có mỗi nút **sở hữu độc quyền** các nút con:

```cpp
#include <iostream>
#include <memory>
#include <utility>

struct Node {
    int value;
    std::unique_ptr<Node> left;
    std::unique_ptr<Node> right;

    explicit Node(int v) : value(v) {}
};

int main() {
    auto root = std::make_unique<Node>(10);
    root->left = std::make_unique<Node>(5);
    root->right = std::make_unique<Node>(15);

    std::cout << root->left->value << '\n';  // 5
    // Hết phạm vi: root bị hủy, sở hữu con được giải phóng đệ quy.
}
```

Vì `root` chứa hai `unique_ptr`, các nút con tự được hủy khi nút cha bị hủy. Với cây có chiều cao cực lớn, việc hủy theo chuỗi destructor đệ quy có thể dùng nhiều **call stack**; có trường hợp nên hủy theo vòng lặp để hạn chế độ sâu ngăn xếp.

**Di chuyển quyền sở hữu (move):** `std::unique_ptr` không cho sao chép để tạo hai chủ sở hữu độc quyền cùng lúc. Ta chuyển quyền sở hữu bằng `std::move`:

```cpp
auto first = std::make_unique<Node>(7);
auto second = std::move(first);
// Sau move này, first rỗng; second sở hữu Node(7).
```

Việc `std::move` tự nó là một phép chuyển kiểu cho phép thao tác move; **move constructor/move assignment thực tế** của kiểu dữ liệu mới quyết định việc chuyển tài nguyên. Với `unique_ptr`, chuyển quyền sở hữu không sao chép cả đối tượng `Node`.

**Sở hữu chia sẻ:** `std::shared_ptr` duy trì bộ đếm chủ sở hữu; đối tượng thường bị hủy khi số chủ sở hữu mạnh về 0. Nhưng nếu các đối tượng dùng `shared_ptr` **giữ nhau theo vòng**, số đếm có thể không về 0, dẫn đến rò rỉ. `std::weak_ptr` có thể mô tả cạnh quan sát không sở hữu và giúp phá vòng sở hữu. Không nên dùng shared ownership mặc định chỉ vì dữ liệu có nhiều con trỏ trỏ đến nó.

RAII còn hữu ích cho tệp, mutex hoặc socket: đối tượng quản lý tài nguyên có thể tự trả tài nguyên khi ra khỏi phạm vi, kể cả khi một exception khiến luồng điều khiển rời hàm sớm, **với điều kiện destructor được gọi trong quá trình tháo ngăn xếp bình thường**. RAII không thay thế các yêu cầu đặc biệt của chương trình bị chấm dứt bất thường hoặc của tài nguyên cần `commit` theo giao thức riêng.

## 6. Rust: ownership, borrowing và tính hợp lệ của tham chiếu

Rust đưa nhiều quy tắc sở hữu vào **kiểm tra lúc biên dịch**. Mỗi giá trị có một chủ sở hữu theo mô hình ownership của Rust; khi chủ sở hữu ra khỏi phạm vi, giá trị thường được `drop`. Có thể **mượn** giá trị qua tham chiếu thay vì chuyển quyền sở hữu cho hàm khác.

```rust
fn sum(values: &[i32]) -> i32 {
    values.iter().sum()
}

fn main() {
    let mut values = vec![4, 8, 12];
    let total = sum(&values);  // Mượn đọc; không chuyển quyền sở hữu Vec.

    values.push(16);          // Lần mượn đọc đã kết thúc.
    println!("{} {}", total, values.len()); // 24 4
}
```

Đoạn này minh họa ba điểm:

1. `values` sở hữu vùng lưu trữ của `Vec<i32>`; khi giá trị hết vòng đời, cơ chế `Drop` của nó giải phóng vùng lưu trữ.
2. `sum(&values)` nhận một **tham chiếu mượn đọc** và không tự quyết định thời điểm hủy `values`.
3. Rust kiểm tra rằng việc thay đổi `Vec` không xảy ra khi còn tham chiếu đến phần tử có nguy cơ bị mất hiệu lực do cấp phát lại.

Ví dụ không hợp lệ trong Rust:

```rust,ignore
let mut items = vec![10, 20];
let first = &items[0];
items.push(30);     // Lỗi biên dịch: có thể dời vùng lưu trữ của Vec.
println!("{}", first);
```

Tại thời điểm gọi `push`, tham chiếu `first` vẫn sẽ được dùng về sau. Nếu `Vec` phải mở rộng và dời phần tử sang vùng nhớ mới, tham chiếu cũ có thể trỏ đến vùng không còn hợp lệ. Quy tắc mượn ngăn tình huống này trong Rust an toàn.

Ví dụ khác về **move**:

```rust
let names = vec!["An", "Binh"];
let transferred = names; // Chuyển quyền sở hữu Vec.
// println!("{}", names.len()); // Không hợp lệ: names đã bị move.
println!("{}", transferred.len());
```

Một số giá trị nhỏ có thể được **sao chép** vì kiểu của chúng triển khai `Copy`, nhưng một `Vec<T>` không được copy ngầm cả vùng dữ liệu khi gán. Để tạo bản sao độc lập khi cần, có thể dùng `.clone()` nếu kiểu phần tử hỗ trợ; sao chép lúc đó có chi phí tương ứng số phần tử và dữ liệu được sao chép.

**Giới hạn cần nhớ:** Rust an toàn giúp ngăn nhiều lỗi dùng tham chiếu sai vòng đời, nhưng không tự động loại bỏ mọi rò rỉ hoặc lỗi nghiệp vụ. Mô hình sở hữu chia sẻ `Rc`/`Arc` kết hợp với tham chiếu mạnh tạo vòng vẫn có thể giữ tài nguyên không cần thiết; khi cần có thể dùng `Weak`. Các khối `unsafe` cũng đặt trách nhiệm duy trì bất biến an toàn lên người lập trình.

## 7. Python: quản lý bộ nhớ tự động nhưng tài nguyên vẫn cần đóng

Trong Python, các tên biến thường **tham chiếu tới đối tượng** do runtime quản lý. Gán một tên mới cho cùng đối tượng **không tạo bản sao độc lập** của một danh sách:

```python
original = [1, 2, 3]
alias = original
alias.append(4)

print(original)  # [1, 2, 3, 4]
```

Hai tên đang cùng tham chiếu một danh sách. Nếu muốn tạo danh sách độc lập ở một tầng, có thể gọi `original.copy()` hoặc `list(original)`; với cấu trúc lồng nhau, **sao chép nông (shallow copy)** vẫn chia sẻ các đối tượng con, còn **sao chép sâu (deep copy)** có thể cần khi muốn tách cả đồ thị đối tượng có khả năng sao chép.

Python có cơ chế **thu gom rác (garbage collection)**. Trong CPython, **đếm tham chiếu** kết hợp với bộ thu gom các chu trình giúp thu hồi nhiều đối tượng không còn được sử dụng. Các bản cài đặt Python khác có thể dùng cơ chế khác; vì vậy không nên dựa vào thời điểm một đối tượng bị thu hồi như một cam kết của ngôn ngữ. Đặc biệt, `del name` chỉ xóa **liên kết giữa tên và đối tượng**; đối tượng có thể vẫn sống vì còn tham chiếu khác.

Đối với **tài nguyên bên ngoài**, dùng `with` hoặc `try/finally` để đóng rõ ràng:

```python
def count_lines(path):
    with open(path, "r", encoding="utf-8") as stream:
        return sum(1 for _ in stream)

# File sẽ được đóng khi rời khối with, kể cả khi có exception.
```

`with` gọi giao thức context manager; trong ví dụ trên, context manager của tệp chịu trách nhiệm đóng tệp. Tương tự, khóa đồng bộ, kết nối hoặc phiên giao dịch có thể cần context manager riêng. **Được thu gom bộ nhớ** không đồng nghĩa **đã hoàn tất giao dịch, flush bộ đệm, trả khóa hoặc đóng kết nối đúng thời điểm**.

Với chương trình chạy dài, một `dict`, `list` hoặc cache giữ tham chiếu mãi tới dữ liệu không còn hữu ích có thể dẫn tới **retention leak**. Bộ thu gom rác không thể tự biết rằng dữ liệu vẫn còn được tham chiếu ấy đã “hết giá trị” về mặt nghiệp vụ.

## 8. Quyền sở hữu trong từng cấu trúc dữ liệu

### 8.1. Mảng động: ai sở hữu phần tử và khi nào địa chỉ bị đổi?

Mảng động như `std::vector` của C++ hoặc `Vec<T>` của Rust thường quản lý một vùng lưu trữ có **số phần tử** và **sức chứa**. Khi thêm phần tử lúc còn chỗ trống, không cần mở rộng vùng lưu trữ. Khi phải tăng sức chứa, mảng có thể **cấp phát vùng mới**, **chuyển hoặc sao chép** phần tử, rồi giải phóng vùng cũ.

```mermaid
flowchart TD
    A["Mảng động: size = capacity"] --> B["Cấp phát vùng có sức chứa lớn hơn"]
    B --> C["Chuyển / sao chép các phần tử"]
    C --> D["Giải phóng vùng lưu trữ cũ"]
    D --> E["Thêm phần tử mới"]
```

**Hệ quả về vòng đời:** các con trỏ, tham chiếu hoặc iterator trỏ vào **phần tử trực tiếp trong vùng lưu trữ cũ** có thể bị vô hiệu sau lần cấp phát lại. Với `std::vector`, một lần *reallocation* vô hiệu các iterator, con trỏ và tham chiếu đến phần tử trong vector. Nếu vector lưu **con trỏ sở hữu** đến những đối tượng được cấp phát riêng, địa chỉ bản thân **đối tượng được cấp phát riêng** có thể vẫn ổn định, nhưng con trỏ/tham chiếu tới **phần tử con trỏ nằm trong vector** vẫn có thể bị vô hiệu. Cần phân biệt hai tầng này.

**Chi phí:** thêm cuối mảng động có thể có **worst case `O(n)`** vì di chuyển/sao chép `n` phần tử, trong khi **khấu hao `O(1)`** với chiến lược tăng sức chứa phù hợp và giả định di chuyển/sao chép mỗi phần tử có chi phí hằng số. Nếu phần tử giữ tài nguyên lớn hoặc sao chép sâu, chi phí thực tế phải tính thêm phần đó. Hủy một mảng có `n` đối tượng với destructor không tầm thường có thể cần **`O(n)`** thao tác hủy.

### 8.2. Danh sách liên kết: nút thuộc về ai?

Một danh sách liên kết gồm các **nút** (node) lưu giá trị và liên kết đến nút khác. Chương trình phải có một quy tắc sở hữu rõ ràng, chẳng hạn:

- Chính **đối tượng danh sách** sở hữu mọi nút, còn liên kết `next` chỉ dùng để điều hướng.
- Với danh sách đơn theo chuỗi, **mỗi nút sở hữu độc quyền nút tiếp theo**; đầu danh sách sở hữu nút đầu. Mô hình này phù hợp với `unique_ptr` nhưng cần xét chi phí hủy đệ quy ở danh sách rất dài.

Khi xóa một nút, thuật toán phải **nối lại** các liên kết xung quanh và chỉ hủy nút **khi không còn ai cần dùng nó**. Với danh sách liên kết đôi, các liên kết `prev` và `next` cùng phản ánh quan hệ lân cận; không nên vô tình khiến mỗi nút **sở hữu mạnh** nút ở cả hai chiều nếu điều đó tạo vòng sở hữu không thể thu hồi.

Thao tác chèn/xóa sau khi **đã có con trỏ hợp lệ** đến vị trí thích hợp có thể tốn `O(1)` cập nhật liên kết. Nhưng **tìm vị trí** vẫn có thể mất `O(n)`; việc cấp phát nút và hủy giá trị cũng có chi phí riêng. Một con trỏ còn giữ đến nút vừa xóa không còn được phép dùng nếu nút đã kết thúc vòng đời.

### 8.3. Cây: sở hữu theo chiều cha → con

Với cây không chia sẻ nút, mô hình tự nhiên là **nút cha sở hữu các nút con**; nút con có thể giữ một tham chiếu **không sở hữu** về nút cha để đi ngược lên. Khi xóa cả cây, tài nguyên của các nút phải được trả lại. Nếu cần thực hiện thao tác với nút cha sau khi hủy nút con, phải bảo đảm mọi tham chiếu tới nút con đã bị vô hiệu hóa hoặc không còn được sử dụng.

Sự khác nhau giữa **cây sở hữu riêng** và **cây có chia sẻ cấu trúc** cũng quan trọng. Trong cây bất biến có chia sẻ nhánh giữa nhiều phiên bản, không thể giả định một nút cha là chủ sở hữu duy nhất của mọi nút con. Thiết kế có thể cần đếm tham chiếu hoặc một vùng quản lý tập trung.

### 8.4. Đồ thị: cạnh quan hệ không nhất thiết là cạnh sở hữu

Đồ thị có thể có **chu trình**, nhiều đỉnh cùng trỏ đến một đỉnh, và các cạnh hai chiều. Vì vậy, cách diễn giải “mỗi đỉnh sở hữu các đỉnh kề” thường không phù hợp: nếu các liên kết kề đều là sở hữu mạnh, đồ thị có thể tạo các **vòng sở hữu**.

Một cách tổ chức đơn giản là để **đối tượng `Graph` sở hữu tập các đỉnh**, còn **cạnh chỉ lưu ID của đỉnh**:

```python
class Graph:
    def __init__(self):
        self.adjacency = {}  # Graph sở hữu dữ liệu cấu trúc và các danh sách kề.

    def add_vertex(self, vertex):
        self.adjacency.setdefault(vertex, [])

    def add_edge(self, source, target):
        if source not in self.adjacency or target not in self.adjacency:
            raise KeyError("Đỉnh chưa tồn tại")
        self.adjacency[source].append(target)


graph = Graph()
graph.add_vertex("A")
graph.add_vertex("B")
graph.add_edge("A", "B")
print(graph.adjacency)  # {'A': ['B'], 'B': []}
```

Đây là một đồ thị có hướng minh họa. Khi xóa đỉnh, cấu trúc `Graph` phải có quy tắc xử lý các cạnh vẫn tham chiếu tới ID đỉnh bị xóa (ví dụ xóa các cạnh liên quan, hoặc không cho xóa khi còn cạnh). Quy tắc này là **bất biến logic** của cấu trúc và không được giải quyết chỉ bằng việc bộ nhớ của một đối tượng đã được thu hồi.

Nếu cần chia sẻ con trỏ trực tiếp tới đỉnh, mô hình ownership phải xử lý **chu kỳ**, **nút được xóa** và **tham chiếu còn tồn tại**. Trong C++, cách phối hợp `unique_ptr` tại `Graph` và con trỏ/tham chiếu không sở hữu cho cạnh đòi hỏi quy định rõ vòng đời. Có thể dùng `weak_ptr` khi thích hợp, hoặc **ID/handle có kiểm tra hiệu lực** để tránh tham chiếu treo.

### 8.5. Stack, queue, heap ưu tiên và bảng băm

| Cấu trúc | Câu hỏi về sở hữu | Nguy cơ thường gặp |
|---|---|---|
| Stack | `push` sao chép, chuyển hay chỉ lưu tham chiếu tới phần tử? | Lấy ra hoặc hủy stack trong khi nơi khác vẫn giữ tham chiếu tới phần tử |
| Queue | Ai sở hữu phần tử đang chờ xử lý? Lấy ra có chuyển quyền sở hữu cho consumer không? | Producer/consumer không thống nhất trách nhiệm đóng tài nguyên của công việc |
| Heap ưu tiên | Heap sở hữu các phần tử hay chỉ là chỉ mục tới đối tượng khác? | Tham chiếu tới phần tử bị thay đổi vị trí khi `push`/`pop`, hoặc giữ tài nguyên không cần thiết |
| Bảng băm | Map sở hữu bản sao key/value hay tham chiếu đến đối tượng bên ngoài? | Khóa thay đổi trong khi đang được dùng để băm, hoặc key/value bị xóa nhưng vẫn được truy cập |

Tên **heap ưu tiên** trong bảng nói về cấu trúc dùng để chọn phần tử ưu tiên nhất; nó **không** chỉ vùng cấp phát heap của chương trình. Khi một phần tử được “lấy ra” từ queue hay heap, API có thể **di chuyển giá trị ra ngoài** hoặc chỉ **trả về tham chiếu**, nên phải kiểm tra hợp đồng thao tác trước khi sử dụng.

## 9. Sở hữu và truy cập đồng thời

Trong chương trình nhiều luồng, một đối tượng có thể còn sống nhưng truy cập vẫn **không an toàn** nếu hai luồng sửa dữ liệu mà không đồng bộ phù hợp. **Quyền sở hữu**, **tính hợp lệ của tham chiếu** và **an toàn đồng thời** là ba vấn đề liên quan nhưng cần kiểm tra riêng.

Ví dụ: một queue chứa các tác vụ và hai worker cùng lấy tác vụ. Nếu queue không bảo vệ các thao tác cập nhật đầu/cuối, có thể xảy ra tranh chấp dữ liệu hoặc mất tác vụ, ngay cả khi bộ nhớ chưa được giải phóng. Các lựa chọn thiết kế thường là:

- **Chuyển quyền sở hữu tác vụ** khi dequeue: mỗi tác vụ được một worker tiếp nhận và chịu trách nhiệm kết thúc tài nguyên của nó.
- **Dùng khóa hoặc cấu trúc đồng thời thích hợp** để bảo đảm thao tác trên queue có tính nhất quán.
- **Quy định dừng hệ thống**: khi queue đóng, phần việc còn tồn đọng sẽ được xử lý, hủy hay chuyển lại cho hàng đợi khác?

Trong Rust, các kiểu như `Arc<T>` có thể chia sẻ quyền sở hữu an toàn về mặt bộ đếm tham chiếu giữa luồng, nhưng **không tự biến một `T` có thể thay đổi thành dữ liệu an toàn khi truy cập đồng thời**; thường cần cơ chế đồng bộ hoặc bất biến phù hợp. Trong C++, `shared_ptr` duy trì quyền sở hữu chia sẻ nhưng không làm mọi thao tác trên đối tượng đích trở nên an toàn luồng.

## 10. Giải phóng cũng có chi phí thời gian và bộ nhớ

Phân tích cấu trúc dữ liệu không nên chỉ tính **tạo** và **truy vấn**. Khi một cấu trúc chứa nhiều đối tượng, việc **hủy** hoặc **thu hồi** có thể là công việc đáng kể.

| Hành động | Chi phí điển hình | Ghi chú |
|---|---|---|
| Giải phóng một khối bộ nhớ đã cấp phát | Thường xem là `O(1)` trong mô hình đơn giản | Chi phí thực tế của bộ cấp phát và xử lý hệ thống có thể khác |
| Xóa một nút đã xác định trong danh sách | `O(1)` cập nhật liên kết | Không bao gồm tìm nút và destructor giá trị nếu tốn nhiều công |
| Duyệt `n` nút để hủy một danh sách/cây | `O(n)` thao tác thăm/hủy | Nếu hủy đệ quy, stack phụ có thể theo chiều cao hoặc độ sâu chuỗi |
| Xóa toàn bộ phần tử trong vector | `O(n)` nếu phải hủy từng đối tượng | Phần giải phóng vùng chứa có thể là một thao tác riêng |
| Đóng `n` tệp/kết nối độc lập | Ít nhất cần xử lý từng tài nguyên | Thời gian đóng từng tài nguyên còn phụ thuộc hệ điều hành/giao thức |

Trong mảng hoặc cache chứa nhiều đối tượng sở hữu tài nguyên, một lời gọi `clear()` có thể kích hoạt hủy **rất nhiều đối tượng liên tiếp**, gây đỉnh độ trễ. Với hệ thống nhạy độ trễ, có thể thiết kế **giải phóng theo lô có giới hạn**, nhưng phải giữ bất biến về tính hợp lệ của các đối tượng đang được truy cập.

Ngoài thời gian, cần phân biệt ba đại lượng bộ nhớ:

1. **Bộ nhớ hiện đang sử dụng:** vùng nhớ do những đối tượng còn sống yêu cầu.
2. **Sức chứa/bộ nhớ đã giữ lại:** mảng động, pool hoặc bộ cấp phát có thể giữ vùng nhớ đã đặt trước để tái sử dụng, dù số phần tử hiện tại giảm.
3. **Bộ nhớ đỉnh (peak memory):** tổng bộ nhớ lớn nhất đồng thời được giữ, ví dụ lúc đang cấp phát mảng mới trước khi giải phóng mảng cũ.

`clear()` không nhất thiết trả ngay toàn bộ sức chứa về hệ điều hành. Tương tự, đối tượng được hủy ở mức ngôn ngữ không có nghĩa bộ cấp phát phải lập tức trả các trang vật lý cho hệ điều hành. Khi đo hiệu năng, phải phân biệt **kết thúc vòng đời tài nguyên**, **bộ cấp phát tái sử dụng vùng nhớ** và **bộ nhớ hệ điều hành quan sát được**.

## 11. Thiết kế API: làm rõ ai sở hữu, ai mượn, ai đóng

Xét một hàm tải dữ liệu rồi trả về cấu trúc dữ liệu cho phần khác của chương trình. Trước khi cài đặt, cần có câu trả lời nhất quán cho các câu hỏi:

**(1) Hàm trả về bản sao, giá trị sở hữu hay tham chiếu?** Nếu trả về một con trỏ tới biến cục bộ đã hết vòng đời thì đối tượng đích không còn hợp lệ. Nếu trả về một giá trị sở hữu (như `std::vector` theo giá trị trong C++ hoặc `Vec<T>` trong Rust), cơ chế move hoặc tối ưu hóa của ngôn ngữ có thể tránh sao chép sâu không cần thiết.

**(2) Hàm thêm phần tử bằng cách sao chép hay chuyển?** Một queue chứa công việc có thể **nhận chuyển quyền sở hữu** handle hoặc buffer của công việc. Khi dequeue, trách nhiệm giải phóng có thể **chuyển sang worker**. Nếu API chỉ nhận tham chiếu, nó cần biết tham chiếu đó còn hợp lệ tới lúc công việc hoàn thành hay không.

**(3) Ai đóng tài nguyên khi xảy ra lỗi?** Khi hàm đã mở tệp và cấp phát buffer nhưng bước phân tích dữ liệu thất bại, phải đóng tệp và giải phóng buffer. RAII, context manager và `try/finally` giúp gắn giải phóng vào đường thoát của chương trình.

```python
def load_first_line(path):
    with open(path, "r", encoding="utf-8") as stream:
        line = stream.readline()
        if not line:
            raise ValueError("Tệp không có dữ liệu")
        return line.rstrip("\n")

# Dù đọc thành công hay ném ValueError, stream đều được đóng.
```

**(4) Xóa khỏi cấu trúc có đồng nghĩa hủy đối tượng?** Xóa một phần tử khỏi `dict` của Python chỉ bỏ một tham chiếu mà `dict` đang giữ; đối tượng có thể còn sống nếu nơi khác vẫn tham chiếu nó. Ngược lại, xóa một `unique_ptr` khỏi tập sở hữu trong C++ có thể dẫn đến hủy đối tượng đích khi chủ sở hữu cuối cùng biến mất. Hai API cùng gọi “remove” có thể có tác động vòng đời khác nhau.

**(5) Tham chiếu đang phát ra ngoài có thể hết hạn không?** Nếu một bảng băm hoặc vector thay đổi kích thước, địa chỉ phần tử có thể không còn ổn định. Nếu một node bị xóa, ID hoặc handle của node đó nên có cách xác định **đã không còn hợp lệ**, ví dụ kiểm tra tồn tại hoặc dùng chỉ số kèm *generation* trong những thiết kế cần nhận biết handle cũ.

**(6) Bộ nhớ thuộc về ai khi có nhiều đối tượng trỏ tới nhau?** Nếu mọi cạnh đều sở hữu mạnh, chu trình có thể gây giữ tài nguyên vô hạn trong hệ đếm tham chiếu. Nếu mọi cạnh đều không sở hữu, phải có một chủ sở hữu tập trung và cơ chế ngăn truy cập tới đối tượng đã xóa.

### Ví dụ thiết kế: cache lưu các đối tượng lớn

Giả sử cache giữ các kết quả xử lý hình ảnh. Cache **sở hữu dữ liệu đã lưu**, còn người dùng có thể nhận bản sao, handle hoặc tham chiếu tùy thiết kế:

- Trả **bản sao** làm rõ sở hữu nhưng tốn thời gian và bộ nhớ tương ứng kích thước dữ liệu.
- Trả **tham chiếu tạm thời** tránh sao chép nhưng phải bảo đảm cache không xóa/di chuyển đối tượng trong lúc người dùng truy cập.
- Trả **đối tượng chia sẻ sở hữu** giúp người dùng giữ dữ liệu sau khi mục cache bị loại, nhưng có thể khiến bộ nhớ lớn còn sống lâu hơn kế hoạch.

Một chính sách **LRU** chỉ chọn *mục nào nên bị đẩy khỏi cache*; còn chính sách **ownership** quyết định *khi loại khỏi cache thì dữ liệu có thực sự được giải phóng ngay không*. Hai cơ chế giải quyết các vấn đề khác nhau và phải được thiết kế cùng nhau.

## 12. Tình huống vận dụng và gợi ý

**Tình huống A — Mảng động và tham chiếu.** Bạn giữ tham chiếu tới phần tử đầu tiên của vector, sau đó thêm nhiều phần tử. Điều gì có thể xảy ra?

**Gợi ý:** Nếu vector cấp phát lại vùng lưu trữ, tham chiếu tới phần tử trong vùng cũ có thể bị vô hiệu. Không dùng tham chiếu đó sau khi có khả năng reallocation; có thể lưu **chỉ số** và truy cập lại qua vector còn hợp lệ, nếu phần tử tương ứng vẫn tồn tại.

**Tình huống B — Xóa nút danh sách.** Hai thành phần giữ con trỏ tới cùng một nút, nhưng danh sách xóa nút đó. Cần quy tắc gì?

**Gợi ý:** Phân biệt chủ sở hữu nút với người mượn con trỏ; không cho người mượn truy cập sau khi nút đã bị hủy. Cần có quy trình vô hiệu hóa handle, hoặc cơ chế sở hữu chia sẻ nếu phần tử phải sống lâu hơn việc xóa khỏi danh sách.

**Tình huống C — Chu trình trong đồ thị.** Đỉnh A giữ `shared_ptr` tới B và B giữ `shared_ptr` tới A. Khi bỏ mọi tham chiếu bên ngoài, tại sao hai đối tượng có thể còn tồn tại?

**Gợi ý:** Mỗi đối tượng vẫn được đối tượng kia giữ bằng sở hữu mạnh, nên bộ đếm không về 0. Xem xét dùng `weak_ptr`, một tập chủ sở hữu trung tâm hoặc ID thay vì sở hữu mạnh theo mọi cạnh.

**Tình huống D — Tệp trong vòng lặp.** Một chương trình đọc hàng chục nghìn tệp và chỉ trông chờ bộ thu gom rác giải phóng các đối tượng tệp. Điều gì có thể xảy ra?

**Gợi ý:** Có thể giữ quá nhiều handle tệp và làm cạn tài nguyên hệ điều hành; thời điểm thu gom rác không được bảo đảm. Dùng `with` hoặc cơ chế đóng rõ ràng sau mỗi lần đọc.

**Tình huống E — Queue tác vụ.** Producer đưa một buffer vào queue; consumer lấy ra và xử lý. Ai giải phóng buffer nếu consumer gặp lỗi giữa chừng?

**Gợi ý:** Thiết kế chuyển quyền sở hữu cùng tác vụ, để consumer giữ đối tượng quản lý tự giải phóng khi rời phạm vi. Nếu queue bị hủy mà chưa xử lý hết, cần định nghĩa rõ cách hủy các tác vụ còn chờ.

## 13. Checklist khi cài đặt cấu trúc dữ liệu

Trước khi hoàn thiện một mảng động, danh sách liên kết, cây, heap, queue hoặc đồ thị, tự kiểm tra:

1. **Chủ sở hữu:** Mỗi vùng nhớ hoặc tài nguyên có chủ sở hữu xác định không? Có khi nào hai thành phần cùng nghĩ mình phải giải phóng nó không?
2. **Vòng đời:** Những thao tác nào có thể làm con trỏ, tham chiếu hoặc iterator hết hiệu lực? Điều đó đã được thể hiện trong hợp đồng API chưa?
3. **Đường lỗi:** Nếu cấp phát hoặc thao tác thứ hai thất bại, tài nguyên của thao tác thứ nhất có được giải phóng không?
4. **Quan hệ vòng:** Cây/đồ thị có con trỏ lùi hoặc chu trình sở hữu mạnh không? Nếu có, cơ chế thu hồi là gì?
5. **Sao chép và di chuyển:** Việc truyền giá trị có nhân bản bộ đệm lớn hay chuyển handle? Chi phí và hệ quả về quyền sở hữu đã rõ chưa?
6. **Đóng tài nguyên:** File, socket, mutex, kết nối hoặc thiết bị được giải phóng vào thời điểm cần thiết hay chỉ trông chờ GC?
7. **Độ phức tạp:** Đã tính chi phí hủy `n` phần tử, mở rộng vùng nhớ, giải phóng theo lô và đỉnh bộ nhớ chưa?
8. **Kiểm chứng:** Đã thử trạng thái rỗng, một phần tử, xóa đầu/cuối, dọn sạch toàn bộ, lỗi cấp phát, lặp lại thao tác và trường hợp ngắt giữa chừng chưa?

## 14. Tổng kết

**Quyền sở hữu** trả lời *ai chịu trách nhiệm*; **vòng đời** trả lời *đối tượng còn hợp lệ đến khi nào*; **giải phóng tài nguyên** trả lời *khi kết thúc thì tài nguyên được trả lại bằng cách nào*. Ba khía cạnh này liên kết chặt với **biểu diễn bộ nhớ**, **bất biến của cấu trúc dữ liệu** và **chi phí thực hiện thao tác**.

C cung cấp quyền kiểm soát bộ nhớ thủ công nhưng đòi hỏi hợp đồng sở hữu chặt chẽ; C++ có RAII và các kiểu con trỏ sở hữu; Rust kiểm tra nhiều quy tắc ownership/borrowing ngay khi biên dịch; Python quản lý bộ nhớ tự động nhưng vẫn cần đóng tài nguyên ngoài theo đúng thời điểm. Không có một cơ chế duy nhất giải quyết mọi vấn đề: cần chọn cách quản lý phù hợp với ngôn ngữ, loại cấu trúc, tần suất cập nhật, mức độ chia sẻ và yêu cầu an toàn.

Khi thiết kế mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap hay đồ thị, hãy tập thói quen xác định **chủ sở hữu**, **tham chiếu không sở hữu**, **điểm chuyển quyền**, **điểm hết hiệu lực** và **chi phí dọn dẹp** ngay từ đầu. Đó là cơ sở để tạo cấu trúc dữ liệu vừa đúng về thuật toán vừa an toàn và bền vững trong vận hành.
