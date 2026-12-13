# Ảnh chụp bất biến và công bố dữ liệu an toàn giữa nhiều luồng

Trong một ứng dụng có nhiều luồng, hai thao tác tưởng chừng đơn giản — một luồng cập nhật dữ liệu và một luồng khác đọc dữ liệu — có thể tạo ra lỗi khó tái hiện nếu chúng cùng truy cập trạng thái có thể thay đổi mà không đồng bộ. Người đọc có thể quan sát các trường thuộc **những phiên bản khác nhau**, thấy cấu trúc chứa chưa được xây dựng xong hoặc, trong C++, kích hoạt **data race** dẫn đến hành vi không xác định.

Một kỹ thuật hữu ích là tạo **ảnh chụp bất biến** (*immutable snapshot*): người ghi xây dựng một phiên bản dữ liệu mới ở vùng riêng, hoàn tất mọi bất biến rồi **công bố an toàn** (*safe publication*) để người đọc nhận được một phiên bản đầy đủ. Các luồng đọc giữ ảnh chụp đã nhận và không phải tranh nhau sửa nó. Khi có cập nhật tiếp theo, một ảnh chụp mới được công bố; ảnh cũ tiếp tục có giá trị cho những luồng chưa đọc xong.

Trong **Data Oriented Programming (DOP)**, chiến lược này phù hợp với việc **tách phép biến đổi dữ liệu khỏi thao tác cập nhật trạng thái dùng chung**. Hàm biến đổi có thể nhận trạng thái hiện tại và lệnh, trả trạng thái kế tiếp; lớp điều phối chịu trách nhiệm đồng bộ, ghi và quản lý vòng đời. Đổi lại, ảnh chụp có chi phí sao chép, bộ nhớ và công bố cần được đánh giá theo đặc điểm đọc/ghi, đặc biệt trong ECS, xử lý theo lô, SoA/AoSoA và các đường SIMD hiệu năng cao.

> **Điểm cốt lõi:** *Bất biến* nói về việc dữ liệu không bị sửa sau khi công bố. *Công bố an toàn* nói về quan hệ đồng bộ khiến luồng đọc nhìn thấy dữ liệu đã được xây dựng đầy đủ. **Cần cả hai**: dữ liệu bất biến nhưng truyền con trỏ không đồng bộ vẫn có thể sai; con trỏ được truyền qua atomic nhưng đối tượng phía sau vẫn bị sửa đồng thời cũng có thể sai.

## 1. Vấn đề: một trạng thái logic có nhiều trường liên quan

Hãy xét một dịch vụ lưu trạng thái tiến độ học tập. Ngoài danh sách bản ghi, nó còn giữ số lượng bài đã hoàn thành và số phiên bản:

```text
Trạng thái S0:
    version        = 4
    records        = [bài A hoàn thành, bài B đang học]
    completedCount = 1

Thao tác cập nhật:
    Thêm bài C đã hoàn thành.

Trạng thái S1 mong muốn:
    version        = 5
    records        = [A hoàn thành, B đang học, C hoàn thành]
    completedCount = 2
```

Giả sử luồng ghi lần lượt (1) thêm phần tử vào `records`, (2) tăng `completedCount`, (3) tăng `version`. Nếu luồng đọc truy cập các trường ấy cùng lúc mà không đồng bộ, nó có thể thấy ba giá trị ở những thời điểm khác nhau. Chẳng hạn có ba bản ghi nhưng `completedCount` vẫn bằng `1`, dù bản thân mỗi giá trị riêng lẻ trông hợp lệ.

Trong C++, vấn đề còn nghiêm trọng hơn một báo cáo không nhất quán: đọc `std::vector` khi luồng khác đang `push_back()` mà không có quan hệ đồng bộ thích hợp có thể là **data race**, và hành vi chương trình không được bảo đảm. `push_back()` còn có thể phân bổ lại vùng nhớ, khiến tham chiếu hoặc con trỏ tới phần tử cũ không còn hợp lệ.

**Yêu cầu nghiệp vụ** thường là: một lần đọc phải nhận **một phiên bản tự nhất quán**. Không nhất thiết mọi người đọc đều thấy bản mới nhất ngay tại cùng một thời điểm, nhưng không ai được thấy một phiên bản mới ở trạng thái nửa xây dựng.

## 2. Phân biệt bất biến, ảnh chụp và công bố an toàn

| Khái niệm | Nghĩa trong bài | Điều không tự bảo đảm |
|---|---|---|
| **Bất biến (immutable)** | Không sửa nội dung đối tượng và mọi dữ liệu con liên quan sau khi công bố. | Không tự tạo đồng bộ giữa hai luồng. |
| **Ảnh chụp (snapshot)** | Một bộ dữ liệu nhất quán đại diện cho một phiên bản logic. | Không mặc nhiên phản ánh bản cập nhật mới nhất. |
| **Công bố an toàn (safe publication)** | Chuyển quyền quan sát tới người đọc qua cơ chế đồng bộ có bảo đảm về thứ tự/khả năng nhìn thấy dữ liệu. | Không ngăn tác giả tiếp tục sửa đối tượng sau công bố. |
| **Quản lý vòng đời** | Dữ liệu còn tồn tại khi người đọc đang sử dụng. | Không tự giải quyết xung đột giữa nhiều người ghi. |
| **Tính nguyên tử của phiên bản** | Người đọc chọn một snapshot đầy đủ, không ghép trường của hai phiên bản. | Không tự biến nhiều thao tác I/O ngoài tiến trình thành giao dịch. |

**Bất biến theo chiều sâu** (*deep immutability*) cần được hiểu đúng: một cấu trúc có trường `const` nhưng chứa con trỏ đến vùng nhớ có thể thay đổi chưa chắc bất biến. Ví dụ, `const Snapshot` chứa một `std::shared_ptr<MutableTable>` vẫn có thể quan sát bảng con bị một nơi khác sửa. Khi dùng ảnh chụp, mọi dữ liệu **có thể truy cập thông qua ảnh chụp** phải có quyền sở hữu/bất biến được bảo vệ phù hợp.

Sơ đồ luồng xử lý:

```mermaid
flowchart LR
    S0[Snapshot S0: hoàn chỉnh] --> R1[Reader 1 giữ S0]
    S0 --> W[Writer tạo S1 trong bộ nhớ riêng]
    W --> V[Kiểm tra bất biến của S1]
    V --> P[Atomic publish S1]
    P --> R2[Reader 2 giữ S1]
    P --> R3[Reader 3 giữ S1]
    R1 --> OLD[Tiếp tục đọc S0 an toàn]
```

`Reader 1` có thể hoàn thành công việc trên S0 trong lúc `Reader 2` đã bắt đầu với S1. Đó là **tính nhất quán theo phiên bản**, không phải lỗi. Chỉ khi ứng dụng đòi hỏi mọi phép đọc phải thấy một mốc thời gian cụ thể, ta mới cần hợp đồng nhất quán mạnh hơn hoặc cơ chế đợi phiên bản.

## 3. Vì sao một biến con trỏ thông thường không đủ?

Hãy xem giả mã C++ sau, **cố ý sai** nếu chạy nhiều luồng:

```cpp
// Ví dụ không an toàn: không dùng để triển khai.
Snapshot* globalSnapshot = nullptr;

// Writer:
Snapshot* next = new Snapshot();
next->version = 5;
next->buildRecords();
globalSnapshot = next; // Ghi con trỏ thường, không đồng bộ.

// Reader ở luồng khác:
Snapshot* seen = globalSnapshot; // Đọc con trỏ thường.
if (seen != nullptr) {
    consume(seen->records);
}
```

Tuy `next` được xây dựng trước câu lệnh gán theo thứ tự mã nguồn, việc đọc/ghi `globalSnapshot` từ hai luồng mà không đồng bộ có thể tạo **data race**. Theo mô hình bộ nhớ C++, đây là hành vi không xác định; không thể lập luận rằng “con trỏ chỉ có vài byte nên phép gán chắc chắn an toàn”.

Nếu thêm một cờ `ready` hoặc sửa trường con sau khi gán con trỏ mà không dùng đồng bộ đúng, tình hình cũng không khá hơn. **`volatile` không phải cơ chế đồng bộ luồng trong C++**; nó không thay thế `std::atomic`, mutex hay quan hệ *happens-before*.

Ngay cả khi bản thân con trỏ được gán bằng atomic, việc làm như sau vẫn sai:

```cpp
// Sai về nguyên tắc nếu reader truy cập cùng object đồng thời:
auto mutableSnapshot = std::make_shared<Snapshot>();
published.store(mutableSnapshot); // Con trỏ atomic.
mutableSnapshot->records.push_back(newRecord); // Sửa sau công bố!
```

Atomic chỉ bảo vệ thao tác công bố/thay thế **con trỏ**, không tự khóa mọi trường của đối tượng đích. Nếu reader đang duyệt `records`, thao tác `push_back()` có thể xung đột với phép đọc. Cần **xây xong trước khi công bố và không sửa phiên bản đã công bố**.

## 4. Quan hệ happens-before và release/acquire

Trong C++, `std::atomic` hỗ trợ các quy tắc thứ tự bộ nhớ (*memory ordering*). Đối với mô hình một người ghi xây một object rồi công bố, hai khái niệm thường gặp là:

- **Release:** phép `store(..., std::memory_order_release)` dùng để công bố một giá trị sau khi tác giả đã hoàn tất các phép ghi xây dựng dữ liệu.
- **Acquire:** phép `load(..., std::memory_order_acquire)` lấy giá trị để người đọc dùng; nếu load nhận giá trị được công bố bởi store release tương ứng (hoặc trường hợp đồng bộ hợp lệ theo mô hình bộ nhớ), những phép ghi trước release trở nên nhìn thấy theo quan hệ đồng bộ.

Ta thường mô tả chuỗi này bằng *happens-before*:

```text
Luồng writer                          Luồng reader
----------------------------------    ---------------------------------
Xây records, version, totals
Kiểm tra mọi bất biến
store(pointer_S1, release)   ---->    load(pointer_S1, acquire)
                                        Đọc records, version, totals

    Các phép ghi xây dựng S1                Dùng S1 đã công bố
    xảy ra trước release.                   từ lần load acquire.
```

Quan hệ đồng bộ không xuất hiện chỉ vì hai lệnh chạy “gần nhau” theo đồng hồ. **Điều kiện là acquire load quan sát đúng giá trị từ chuỗi công bố liên quan**; nếu reader load ảnh chụp cũ thì nó sử dụng ảnh chụp cũ, cũng hợp lệ. Vấn đề không phải ép reader luôn thấy phiên bản mới nhất, mà là không thấy phiên bản đang ở giữa quá trình xây dựng.

`std::memory_order_relaxed` có thể phù hợp cho một số bộ đếm độc lập, nhưng **không đủ để truyền các phép ghi khởi tạo dữ liệu khác theo giao thức công bố release/acquire**. Dùng mặc định `seq_cst` thường dễ suy luận hơn nhưng không loại bỏ yêu cầu bất biến hoặc thiết kế vòng đời. Với thiết kế cụ thể, lựa chọn memory order phải tuân thủ mô hình bộ nhớ của ngôn ngữ, không chọn dựa vào phỏng đoán về CPU.

## 5. Ví dụ C++20: snapshot bất biến và atomic shared_ptr

Ví dụ sau dùng `std::atomic<std::shared_ptr<const ProgressSnapshot>>`, có hỗ trợ chuẩn từ **C++20**. Từng lần đọc lấy một `shared_ptr` giữ ảnh chụp sống cho tới khi người đọc hoàn thành. Người ghi tạo phiên bản mới, sau đó thay thế con trỏ đã công bố bằng thao tác atomic.

```cpp
#include <atomic>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <iostream>
#include <limits>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <thread>
#include <utility>
#include <vector>

struct ProgressRecord {
    std::string learnerId;
    std::string lessonId;
    bool completed;
    std::uint32_t secondsSpent;
};

struct ProgressSnapshot {
    std::uint64_t version = 0;
    std::vector<ProgressRecord> records;
    std::size_t completedCount = 0;
};

class ProgressStore {
    // Reader nhận shared_ptr<const Snapshot> qua atomic.
    std::atomic<std::shared_ptr<const ProgressSnapshot>> published_;

    // Nhiều writer phải cập nhật theo thứ tự, tránh lost update.
    std::mutex writerMutex_;

public:
    ProgressStore()
        : published_(std::make_shared<const ProgressSnapshot>()) {}

    std::shared_ptr<const ProgressSnapshot> read() const {
        return published_.load(std::memory_order_acquire);
    }

    void append(ProgressRecord record) {
        std::lock_guard<std::mutex> lock(writerMutex_);

        // Chụp một phiên bản hiện tại và tạo bản mới riêng biệt.
        const auto previous = read();
        if (previous->version ==
            std::numeric_limits<std::uint64_t>::max()) {
            throw std::overflow_error("Snapshot version overflow");
        }

        ProgressSnapshot next = *previous; // Sao chép vector và records.
        next.version = previous->version + 1;
        if (record.completed) ++next.completedCount;
        next.records.push_back(std::move(record));

        // Không giữ alias có quyền sửa tới object đã công bố.
        std::shared_ptr<const ProgressSnapshot> immutable =
            std::make_shared<const ProgressSnapshot>(std::move(next));

        // Chỉ đổi một pointer sau khi cả snapshot đã sẵn sàng.
        published_.store(std::move(immutable),
                         std::memory_order_release);
    }
};

int main() {
    ProgressStore store;
    store.append({"L-01", "A", true, 300});

    // Snapshot cũ tồn tại độc lập với các lần ghi sau.
    const auto before = store.read();

    std::thread reader([&store] {
        for (int i = 0; i < 500; ++i) {
            const auto snap = store.read();
            assert(snap->completedCount <= snap->records.size());
            // Chỉ đọc dữ liệu qua con trỏ tới const snapshot.
        }
    });

    std::thread writer([&store] {
        for (int i = 0; i < 20; ++i) {
            store.append({"L-02", std::to_string(i), true, 10});
        }
    });

    writer.join();
    reader.join();

    const auto after = store.read();
    assert(before->version == 1);
    assert(before->records.size() == 1);
    assert(after->version == 21);
    assert(after->records.size() == 21);
    assert(after->completedCount == 21);

    std::cout << "Before: " << before->records.size()
              << ", after: " << after->records.size() << '\n';
}
```

Có thể biên dịch trong môi trường hỗ trợ C++20 và thư viện chuẩn tương ứng, ví dụ `g++ -std=c++20 -O2 -pthread main.cpp`. `std::atomic<std::shared_ptr<T>>` **không được bảo đảm lock-free** trên mọi thư viện chuẩn: triển khai có thể dùng khóa nội bộ để bảo vệ việc thay con trỏ và bộ đếm tham chiếu. Vì vậy “reader không phải tự lấy mutex của ứng dụng” **không đồng nghĩa** “mọi phép đọc đều không khóa ở tầng thư viện”.

### Tại sao ví dụ an toàn?

1. `append()` lấy `writerMutex_` để tuần tự hóa nhiều người ghi. Hai writer không thể cùng đọc một phiên bản rồi ghi đè mất cập nhật của nhau.
2. `next` là đối tượng cục bộ của writer, chưa được reader nhìn thấy. Việc `push_back()` và cập nhật `completedCount` được thực hiện trước khi công bố.
3. `std::make_shared<const ProgressSnapshot>(std::move(next))` tạo đối tượng được truy cập qua `shared_ptr<const ...>`; mã không giữ tham chiếu có thể sửa vào snapshot mới sau khi publish.
4. `store(..., release)` công bố con trỏ đến phiên bản hoàn chỉnh. `load(..., acquire)` lấy một `shared_ptr` đồng bộ phù hợp để đọc phiên bản đó.
5. `shared_ptr` duy trì vòng đời: reader giữ `before` vẫn đọc được phiên bản cũ sau khi `published_` đã trỏ sang phiên bản mới.

**Điều kiện ngầm của ví dụ:** toàn bộ dữ liệu reachable từ snapshot cũng bất biến. `ProgressRecord` chỉ chứa chuỗi sở hữu giá trị và số đơn giản; không chứa raw pointer tới vùng nhớ ngoài đang bị sửa. Nếu bổ sung con trỏ, view hoặc buffer dùng chung, phải xét lại tính bất biến theo chiều sâu và vòng đời dữ liệu đó.

### Những gì ví dụ chưa xử lý

Đây là **minh họa cơ chế công bố**, không phải kho tiến độ sản xuất hoàn chỉnh. `append()` chưa kiểm tra trùng `(learnerId, lessonId)`, xác thực quyền, lưu dữ liệu bền vững, idempotency, checkpoint hay giới hạn bộ nhớ. Nếu `append` lỗi trước khi `store`, ảnh chụp công khai cũ vẫn giữ nguyên trong mô hình này; nhưng trạng thái bên ngoài như log, cơ sở dữ liệu hoặc message broker cần giao dịch/điều phối riêng.

Ngoài ra, `assert()` có thể bị vô hiệu khi định nghĩa `NDEBUG`. Kiểm thử chạy nhiều luồng và sanitizer hữu ích, nhưng **không phải bằng chứng hình thức** rằng mọi cách sửa đổi trong tương lai đều không có data race.

## 6. Tại sao chỉ có atomic pointer vẫn chưa giải quyết ghi cạnh tranh?

Giả sử hai writer A và B cùng đọc snapshot phiên bản 10, rồi mỗi bên tạo một phiên bản 11 chứa cập nhật riêng. Nếu cả hai dùng `store` để thay con trỏ, bản ghi cuối cùng có thể chỉ chứa cập nhật của A **hoặc** B:

```text
                       Snapshot S10
                       /          \
                  Writer A       Writer B
                  tạo S11A        tạo S11B
                       \          /
                     store A; store B
                          |
                      Chỉ S11B còn
                      được công bố
```

Đó là **lost update**, dù mỗi lần thay con trỏ đều atomic và mọi snapshot được công bố đều nhất quán. Để chống mất cập nhật, cần một giao thức người ghi:

- **Mutex người ghi:** như ví dụ, serialize đoạn *đọc phiên bản hiện tại → tính trạng thái mới → công bố*.
- **Compare-and-swap (CAS):** so sánh phiên bản/con trỏ hiện tại với giá trị đã đọc, chỉ công bố nếu chưa có writer khác thay đổi; nếu thất bại, **đọc lại và tính lại**. Thiết kế cần xử lý contention, giá trị trả về và chi phí bản sao bị bỏ.
- **Một writer duy nhất:** nhiều nguồn gửi lệnh vào hàng đợi, một luồng chuyên trách thực hiện thay đổi trạng thái và công bố snapshot.

Với CAS, không được giữ một kết quả đã tính từ S10 rồi áp dụng không kiểm tra lên S11B. Phải xem lại điều kiện nghiệp vụ trên phiên bản mới. Một khóa `version` hoặc ID snapshot có thể giúp phát hiện stale state, nhưng cách quản lý version/ABA phải phù hợp với cơ chế lưu trữ; **version không thay thế đồng bộ**.

Việc dùng mutex để bảo vệ writer không ngăn reader đọc snapshot cũ vì reader chỉ lấy con trỏ nguyên tử. Đây là mô hình **nhiều reader, ít writer** (*read-mostly*). Nếu cập nhật xảy ra liên tục, chi phí copy và serialize người ghi có thể lớn; khi đó nên đánh giá phương án khác thay vì buộc mọi thao tác đi qua bản sao toàn phần.

## 7. Snapshot cũ vẫn dùng được: vòng đời và thu hồi bộ nhớ

Vì reader được quyền giữ snapshot cũ trong suốt công việc, writer **không được tự do hủy vùng nhớ phiên bản cũ ngay khi công bố phiên bản mới**. Với `shared_ptr`, mỗi reader giữ một phần sở hữu; bộ nhớ chỉ được thu hồi khi không còn tham chiếu sở hữu tới phiên bản đó.

```text
Thời điểm t0: published -> S10
                reader A -> S10

Thời điểm t1: published -> S11
                reader A -> S10  (vẫn hợp lệ)
                reader B -> S11

Thời điểm t2: reader A thả S10
                S10 có thể được thu hồi khi không còn owner khác
```

Điều này tránh **use-after-free** do reader giữ con trỏ tới phiên bản đã bị hủy. Nhưng nó cũng làm tăng bộ nhớ đỉnh: một reader chạy chậm có thể giữ bản cũ rất lâu, trong lúc writer liên tục công bố nhiều phiên bản. Các cơ chế thu hồi trong thiết kế read-copy-update (**RCU**), epoch-based reclamation hoặc hazard pointers cũng phục vụ mục tiêu giữ object sống đủ lâu, nhưng chúng có hợp đồng khó hơn về vùng bảo vệ/quiescent state; không nên tự thay `shared_ptr` bằng raw pointer nếu chưa có giao thức thu hồi được chứng minh đúng.

**Một điểm cần phân biệt:** `shared_ptr<const Snapshot>` bảo vệ *sở hữu* và *quyền sửa thông qua handle const*, nhưng không ngăn được nơi khác dùng một alias có quyền sửa tới cùng object. Không tạo và giữ alias như thế trong đường công bố snapshot.

## 8. Chi phí copy và các chiến lược giảm bộ nhớ

Trong ví dụ C++20, mỗi `append()` thực hiện `ProgressSnapshot next = *previous`: điều này sao chép cả `std::vector<ProgressRecord>` và các chuỗi của bản ghi. Với n bản ghi, một lần cập nhật có thể tốn **O(n)** thời gian và thêm **O(n)** bộ nhớ cho snapshot mới, chưa kể các phiên bản cũ còn sống.

Nếu liên tục thêm từng bản ghi từ 1 tới n bằng cách copy toàn bộ, tổng số bản ghi phải sao chép có thể tăng theo **O(n²)**. Bởi vậy, ví dụ phù hợp để giải thích công bố an toàn và tải ghi ít, **không phải một khuyến nghị tối ưu** cho hệ thống ghi hàng triệu sự kiện mỗi giây.

| Cách tổ chức | Lợi thế | Chi phí và ràng buộc |
|---|---|---|
| **Copy toàn bộ snapshot** | Rất dễ suy luận; reader dùng một phiên bản nhất quán. | Chi phí O(n) mỗi lần thay đổi; bộ nhớ đỉnh cao. |
| **Copy-on-write / chia sẻ cấu trúc bất biến** | Chỉ sao chép phần bị thay đổi, giữ phần khác dùng chung. | Phải bảo đảm mọi nút chia sẻ bất biến; cập nhật và quản lý tham chiếu phức tạp. |
| **Đổi snapshot theo batch** | Gộp nhiều thay đổi rồi công bố một lần, giảm tần suất copy. | Reader nhìn thấy dữ liệu trễ theo nhịp batch; cần định nghĩa độ mới. |
| **Double buffering** | Một buffer đang được đọc, buffer khác được chuẩn bị. | Không được ghi vào buffer còn reader dùng; cần pha/snapshot hoặc vòng đời rõ. |
| **Shared mutex (đọc/ghi có khóa)** | Có thể cập nhật tại chỗ, tránh sao chép toàn phần. | Reader và writer tranh khóa; reader dài có thể chặn writer. |
| **RCU / epoch-based** | Reader path có thể rất nhẹ trong tải đọc chủ đạo. | Phức tạp về công bố, thu hồi và tuân thủ giao thức đọc/ghi. |

Với một hệ thống có **10.000 bản ghi, mỗi bản ghi chứa nhiều chuỗi**, sao chép toàn bộ mỗi thay đổi có thể quá tốn; với một bảng cấu hình vài trăm mục cập nhật mỗi giờ, cách này có thể rất hợp lý. Hãy đo kích thước snapshot, tần suất cập nhật, số reader đồng thời, độ trễ đọc và thời gian giữ phiên bản cũ.

### Độ mới dữ liệu là một phần của hợp đồng

Nếu writer chỉ công bố sau mỗi 100 cập nhật, reader có thể thấy trạng thái trễ tối đa một số sự kiện hoặc khoảng thời gian tùy thiết kế. Ảnh chụp vẫn nhất quán, nhưng **nhất quán không đồng nghĩa mới nhất**. API quan trọng có thể cần phiên bản/`updatedAt`, cơ chế chờ đến một version nhất định hoặc một đường đọc đồng bộ mạnh hơn.

## 9. Double buffering và snapshot theo tick trong ECS

Trong **Entity Component System (ECS)**, nhiều system đọc `Position` và `Velocity` của các entity, còn Movement System cập nhật tọa độ. Nếu Render System vừa đọc `Position` vừa có worker khác ghi tọa độ mới lên cùng buffer không đồng bộ, có nguy cơ đọc trạng thái nửa cũ nửa mới.

Một giải pháp là **double buffering**:

```text
Tick N:
    Buffer A (read-only): Position tại thời điểm đầu tick
    Buffer B (writer-owned): Position đang được tính cho tick N+1

    Các system đọc A; worker ghi B ở những vùng được phân công.
    Khi tất cả tác vụ ghi B hoàn tất, kiểm tra tính nhất quán.

Điểm đồng bộ:
    Công bố B là snapshot mới.

Tick N+1:
    Các reader mới dùng B.
    Buffer A chỉ được tái dùng khi không còn reader dùng nó.
```

Điểm tinh tế nằm ở câu cuối: **có hai buffer không có nghĩa là luôn an toàn để hoán đổi rồi ngay lập tức ghi đè buffer cũ**. Nếu reader của tick N vẫn đang đọc A, writer dùng A làm buffer ghi cho tick N+2 sẽ gây data race. Cần rào đồng bộ giữa các pha, bộ đếm vòng đời/ownership, nhiều hơn hai buffer khi cần hoặc cơ chế tương đương.

Trong một vòng xử lý theo khối AoSoA, mỗi worker có thể ghi những block riêng trong buffer B, tránh ghi cùng một phần tử. Việc sửa `std::vector` container (resize, reallocation) từ nhiều worker vẫn phải được điều phối; chia vùng phần tử độc lập không cấp quyền tự do thay đổi cấu trúc chung của container.

Khi dùng **SoA** (`x[]`, `y[]`, `vx[]`, `vy[]`), hãy công bố **một snapshot chứa toàn bộ các cột tương ứng** thay vì thay từng con trỏ cột độc lập tại các thời điểm khác nhau. Nếu chỉ thay `x` trước rồi `y` sau, reader có thể ghép tọa độ khác version. Trước công bố phải giữ các bất biến: các cột thẳng hàng, cùng số phần tử hợp lệ, entity ID cùng lane/chỉ số và dữ liệu nguồn đã được chuẩn hóa.

## 10. Batch, SIMD và tính cục bộ: snapshot không tự tối ưu mọi thứ

Một snapshot có thể chứa dữ liệu theo **AoS**, **SoA** hoặc **AoSoA**. Việc chọn bố trí phụ thuộc thao tác chính:

- **AoS:** thuận tiện khi một phép xử lý đọc nhiều trường của một entity/bản ghi.
- **SoA:** thường phù hợp khi nhiều phép tính quét cùng một cột số; có thể tận dụng truy cập liên tục và khả năng SIMD trong điều kiện phù hợp.
- **AoSoA:** chia khối với các mảng theo cột để xử lý theo tile, nhưng phải bảo đảm lane hợp lệ và ánh xạ component cùng entity.
- **Batch processing:** nhiều thay đổi có thể được tính trên bản cũ rồi công bố một bản mới, giảm tần suất snapshot; đổi lại có latency và quy tắc hợp nhất sự kiện.

**Ảnh chụp bất biến giúp reader có đầu vào ổn định**, qua đó dễ chia công việc đọc giữa các luồng hoặc chạy các phép phân tích song song. Tuy nhiên, compiler có SIMD hay không còn phụ thuộc tính độc lập giữa các iteration, aliasing, kiểu dữ liệu, nhánh, bộ nhớ và số học. Một snapshot dạng `vector` các đối tượng chứa chuỗi không tự chuyển thành dữ liệu liên tục phù hợp với SIMD.

Lưu ý **false sharing**: hai luồng ghi những biến riêng biệt nhưng nằm trên cùng cache line vẫn có thể tranh chấp cache giữa CPU. Ghi vào các block tách biệt, lựa chọn padding/căn chỉnh hoặc xử lý theo pha có thể cải thiện tình hình, nhưng lại tăng bộ nhớ và cần đo trên hệ thống thật. Snapshot reader không sửa dữ liệu nên giảm một số dạng xung đột ghi, nhưng không làm biến mất mọi chi phí bộ nhớ đệm, reference counting và phân bổ.

## 11. Tách phép biến đổi thuần khỏi bước công bố

Trong DOP, có thể mô tả quy trình theo hai lớp:

```text
Input command + snapshot S0
          |
          v
Hàm biến đổi: decide(S0, command)
          |
          +----> Từ chối nếu vi phạm hợp đồng
          |
          v
Snapshot S1 hoàn chỉnh (chưa công bố)
          |
          v
Kiểm soát writer: mutex / CAS / single writer
          |
          v
Atomic publish S1 (release)
          |
          v
Reader load S1 (acquire) và xử lý read-only
```

Phần **biến đổi** có thể dễ kiểm thử với đầu vào/đầu ra là giá trị. Phần **công bố** là tác vụ ảnh hưởng trạng thái dùng chung, cần đồng bộ và quản lý vòng đời. Điều này giúp một hàm nghiệp vụ được dùng trong chế độ đơn luồng, chạy mô phỏng, unit test hay worker đa luồng mà không gắn trực tiếp phép tính vào primitive đồng bộ.

Trong hệ thống yêu cầu throughput cao, không nhất thiết phải materialize một bản sao đối tượng đầy đủ để thực hiện từng phép tính. Có thể cập nhật một buffer có quyền sở hữu riêng hoặc cấu trúc bất biến chia sẻ phần không đổi. Ranh giới khái niệm *tính xong rồi công bố* vẫn hữu ích, kể cả khi code tối ưu hòa hai bước trong một pipeline theo khối có đồng bộ rõ.

**Không nhầm snapshot trong bộ nhớ với giao dịch cơ sở dữ liệu:** công bố một con trỏ không làm thao tác SQL, file hay message broker trở thành atomic cùng con trỏ. Nếu cần đảm bảo “dữ liệu lưu và sự kiện được phát cùng nhau”, hãy dùng giao dịch/outbox hoặc một giao thức hạ tầng tương ứng. Safe publication giải quyết việc chia sẻ **trạng thái trong tiến trình**, không thay toàn bộ giải pháp nhất quán phân tán.

## 12. Các mức bảo đảm nhất quán phải được nói rõ

| Yêu cầu của người tiêu thụ | Snapshot có thể đáp ứng như thế nào? | Điều còn phải thiết kế |
|---|---|---|
| **Mỗi lượt đọc tự nhất quán** | Reader giữ một pointer tới phiên bản hoàn chỉnh. | Không giữ dữ liệu con có thể sửa ngoài luồng. |
| **Có thể đọc song song** | Nhiều reader cùng giữ ảnh chụp immutable. | Quản lý vòng đời/thu hồi và chi phí truy cập atomic. |
| **Không mất cập nhật giữa writer** | Dùng mutex hoặc CAS có retry tính lại. | Tránh lost update; đảm bảo nghiệp vụ và idempotency. |
| **Đọc phiên bản mới nhất tại một mốc** | Load ở thời điểm phù hợp hoặc chờ tới version yêu cầu. | Quy định “mới nhất” và quan hệ với các sự kiện ngoài tiến trình. |
| **Đọc nhất quán qua nhiều nguồn** | Cần snapshot/transaction ở cấp hệ thống tương ứng. | Atomic pointer của một process không đủ cho CSDL + cache + broker. |
| **Không vượt ngân sách bộ nhớ** | Giới hạn tần suất công bố/bộ nhớ phiên bản. | Reader chậm, snapshot lớn, cơ chế reclamation. |

Một reader có thể thấy phiên bản 10 trong khi reader khác đã thấy 11. Đó là hành vi bình thường của mô hình snapshot: mỗi reader dùng một **phiên bản nhất quán**, nhưng các reader không bị ép bắt đầu trên cùng một phiên bản. Nếu phép tính cần so sánh nhiều phần dữ liệu, hãy **load một snapshot một lần rồi dùng nhất quán nó**; không load lại pointer trước khi đọc từng trường nếu các lần load có thể thấy phiên bản khác.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Gán con trỏ thường giữa các thread | Data race/hành vi không xác định trong C++. | Dùng atomic hoặc khóa theo giao thức công bố. |
| Nghĩ `volatile` thay thế memory order | Không có bảo đảm đồng bộ luồng cần thiết. | Dùng `std::atomic`, mutex hoặc primitive có quan hệ happens-before. |
| Công bố pointer rồi tiếp tục sửa object | Reader có thể gặp data race/dữ liệu nửa xây dựng. | Xây xong trước publish, bảo đảm immutable sau đó. |
| Có `const Snapshot` nhưng chứa pointer tới dữ liệu mutable | Bất biến chỉ nông, dữ liệu con vẫn bị sửa. | Deep immutable hoặc chia sẻ theo quyền sở hữu được kiểm soát. |
| Thay từng cột/trường bằng atomic riêng | Reader có thể thấy các trường khác phiên bản. | Công bố một root snapshot nhất quán. |
| Hai writer dùng atomic store không phối hợp | Lost update dù pointer thay nguyên tử. | Mutex writer, CAS retry hoặc single-writer queue. |
| Hủy snapshot cũ ngay sau publish | Reader giữ pointer cũ có thể use-after-free. | `shared_ptr`, epoch/RCU/hazard protocol đúng. |
| Tưởng `shared_ptr` luôn lock-free | Có thể có khóa bên trong và chi phí refcount. | Benchmark theo thư viện chuẩn và workload. |
| Hoán đổi hai buffer rồi ghi ngay buffer cũ | Reader cũ có thể còn đang sử dụng nó. | Barrier và quản lý vòng đời trước tái sử dụng. |
| Snapshot bằng copy toàn bộ ở mỗi sự kiện | O(n) mỗi cập nhật, bộ nhớ đỉnh cao. | Batch, COW, chia sẻ cấu trúc hoặc phương án đồng bộ khác. |
| Dùng snapshot để thay transaction/outbox | Dữ liệu ngoài tiến trình có thể không nhất quán. | Thiết kế giao dịch và sự kiện ở ranh giới hạ tầng. |

## 14. Cách kiểm thử và đo đạc thiết kế

Với snapshot đa luồng, cần kiểm tra cả **tính đúng** và **chi phí vận hành**.

### Kiểm thử về dữ liệu và đồng thời

1. **Bất biến một phiên bản:** `completedCount` bằng số bản ghi `completed` trong chính phiên bản đó; `version` tăng theo chính sách.
2. **Không sửa phiên bản cũ:** lấy S0, công bố S1 và kiểm tra toàn bộ giá trị của S0 vẫn giữ nguyên.
3. **Nhiều writer:** phát các lệnh độc lập đồng thời, bảo đảm không mất cập nhật và version tăng đúng sau mỗi lần thành công.
4. **Reader dài:** giữ S0 qua nhiều lần publish và xác minh nó vẫn sống, đọc được; thả nó rồi kiểm tra bộ nhớ được thu hồi theo vòng đời dự kiến.
5. **Đọc snapshot đồng nhất:** load một pointer và kiểm tra các trường tương ứng cùng version; thử nhiều reader và writer trên dữ liệu biến thiên.
6. **Trường hợp lỗi:** lệnh sai hợp đồng, thất bại cấp phát, xung đột CAS, retry, phiên bản đã cũ hoặc vượt ngưỡng bộ nhớ.
7. **Truy cập sâu:** nếu snapshot chứa cấu trúc lồng nhau/`shared_ptr`, kiểm tra không có writer nào sửa dữ liệu con sau publish.

Với C++, **ThreadSanitizer (TSan)** hoặc công cụ phân tích concurrency có thể giúp phát hiện data race trên các đường chạy được kiểm thử. Chúng không chứng minh toàn bộ chương trình đúng với mọi lịch thread; vẫn cần thiết kế synchronization rõ và kiểm tra chuyên biệt lost update, nhất quán phiên bản. `assert()` trong đoạn ví dụ là kiểm tra minh họa, không thay thế kiểm thử tự động.

### Đo hiệu năng trên tải thật

| Chỉ số | Vì sao quan trọng |
|---|---|
| Độ trễ `load` ở p50/p95/p99 | Đường đọc có thực sự nhẹ hơn giải pháp dùng shared mutex? |
| Thời gian xây/copy snapshot | Chi phí có tăng theo số bản ghi và độ sâu object không? |
| Thông lượng writer | Mutex/CAS có thành điểm nghẽn khi nhiều writer tranh cập nhật? |
| Bộ nhớ đỉnh và số snapshot còn sống | Reader chậm có giữ nhiều phiên bản lớn không? |
| Tần suất cấp phát và refcount | Chi phí `shared_ptr`, allocator, COW và garbage collection ở runtime tương ứng. |
| Độ trễ nhìn thấy dữ liệu mới | Chính sách publish theo batch có đáp ứng hợp đồng độ mới không? |
| Chi phí SoA/AoSoA/SIMD | Tối ưu đọc/cập nhật có lớn hơn chi phí chuyển đổi và công bố không? |

Không có một chiến lược luôn tối ưu. Ví dụ, cấu hình **đọc rất nhiều, cập nhật cấu hình vài lần mỗi ngày** có thể phù hợp với snapshot bất biến; hệ thống **mỗi phần tử thay đổi hàng nghìn lần mỗi giây** có thể cần buffer theo pha, dữ liệu chia vùng hay cấu trúc có quyền sở hữu riêng. Benchmark phải đo **độ trễ đầu cuối và tài nguyên thực tế**, không chỉ một phép atomic load.

## 15. Bài tập vận dụng

Một ứng dụng mô phỏng có **1 triệu entity**. Movement System tạo tọa độ mới mỗi tick, Render System đọc tọa độ, còn Statistics System tính tốc độ trung bình. Dữ liệu vị trí/vận tốc được lưu dưới dạng SoA hoặc AoSoA; đồng thời một thread quản trị thỉnh thoảng cập nhật bảng cấu hình.

1. Vì sao việc Render đọc trực tiếp `Position` trong lúc Movement ghi tại chỗ không đồng bộ là nguy hiểm? Bất biến nào có thể bị vi phạm ngay cả khi không crash?
2. Thiết kế hai buffer A/B theo tick. Hãy chỉ rõ **khi nào** B được công bố và **khi nào** A mới có thể được tái sử dụng an toàn; vì sao đổi con trỏ không đủ nếu reader còn đang giữ A?
3. Tạo cấu trúc `Snapshot { version, positions, velocities }`. Nếu `positions` và `velocities` nằm trong hai con trỏ cột riêng, làm sao để reader không thấy hai cột khác phiên bản?
4. Nếu hai writer cùng đọc S10 và tạo S11A/S11B, tại sao atomic store không tránh mất cập nhật? Hãy đề xuất mutex hoặc CAS với bước tính lại.
5. Nếu bảng cấu hình chỉ cập nhật mỗi giờ, so sánh `atomic<shared_ptr<const Config>>` với `shared_mutex`. Những chỉ số nào cần đo để chọn?
6. Nếu một reader giữ S5 rất lâu và writer đã công bố đến S100, chi phí bộ nhớ có thể tăng thế nào? Cơ chế vòng đời nào bảo vệ reader nhưng vẫn cho phép thu hồi bản cũ?
7. Nếu phiên bản mới đổi một thuộc tính nhỏ trong một triệu entity, sao chép toàn bộ snapshot mỗi tick có hợp lý không? Hãy đề xuất batch, copy-on-write, structural sharing hoặc phân vùng ownership và nêu đánh đổi tính nhất quán.

**Ghi nhớ:** **Ảnh chụp bất biến** cho nhiều luồng đọc một phiên bản dữ liệu ổn định; **công bố an toàn** bảo đảm phiên bản ấy được xây dựng đầy đủ trước khi reader quan sát. Release/acquire hoặc primitive đồng bộ tương đương bảo vệ ranh giới công bố; quản lý vòng đời giữ snapshot cũ hợp lệ; mutex/CAS/single writer ngăn mất cập nhật giữa các writer. Trong DOP, hãy tách tính toán khỏi công bố, giữ hợp đồng và quyền sở hữu dữ liệu rõ ràng, rồi cân bằng chi phí sao chép, tính cục bộ, batch và SIMD bằng phép đo thực tế.
