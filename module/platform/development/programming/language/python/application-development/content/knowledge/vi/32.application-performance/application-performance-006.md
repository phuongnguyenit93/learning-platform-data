# Lựa chọn cache và tránh giữ dữ liệu quá lớn trong process

> **Trọng tâm bài học:** Chọn phạm vi cache, biểu diễn dữ liệu và ngân sách bộ nhớ phù hợp cho ứng dụng Python nhiều worker. **Nguyên tắc cốt lõi:** Cache phải có giới hạn, có vòng đời rõ ràng và có thể tái tạo từ nguồn; LRU quyết định lấy chỗ còn TTL quyết định tuổi thọ, không cơ chế nào tự bảo đảm tổng RAM an toàn.

## Mục tiêu học tập

- Phân biệt cache theo request, trong process, dùng chung và trường hợp không nên cache.
- Tính trần payload theo số mục, kích thước từng mục và số worker; tách phần này khỏi RAM thực tế.
- Thiết kế hợp đồng cache gồm phạm vi khóa, vòng đời, giới hạn và chính sách khi đầy.
- Lần theo hit, miss và eviction của một cache LRU trên fixture công khai rất nhỏ.
- Kiểm chứng lựa chọn TTL, cách dọn dữ liệu và hành vi khi cache rỗng mà không dựa vào thử tải.

Cache lưu một kết quả có thể tạo lại để lần sử dụng sau bớt công việc. Trong ứng dụng Python, lợi ích đó phải được đổi bằng bộ nhớ, thời gian quản lý cache và độ trễ cập nhật dữ liệu. Một cache làm giảm số lần truy vấn nhưng khiến các worker vượt giới hạn RAM vẫn là một thiết kế thất bại.

Bài này tập trung vào cache của ứng dụng: từ công cụ dòng lệnh đến API chạy bằng WSGI hoặc ASGI và tác vụ nền. Mục tiêu là chọn đúng nơi lưu, xác định dữ liệu được phép giữ và đặt giới hạn có thể giải thích được. Không dùng cache làm nguồn dữ liệu duy nhất.

## 1. Trước khi chọn thư viện, viết hợp đồng cache

Một đề xuất cache cần trả lời được các câu sau:

| Câu hỏi | Nội dung phải xác định |
| --- | --- |
| Lưu cái gì? | Một bản tóm tắt nhỏ, kết quả tính toán hay toàn bộ tài liệu? |
| Vì sao đáng lưu? | Công việc gốc tốn bao nhiêu và có được lặp lại không? |
| Ai dùng chung? | Một lần gọi, một request, một process hay nhiều máy? |
| Đúng trong bao lâu? | Dữ liệu bất biến theo phiên bản hay được phép cũ tối đa một khoảng thời gian? |
| Giữ tối đa bao nhiêu? | Số mục, dung lượng mỗi mục, tổng dung lượng và giới hạn độ dài khóa |
| Khi đầy thì làm gì? | Loại mục nào, hoặc không nhận thêm mục nào? |
| Khi mất cache thì sao? | Đọc lại nguồn trong giới hạn tài nguyên đã thiết kế |
| Làm sao biết có ích? | Hit/miss, bộ nhớ, thời gian xử lý và tính đúng của kết quả |

**Hit** là tìm thấy kết quả còn hợp lệ. **Miss** là không có kết quả dùng được, kể cả khi mục cũ đã hết hạn. **Eviction** là loại mục để lấy chỗ. **Invalidation** là làm mất hiệu lực vì dữ liệu hoặc quy tắc đã thay đổi. Ba việc hết hạn, loại để lấy chỗ và vô hiệu hóa không thay thế cho nhau.

Ví dụ hợp đồng hợp lý: “Mỗi worker lưu các nhãn danh mục công khai của một phiên bản phát hành, tối đa 256 mục; mỗi payload không quá 96 KiB; không lưu đối tượng ORM; kết quả bất biến trong phiên bản đó; loại mục ít được dùng gần đây nhất khi đầy.” Hợp đồng này còn cần ngân sách cho khóa và cấu trúc quản lý, không chỉ payload.

## 2. Cache ở phạm vi nhỏ nhất đáp ứng nhu cầu

| Nơi giữ | Phù hợp khi | Điều phải chấp nhận |
| --- | --- | --- |
| Biến cục bộ hoặc bộ nhớ theo request | Cùng một phép tính bị lặp trong một lần xử lý | Không tái sử dụng giữa các request; phải giải phóng tham chiếu sau khi xử lý |
| Cache trong process | Kết quả nhỏ, được gọi lại nhiều lần, không cần chia sẻ giữa worker | Mỗi process có vòng đời và ngân sách riêng |
| Cache dùng chung như Redis hoặc Memcached | Nhiều worker cần cùng kết quả, hoặc muốn tách bộ nhớ cache khỏi worker | Có độ trễ mạng, serialization, vận hành, lỗi kết nối và ngân sách phía server |
| Không cache kết quả | Dữ liệu hiếm khi được đọc lại, rất lớn, hoặc không chấp nhận dữ liệu cũ | Tối ưu truy vấn, phân trang, streaming hoặc thuật toán trước |

Một CLI chỉ xử lý mỗi tệp một lần thường ít hưởng lợi từ cache tồn tại suốt process. Một tác vụ nền duyệt nhiều lô có thể chỉ cần bộ nhớ dùng lại trong từng lô rồi bỏ. Không dùng một từ điển toàn cục chỉ vì dễ truy cập.

Với nhiều worker, một biến ở cấp module không trở thành kho chia sẻ. Ví dụ, backend local-memory của Django 5.2 là cache riêng của từng process. Không dùng việc cùng tên cấu hình để suy ra các process đọc cùng dữ liệu. [Tài liệu Django: local-memory caching](https://docs.djangoproject.com/en/5.2/topics/cache/#local-memory-caching).

Nếu mỗi process có thể giữ tối đa `B` byte cache và có `W` process, dự trù tổng cache riêng theo `W × B`. Không dựa vào khả năng chia sẻ trang bộ nhớ lúc khởi động để cam kết rằng một cache có thay đổi sẽ luôn chỉ tốn một bản. Tăng số worker cũng là thay đổi ngân sách bộ nhớ, không chỉ thay đổi mức song song.

Chỉ thêm nhiều tầng cache khi đã có bằng chứng cần thiết. Cache cục bộ đặt trước cache dùng chung tạo thêm một bản dữ liệu và thêm một nơi cần hết hạn hoặc vô hiệu hóa.

### Sơ đồ quyết định phạm vi và chính sách

```mermaid
flowchart TD
    A["Xác định kết quả và mức dùng lại"] --> B{"Có lợi ích dùng lại rõ ràng?"}
    B -->|Không| C["Không cache; giảm dữ liệu trung gian"]
    B -->|Có| D{"Chỉ dùng lại trong một request hoặc lô?"}
    D -->|Có| E["Giữ cục bộ; bỏ ở cuối phạm vi"]
    D -->|Không| F{"Nhiều worker cần cùng bản kết quả?"}
    F -->|Có| G["Cân nhắc cache dùng chung và ngân sách server"]
    F -->|Không| H["Cân nhắc cache riêng mỗi process"]
    E --> I["Đặt trần mục, payload, khóa và dự phòng"]
    G --> I
    H --> I
    I --> J["Chọn vòng đời: phiên bản, TTL hoặc vô hiệu hóa"]
    J --> K["Chọn eviction; kiểm tra miss và trường hợp biên"]
```

Đây là thứ tự ra quyết định, không phải yêu cầu phải có cache. Nếu không đặt được trần hoặc không bảo đảm độ mới ở bước cuối, quay lại phương án đọc nguồn có giới hạn thay vì cố giữ dữ liệu trong process.

## 3. Tính ngân sách trước, chọn giới hạn sau

### 3.1 Số mục không phải số byte

Một cache chứa 128 mục nghe có vẻ nhỏ. Nếu mỗi kết quả là 2 MiB, riêng payload có thể đạt:

```text
128 × 2 MiB = 256 MiB mỗi worker
4 worker × 256 MiB = 1.024 MiB payload
```

Đó chưa phải RAM của cả ứng dụng. Khóa, tuple đối số, bảng băm, thông tin thứ tự truy cập, thời hạn và các đối tượng con đều có thể chiếm chỗ. Trong lúc tạo kết quả mới, bản dữ liệu gốc, đối tượng đã giải mã và bản đã serialize còn có thể cùng tồn tại.

Một dự toán hữu ích là:

```text
RAM dự trù
  = phần dùng chung/tiến trình quản lý và dự phòng
  + số worker × (nền của worker + đỉnh tạm thời + cache của worker)

cache của worker
  = payload + khóa + cấu trúc quản lý + phần phụ trội của đối tượng
```

Đây là mô hình lập kế hoạch, không phải phép đo RSS chính xác. Bộ nhớ được chia sẻ cần được diễn giải đúng khi đọc số liệu hệ điều hành.

### 3.2 Ví dụ phân bổ có đơn vị rõ ràng

Giả sử một **bài toán thiết kế giả định**, không phải số đo của thư viện:

- Giới hạn bộ nhớ cho toàn bộ nhóm process ứng dụng: 1.024 MiB.
- Có 4 worker; phần nền không gồm cache là 120 MiB mỗi worker.
- Dành 48 MiB mỗi worker cho dữ liệu tạm của công việc đang xử lý.
- Dành riêng 160 MiB cho tiến trình quản lý và khoảng dự phòng.

Ngân sách còn lại cho tất cả cache là:

```text
1.024 - 4 × 120 - 4 × 48 - 160 = 192 MiB
192 / 4 = 48 MiB cache mỗi worker
```

Có thể bắt đầu thiết kế với trần payload 24 MiB mỗi worker và dành 24 MiB còn lại cho khóa, cấu trúc cache và phần phụ trội. Nếu chọn tối đa 256 mục, mỗi payload tối đa 96 KiB thì:

```text
256 × 96 KiB = 24.576 KiB = 24 MiB
```

Phần 24 MiB phụ trội là **khoản phân bổ cần xác nhận bằng đo đạc**, không phải hệ số bảo đảm của Python. Nếu đo thực tế vượt phần đã dành, phải giảm số mục, giảm kích thước, thay biểu diễn hoặc bỏ cache. Với mục có kích thước rất khác nhau, bộ đếm dung lượng payload thường sử dụng ngân sách tốt hơn chỉ giới hạn số mục.

Cần đồng thời hạn chế số khóa và độ dài khóa. Nếu chỉ cộng `len(value)`, hàng loạt giá trị rất ngắn vẫn tạo ra nhiều khóa và nhiều đối tượng quản lý. Không đặt ngân sách payload bằng toàn bộ giới hạn RAM của worker.

## 4. Chọn dữ liệu để giữ, không giữ cả đồ thị đối tượng

Ưu tiên một kết quả nhỏ, bất biến và độc lập với tài nguyên đang mở. Ví dụ: mã và nhãn công khai, các số tổng hợp, tuple nhỏ hoặc bytes đã serialize. Không mặc nhiên coi serialization là giảm dung lượng; nó có thể tạo thêm bản sao và có chi phí giải mã.

Các kiểu giữ dữ liệu dễ gây vấn đề:

| Đang định lưu | Vì sao cần xem lại | Lựa chọn gọn hơn |
| --- | --- | --- |
| Toàn bộ tập kết quả truy vấn | Giữ nhiều hàng không được dùng; có thể kéo theo quan hệ và trạng thái ORM | Chỉ lấy cột cần thiết, phân trang hoặc cache bản tổng hợp |
| Request, response có tài nguyên mở, session cơ sở dữ liệu | Gắn cache với vòng đời tài nguyên và các tham chiếu không cần thiết | Trích xuất kết quả thuần dữ liệu rồi đóng tài nguyên đúng lúc |
| DataFrame hoặc danh sách rất lớn | Một mục đã đủ chiếm phần lớn ngân sách; thao tác chuyển đổi tạo đỉnh tạm thời | Xử lý theo lô, tính tổng hợp hoặc dùng tệp kết quả có vòng đời riêng |
| Đối tượng mutable dùng chung | Một nơi sửa có thể làm kết quả của nơi khác thay đổi | Dùng biểu diễn bất biến; nếu sao chép thì tính cả chi phí bản sao |
| Generator, cursor hoặc coroutine đang chạy | Mang trạng thái tiêu thụ hoặc trạng thái thực thi | Cache kết quả nhỏ đã hoàn tất, không cache đối tượng thực thi |

Một cache không tăng số mục vẫn có thể giữ nhiều RAM hơn nếu từng giá trị mutable tiếp tục lớn lên. Ràng buộc kích thước phải áp dụng cho biểu diễn được giữ thật sự. Giới hạn sau khi đã tạo một tài liệu khổng lồ chỉ hạn chế lượng được giữ lâu, không xóa được đỉnh RAM lúc tạo tài liệu đó. Với dữ liệu lớn, giảm lượng đọc và lượng tạo ngay từ nguồn.

Ngoài cache, kiểm tra cả danh sách kết quả, biến toàn cục, lịch sử chẩn đoán và closure đang giữ cùng đối tượng. Xóa một tham chiếu không làm các tham chiếu khác tự biến mất.

## 5. LRU, TTL và vô hiệu hóa giải quyết các việc khác nhau

- **LRU, least recently used:** khi thiếu chỗ, ưu tiên bỏ mục lâu không được truy cập nhất. Phù hợp với giả định rằng dữ liệu vừa dùng có khả năng sớm được dùng lại. LRU không nói kết quả còn đúng hay đã cũ.
- **TTL, time to live:** quy định tuổi thọ của mục. TTL không tự đặt trần số mục hoặc trần tổng byte được giữ trong khoảng tuổi thọ đó.
- **Vô hiệu hóa theo thay đổi:** xóa mục hoặc đổi phiên bản khóa khi nguồn dữ liệu thay đổi. Cần xác định thay đổi có hiệu lực ở những process nào và từ thời điểm nào.

Với dữ liệu bất biến theo phiên bản phát hành, LRU có trần kích thước và khóa mang phiên bản có thể đủ. Với bản tóm tắt được phép cũ 30 giây, có thể chọn cache vừa có TTL vừa có giới hạn dung lượng. Với dữ liệu phải phản ánh thay đổi ngay, không lấy TTL dài làm lời hứa nhất quán; có thể quyết định đọc nguồn trực tiếp.

TTL cũng cần được diễn giải theo luồng dữ liệu: nếu chính nguồn đọc đã chậm cập nhật, tuổi dữ liệu cuối cùng có thể lớn hơn TTL của cache. Thời gian tính kết quả và thời điểm bắt đầu tính hạn cũng ảnh hưởng cam kết độ mới.

### Công cụ Python nên cân nhắc

`functools.lru_cache(maxsize=N)` giới hạn số mục, không giới hạn byte và không có TTL tích hợp. Cache giữ tham chiếu tới đối số và kết quả; cache một method còn có thể giữ `self`. `functools.cache` và `lru_cache(maxsize=None)` không có trần số mục. Tính thread-safe của cấu trúc không bảo đảm phép tính chỉ diễn ra một lần khi nhiều lời gọi cùng miss. [Tài liệu Python 3.12: functools](https://docs.python.org/3.12/library/functools.html#functools.lru_cache).

Nếu cần TTL trong process, `cachetools.TTLCache` là một lựa chọn cần đánh giá. Với phiên bản 6.2.6, `getsizeof` mặc định đếm mỗi giá trị là 1; có thể cung cấp cách tính riêng, nhưng kích thước chỉ được tính lúc chèn. Mục hết hạn có thể vẫn giữ bộ nhớ đến thao tác dọn sau đó; có API `expire()`. Các lớp cache này không tự thread-safe. [Tài liệu cachetools 6.2.6](https://cachetools.readthedocs.io/en/v6.2.6/index.html).

Vì vậy, khi chọn thư viện có TTL, phải ghi cả chính sách dọn mục hết hạn trong giai đoạn ít ghi, cách đồng bộ truy cập và đơn vị mà `maxsize` thực sự đếm. Không mặc định một tham số tên “size” là trần RAM.

Với cache dùng chung, ngân sách ở server là một phần khác của thiết kế. Redis có `maxmemory` và các chính sách eviction; một số bộ đệm không được tính vào phần bộ nhớ dùng để quyết định eviction. Không diễn giải `maxmemory` là trần RSS tuyệt đối. Bài này chỉ so sánh lựa chọn, không cần dựng hoặc truy cập server. [Tài liệu Redis: key eviction](https://redis.io/docs/latest/develop/reference/eviction/).

## 6. Khóa cache phải diễn tả đầy đủ một kết quả

Hai lời gọi được dùng chung khóa chỉ khi được phép dùng chung kết quả. Có thể mô tả khóa logic như sau:

```text
(loại_kết_quả, phiên_bản_cách_tính, phạm_vi_dữ_liệu,
 ngôn_ngữ, tham_số_đã_chuẩn_hóa)
```

Không phải kết quả nào cũng cần mọi thành phần. Một nhãn công khai có thể không phụ thuộc người dùng. Một kết quả phụ thuộc tổ chức phải có phạm vi tổ chức và chỉ được tra sau khi xác định quyền truy cập hiện tại. Cache kết quả không thay thế kiểm tra quyền. Bài thực hành bên dưới chỉ có dữ liệu công khai giả lập, không có thông tin tài khoản.

Các quyết định cần ghi rõ:

1. **Namespace:** hai loại phép tính khác nhau không dùng chung khóa logic chỉ vì cùng một mã đối tượng.
2. **Phiên bản:** khi đổi schema hoặc cách tính, khóa mới không được đọc nhầm định dạng cũ. Đổi phiên bản không tự giải phóng mục phiên bản cũ; vẫn cần eviction hoặc dọn hết hạn.
3. **Chuẩn hóa:** ngôn ngữ và mã định danh đi qua một quy ước duy nhất trước khi tạo khóa. Chỉ chuẩn hóa những khác biệt thật sự không đổi ý nghĩa nghiệp vụ.
4. **Kích thước:** dùng các thành phần định danh nhỏ có miền giá trị được kiểm soát. Không đưa cả request, toàn bộ nội dung tài liệu hoặc đối tượng ORM vào khóa.
5. **Tuổi thọ:** khóa đúng vẫn có thể trỏ tới một kết quả đã quá cũ. Thiết kế phạm vi khóa và thiết kế độ mới là hai việc riêng.

Giữ định nghĩa khóa gần lớp truy cập cache để các bên gọi không tự ghép khóa theo nhiều quy tắc. Với cache dùng chung, định dạng khóa cần ổn định giữa process và phiên bản ứng dụng.

## 7. Sản phẩm mẫu: LRU cục bộ rất nhỏ cho nhãn bất biến

Ví dụ minh họa Python 3.12 dưới đây chỉ dùng thư viện chuẩn và ba nhãn giả lập do ứng dụng sở hữu. Không có mạng, cơ sở dữ liệu, thông tin bí mật hoặc dữ liệu thật. Đây là mã để phân tích chính sách; các kết quả bên dưới là suy luận từ mã, không phải báo cáo benchmark.

### Hợp đồng của ví dụ

- Cache thuộc một hàm tạo nhãn, riêng trong một process.
- Dataset `demo-v1` bất biến trong vòng đời process; chỉ hỗ trợ ngôn ngữ `vi`.
- Tối đa 2 mục, mỗi payload `bytes` không quá 16 byte: trần payload là 32 byte.
- Khóa chỉ dùng phiên bản, ngôn ngữ và một trong ba mã ngắn của fixture. Namespace do hàm cache riêng xác định.
- Khi đầy, loại theo LRU. Không có TTL vì fixture bất biến. Khi bỏ dataset này hoặc kết thúc công việc, xóa cache; process kết thúc cũng kết thúc vòng đời cache.
- 32 byte không bao gồm khóa, đối tượng `bytes` và cấu trúc LRU. Đây không phải cam kết tổng RAM là 32 byte.

```python
from functools import lru_cache

DATASET_VERSION = "demo-v1"
MAX_ITEMS = 2
MAX_PAYLOAD_BYTES = 16

# Fixture cong khai, nho, khong thay doi trong vi du.
LABELS = {"P1": "But", "P2": "Vo", "P3": "Tay"}


@lru_cache(maxsize=MAX_ITEMS)
def _cached_label(version: str, locale: str, product_id: str) -> bytes:
    # Cac doi so nay cung la pham vi cua cache key.
    if version != DATASET_VERSION or locale != "vi":
        raise ValueError("Unsupported fixture scope")
    name = LABELS[product_id]
    payload = f"{product_id}:{name}".encode("ascii")
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise ValueError("Fixture payload exceeds its contract")
    return payload


def label(product_id: str) -> bytes:
    # Chi ba ma fixture duoc phep di vao ham cache.
    if product_id not in LABELS:
        raise ValueError("Unknown fixture product")
    return _cached_label(DATASET_VERSION, "vi", product_id)


_cached_label.cache_clear()
assert label("P1") == b"P1:But"  # miss
assert label("P2") == b"P2:Vo"   # miss
assert label("P1") == b"P1:But"  # hit; P2 tro thanh muc LRU
assert label("P3") == b"P3:Tay"  # miss; loai P2
print(_cached_label.cache_info())

_cached_label.cache_clear()
print(_cached_label.cache_info())
```

Kết quả dự kiến khi đoạn mã được đọc như một lượt xử lý độc lập:

```text
CacheInfo(hits=1, misses=3, maxsize=2, currsize=2)
CacheInfo(hits=0, misses=0, maxsize=2, currsize=0)
```

`cache_info()` cung cấp các bộ đếm và `cache_clear()` xóa cache, đặt lại thống kê theo API của thư viện chuẩn. [Tài liệu Python 3.12: lru_cache](https://docs.python.org/3.12/library/functools.html#functools.lru_cache).

Ở trạng thái trước khi xóa, hai payload là `b"P1:But"` và `b"P3:Tay"`, tổng cộng 12 byte nội dung. Con số này nhỏ hơn trần thiết kế 32 byte, nhưng vẫn không phải toàn bộ bộ nhớ cache. Fixture nguồn gồm ba nhãn cũng còn tồn tại riêng.

Ví dụ cố ý nhỏ để thấy chính sách, không chứng minh rằng cache một phép ghép chuỗi ngắn sẽ nhanh hơn tính lại. Việc giới hạn 2 mục chỉ trở thành giới hạn payload nhờ có thêm hợp đồng 16 byte mỗi mục và miền khóa cố định. Nếu thay nội dung hàm bằng việc trả toàn bộ tệp, lập luận này không còn đúng.

Không sửa `LABELS` trong khi tiếp tục dùng cùng phiên bản. Nếu chuyển sang dữ liệu thay đổi theo cơ sở dữ liệu, phải thiết kế lại độ mới, giới hạn dữ liệu đọc và invalidation; không chỉ thay phần thân hàm rồi giữ nguyên mọi giả định.

### Phân tích thiết kế và nhánh ngoại lệ

1. **Phạm vi nhỏ, không cần hạ tầng:** Ba nhãn công khai là đầu vào duy nhất; một hàm có cache riêng đủ diễn tả namespace. Không thêm cache dùng chung vì ví dụ không có yêu cầu chia sẻ giữa process.
2. **Hai ràng buộc bổ sung cho nhau:** `maxsize=2` chỉ giới hạn số mục; kiểm tra payload tối đa 16 byte và miền ba khóa ngắn mới cho phép lập luận về trần payload 32 byte. Vẫn cần khoản riêng cho đối tượng và metadata.
3. **Độ mới dựa vào bất biến:** `demo-v1` và `vi` là thành phần khóa; không có TTL vì dữ liệu của phiên bản không đổi. Việc xóa cuối lượt tạo ranh giới vòng đời, đồng thời đặt lại bộ đếm nên không dùng thống kê sau xóa để suy ra hit ratio trước đó.
4. **Đầu ra độc lập với trạng thái cache:** Giá trị `bytes` bất biến tránh việc bên gọi sửa nội dung đang được giữ. Miss tạo lại cùng nhãn; eviction chỉ làm mất cơ hội dùng lại, không làm mất dữ liệu nguồn.

**Nhánh biên để đọc mã, không cần thực thi:** Nếu bên gọi đưa `P9`, hàm `label()` phát sinh `ValueError("Unknown fixture product")` trước khi gọi hàm được trang trí. Không có mục `P9` được giữ và các bộ đếm cache không đổi. Nếu một phiên bản fixture mới có payload vượt 16 byte, kiểm tra trong hàm sẽ từ chối thay vì âm thầm giữ mục lớn; giới hạn này không loại bỏ phần bộ nhớ tạm đã dùng để tạo payload. Không sửa fixture bất biến đang dùng để thử nhánh đó.

## 8. Tích hợp vào ứng dụng mà không kéo dài vòng đời ngoài ý muốn

### Với CLI và tác vụ nền

Chọn ranh giới sở hữu rõ: một lệnh, một tệp hay một lô công việc. Nếu cache chỉ giúp trong một lô, xóa sau lô thay vì giữ cả lịch sử của tiến trình chạy lâu. Không lưu toàn bộ kết quả từng lô vào một danh sách khác rồi kỳ vọng xóa cache sẽ trả lại bộ nhớ.

Tác vụ có nhiều bộ tham số hiếm khi lặp lại thường không có tập làm việc “nóng” ổn định. Trong trường hợp đó, giảm dữ liệu trung gian và xử lý từng phần có thể có lợi hơn cache.

### Với WSGI, ASGI và nhiều worker

Cache trong process có thể mất toàn bộ khi worker được thay thế. Đường đọc nguồn phải đúng ngay cả khi cache rỗng. Nếu có nhiều worker, việc xóa cache trong một process không tự xóa các bản ở process còn lại.

Phân biệt ba vấn đề:

- Đồng bộ cấu trúc dữ liệu khi nhiều thread hoặc task truy cập.
- Tránh tạo lại cùng một kết quả đồng thời khi cùng miss.
- Hạn chế tổng số công việc và tổng bộ nhớ tạm đang tồn tại.

Một khóa đồng bộ cache không tự giải quyết cả ba. Trong ASGI, không đặt công việc I/O đồng bộ chặn lâu vào luồng xử lý chỉ vì đã bọc nó bằng cache. Chọn API cache phù hợp với mô hình thực thi và cache giá trị đã hoàn tất, không cache coroutine.

Với dữ liệu cập nhật, có thể dùng khóa phiên bản hoặc TTL phù hợp mức chấp nhận dữ liệu cũ. Nếu yêu cầu nhiều worker nhìn thấy cùng dữ liệu mới, cần một chiến lược phối hợp thực sự hoặc bỏ cache ở đoạn yêu cầu nhất quán đó. Ghi rõ hành vi khi cache dùng chung không sẵn sàng: timeout có giới hạn, lỗi có kiểm soát hoặc đọc nguồn trong ngân sách đã cho. Không để đường dự phòng âm thầm đọc toàn bộ dữ liệu lớn vào RAM.

## 9. Đọc đúng số liệu, tránh tối ưu dựa trên một con số

### 9.1 Các chỉ số cần phân biệt

| Chỉ số | Trả lời câu hỏi | Không tự chứng minh được |
| --- | --- | --- |
| Hit ratio = hit / (hit + miss) | Bao nhiêu lần tra dùng được cache? | Mỗi hit tiết kiệm được nhiều thời gian |
| Số mục | Cache có đạt trần entry không? | Tổng RAM đã an toàn |
| Tổng byte payload | Nội dung được giữ có nằm trong ngân sách không? | Khóa, metadata và bộ nhớ tạm đã được tính hết |
| Tuổi dữ liệu | Kết quả có đúng cam kết độ mới không? | Hệ thống nguồn không chậm cập nhật |
| Bộ nhớ process/container | Ứng dụng tiến gần giới hạn đến đâu? | Phần tăng chắc chắn do cache |
| Độ trễ có/không cache | Người dùng thực sự được lợi không? | Kết quả nghiệp vụ vẫn đúng trong mọi trường hợp |

Tỷ lệ hit 100% cho một phép tính rẻ có thể không đáng giữ cache. Tỷ lệ hit cao vẫn có thể đi kèm những miss rất đắt. Đọc cả độ trễ ở các phân vị và ngân sách RAM, không chỉ lấy trung bình.

Một mô hình chi phí giả định đơn giản:

```text
E[thời gian] = chi phí tra
             + (1 - tỷ lệ hit) × (chi phí nguồn + chi phí lưu)
```

Nếu tra tốn 0,15 ms, nguồn tốn 8 ms, lưu tốn 0,05 ms và hit ratio là 0,8, mô hình cho `0,15 + 0,2 × 8,05 = 1,76 ms`. Đây là phép tính minh họa, không phải số đo Python, Redis hay ứng dụng thật; cũng không suy ra được p95 từ nó.

### 9.2 Bộ đếm payload, Python allocation và RSS không đồng nhất

`sys.getsizeof()` chỉ tính bộ nhớ trực tiếp của đối tượng, không tự cộng tất cả đối tượng mà nó tham chiếu. Đo một `dict` không đồng nghĩa đã đo cả đồ thị các giá trị trong dict. Cộng kích thước đệ quy cũng cần tránh tính lặp đối tượng dùng chung. [Tài liệu Python 3.12: sys.getsizeof](https://docs.python.org/3.12/library/sys.html#sys.getsizeof).

`tracemalloc` theo dõi các cấp phát bộ nhớ Python và cho phép so sánh snapshot; `get_traced_memory()` trả về mức hiện tại và mức đỉnh của phần được theo dõi. Đây không phải số đo toàn bộ bộ nhớ resident của process. Bản thân theo dõi cũng có chi phí. [Tài liệu Python 3.12: tracemalloc](https://docs.python.org/3.12/library/tracemalloc.html).

Khi điều tra trong môi trường kiểm thử do mình sở hữu, đối chiếu thống kê cache, cấp phát Python và số liệu process/container trên cùng ranh giới công việc. Không cần tạo dữ liệu khổng lồ hoặc phát tải vào hệ thống thật để học các khái niệm này.

Sau khi loại mục hoặc xóa cache, đối tượng có thể còn được nơi khác giữ. Ngay cả khi đối tượng đã được giải phóng, không nên dùng yêu cầu “RSS phải giảm đúng bằng tổng payload ngay lập tức” làm tiêu chí duy nhất. Kiểm tra tham chiếu và khả năng tái sử dụng bộ nhớ, đồng thời phân biệt bộ nhớ còn sống với bộ nhớ tạm ở đỉnh xử lý.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đặt `lru_cache(maxsize=128)` rồi coi RAM đã bị chặn ở một mức byte cố định | `maxsize` đếm mục; một payload lớn vẫn có thể chiếm phần lớn RAM | Đặt thêm trần payload từng mục, giới hạn khóa và dự toán phụ trội; ví dụ `2 mục × 16 byte` chỉ là trần payload 32 byte |
| Chỉ đặt TTL 20 giây, không giới hạn dung lượng | Trong 20 giây vẫn có thể giữ nhiều mục; hết hạn logic chưa chắc đã dọn bộ nhớ ngay | Kết hợp trần mục/byte với TTL và quy định thao tác hoặc thời điểm dọn mục hết hạn |
| Dùng LRU cho dữ liệu thay đổi rồi coi mọi hit đều mới | LRU theo lịch sử truy cập, không biết nguồn đã đổi | Ghi mức chấp nhận dữ liệu cũ; dùng TTL, phiên bản hoặc invalidation phù hợp; bỏ cache nếu không đáp ứng độ mới |
| Nhân số worker nhưng giữ nguyên dự toán một bản cache | Cache local-memory riêng mỗi process làm tổng ngân sách tăng | Tính lại `W × B`, cộng nền worker và đỉnh tạm; giảm trần mỗi process khi tăng worker |
| Cache đối tượng ORM hoặc danh sách mutable rồi tiếp tục bổ sung phần tử | Giữ thêm đồ thị tham chiếu và kích thước có thể tăng sau khi chèn | Trích xuất tuple/bytes nhỏ, bất biến; không giữ session hay request cùng kết quả |
| Dùng `functools.cache` cho miền khóa tiếp tục tăng | Không có eviction theo số mục nên dữ liệu cũ tiếp tục được giữ | Chọn cache có trần hữu hạn và ranh giới xóa theo lô; nếu hầu như không có lần đọc lại thì bỏ cache |
| Xóa cache rồi kết luận rò rỉ vì RSS không giảm đúng số byte payload | Còn tham chiếu khác hoặc bộ cấp phát giữ vùng nhớ để tái sử dụng; RSS và payload không cùng đại lượng | Kiểm tra nơi còn giữ đối tượng, thống kê cache và cấp phát Python; tách bộ nhớ còn sống khỏi đỉnh tạm, không suy luận từ RSS đơn lẻ |

## Bài thực hành

Chỉ dùng dữ kiện trên giấy và fixture nhỏ trong bài, không mở mạng, không dùng dữ liệu thật, không tạo thử tải.

### Đề bài

1. Một cache LRU giới hạn 64 mục, mỗi payload không quá 32 KiB. Tính trần payload mỗi worker và tổng cho 3 worker. Nêu hai thành phần bộ nhớ chưa nằm trong kết quả.
2. Trong ví dụ nhãn, sau chuỗi `P1, P2, P1, P3` và trước lệnh xóa cuối, lời gọi `P2` tiếp theo là hit hay miss? Cache giữ những mã nào sau lời gọi đó? Giả sử cache ban đầu rỗng, có trần 2 mục, mọi mục còn hợp lệ. Lập bảng cho cả năm lời gọi gồm hit/miss và thứ tự LRU → MRU sau mỗi lần; không chạy mã.
3. Một bản tóm tắt có thể thay đổi và được phép cũ tối đa 20 giây tính từ một nguồn cập nhật tức thời. Chỉ đặt LRU 100 mục có đủ không? Cần làm rõ thêm những điều gì trước khi chọn TTL? Với fixture giấy chỉ có một bản tóm tắt công khai: đọc và chèn tức thời tại `t=0`, TTL là 20 giây, quy ước hết hạn khi `t >= 20`. Ghi quyết định hit/miss ở `t=19` và `t=20` khi không có invalidation sớm; không giả định có lượt làm mới giữa hai mốc.
4. Cùng một mã tài liệu nhưng có kết quả khác nhau theo tổ chức và ngôn ngữ. Hãy viết cấu trúc khóa logic phù hợp; không dùng tên người, nội dung tài liệu hoặc thông tin đăng nhập.
5. Một tác vụ nền chỉ dùng một kết quả lớn đúng một lần. Chọn cache trong process hay xử lý theo phần? Giải thích bằng vòng đời và khả năng dùng lại. Để mô tả phương án trên giấy, dùng fixture 12 bản ghi công khai giả lập, mỗi bản ghi có giá trị `1`, đọc từng nhóm tối đa 3 bản ghi để tính tổng. Đầu ra cần có lựa chọn cache/không cache, tổng cuối cùng, số bản ghi tối đa được giữ trong nhóm và thời điểm bỏ tham chiếu của nhóm; không tạo dữ liệu lớn.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. `64 × 32 KiB = 2 MiB` mỗi worker; `3 × 2 MiB = 6 MiB` payload. Khóa và cấu trúc quản lý chưa được tính; dữ liệu tạm lúc tạo kết quả cũng là ngân sách riêng.
2. Miss, vì `P2` đã bị loại. Trước lời gọi này `P1` là mục lâu không dùng hơn `P3`, nên sau khi chèn lại `P2`, cache giữ `P3` và `P2`. Bảng thứ tự sau từng lần đọc:

   | Lần | Mã | Kết quả | LRU → MRU |
   | --- | --- | --- | --- |
   | 1 | P1 | Miss | P1 |
   | 2 | P2 | Miss | P1, P2 |
   | 3 | P1 | Hit | P2, P1 |
   | 4 | P3 | Miss; loại P2 | P1, P3 |
   | 5 | P2 | Miss; loại P1 | P3, P2 |

3. Chưa đủ: LRU chỉ quyết định lấy chỗ. Cần thống nhất điểm bắt đầu tính tuổi, thời gian tạo kết quả, cách dọn mục hết hạn, invalidation khi cần và giới hạn byte. TTL phải phù hợp cả đường đọc và cam kết nghiệp vụ, không chọn theo thói quen. Với quy ước của fixture, `t=19` là hit, `t=20` là miss do hết hạn; hit tại giây 19 không tự gia hạn TTL tính từ lúc chèn. Không dùng khả năng mục vẫn còn chiếm bộ nhớ để kết luận nó vẫn hợp lệ.
4. Ví dụ `(loai_ket_qua, phien_ban, ma_to_chuc, ngon_ngu, ma_tai_lieu)`. Phải xác định phạm vi được truy cập trước khi đọc cache; khóa không phải cơ chế cấp quyền.
5. Ưu tiên xử lý theo phần và không giữ kết quả dài hạn. Không có lần dùng lại để bù chi phí cache; cần khống chế cả bộ nhớ tạm, không chỉ số mục được lưu. Fixture cho tổng `12`; xử lý 4 nhóm, mỗi nhóm tối đa 3 bản ghi, chỉ giữ tổng cộng dồn và nhóm hiện tại. Sau khi cộng một nhóm, bỏ tham chiếu tới nhóm trước khi nhận nhóm tiếp theo; không tích lũy các nhóm vào danh sách lịch sử. Giới hạn 3 bản ghi không phải số đo byte, nhưng thể hiện vòng đời cần có.

</details>

## Câu hỏi tự kiểm tra

1. TTL, eviction và invalidation khác nhau ở quyết định nào? Vì sao một mục vừa được truy cập vẫn có thể hết hạn?
2. Khi nào cache theo request phù hợp hơn cache toàn process, dù không tái sử dụng giữa các request?
3. Vì sao chuyển một kết quả sang `bytes` chưa đủ chứng minh rằng cache tiết kiệm RAM?
4. Hai worker cùng dùng một cấu hình local-memory có tự chia sẻ nội dung và thao tác xóa không? Điều này ảnh hưởng thế nào đến dự toán bộ nhớ?
5. Nếu một bảng tổng hợp có hit ratio cao nhưng phép tính nguồn rất rẻ, cần so sánh gì trước khi quyết định giữ cache?
6. `cache_clear()` đã chạy và `currsize=0`; vì sao vẫn chưa thể kết luận RSS sẽ giảm ngay bằng lượng payload vừa bỏ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. TTL quyết định thời hạn dùng được; eviction lấy chỗ khi chạm giới hạn; invalidation bỏ hiệu lực khi nguồn/quy tắc đổi. Với TTL cố định từ lúc chèn, việc truy cập gần đây không đổi thời hạn nên mục vừa được dùng vẫn có thể hết hạn ngay sau đó.
2. Khi cùng kết quả chỉ bị dùng lặp trong một lần xử lý. Giữ theo request loại được phép tính lặp đó mà không cần quản lý dữ liệu cũ và bộ nhớ tồn tại suốt process.
3. Cần tính cả kích thước biểu diễn mới, khóa, metadata, bản nguồn còn giữ và đỉnh lúc serialize. `bytes` bất biến hữu ích cho tính ổn định nhưng không tự bảo đảm nhỏ hơn biểu diễn nguồn.
4. Không; mỗi process có bản riêng và lệnh xóa chỉ tác động bản đó. Ngân sách cache riêng phải tính theo số worker, không theo số tên cấu hình.
5. So độ trễ và chi phí RAM/quản lý có và không cache, đồng thời kiểm tra tính đúng và độ mới. Nhiều hit chỉ có ý nghĩa khi phần công việc tiết kiệm đủ bù các chi phí này.
6. `currsize` chỉ nói không còn mục trong cache đó. Đối tượng có thể còn tham chiếu ngoài cache và vùng nhớ đã giải phóng có thể được bộ cấp phát giữ lại; RSS không phải bộ đếm payload đang được cache sở hữu.

</details>

## Checklist trước khi xuất bản

- [ ] Hợp đồng ghi rõ dữ liệu nào được cache, phạm vi dùng lại và nguồn để tái tạo khi miss.
- [ ] Quyết định cache/không cache có lý do từ khả năng dùng lại, không chỉ từ sự tiện lợi của biến toàn cục.
- [ ] Có trần số mục, độ dài khóa, payload từng mục hoặc tổng payload phù hợp; ghi rõ đơn vị của mỗi trần.
- [ ] Ngân sách nhân đủ số worker và còn phần riêng cho nền process, khóa, metadata, đỉnh tạm và dự phòng.
- [ ] Kết quả giữ lâu là dữ liệu nhỏ, độc lập với request, session, cursor và coroutine đang chạy.
- [ ] Vòng đời nêu rõ bất biến theo phiên bản hay dữ liệu có TTL; điểm bắt đầu tính tuổi và mốc hết hạn được xác định.
- [ ] Chính sách khi đầy phân biệt rõ với dọn mục hết hạn và invalidation khi nguồn đổi.
- [ ] Khóa chứa đủ các thành phần thực sự ảnh hưởng kết quả, dùng định danh ngắn thay cho toàn bộ tài liệu.
- [ ] Có bảng suy luận đúng cho cache rỗng, hit, miss, eviction và trường hợp đầu vào ngoài miền fixture.
- [ ] Có ranh giới xóa hoặc bỏ cache khi hết request/lô/phiên bản, không còn danh sách phụ giữ toàn bộ kết quả.
- [ ] Nhận định hiệu năng phân biệt số liệu đo với phép tính giả định; không đồng nhất payload, cấp phát Python và RSS.
- [ ] Phần thực hành chỉ dùng giấy và fixture công khai rất nhỏ; không mở dịch vụ, tạo dữ liệu lớn hay phát tải.

## Kết luận

Một lựa chọn cache tốt phải ghi được bốn điều: **phạm vi dùng chung, ngân sách bộ nhớ, vòng đời dữ liệu và phạm vi khóa**. Chọn biểu diễn nhỏ trước, rồi mới chọn LRU, TTL hoặc cache dùng chung. Giới hạn số mục chỉ đủ khi kích thước và khóa cũng được kiểm soát. Cache có thể xóa được, tái tạo được và đo được mới phù hợp cho một ứng dụng Python chạy lâu dài.

## Tài liệu tham khảo

1. [Python 3.12: functools.lru_cache](https://docs.python.org/3.12/library/functools.html#functools.lru_cache)  
   Tra giới hạn theo số mục, tham chiếu được giữ, `cache_info()` và `cache_clear()` dùng trong sản phẩm mẫu.
2. [cachetools 6.2.6: Cache và TTLCache](https://cachetools.readthedocs.io/en/v6.2.6/index.html)  
   Tra đơn vị `getsizeof`, thời điểm tính kích thước, TTL, `expire()` và yêu cầu đồng bộ truy cập.
3. [Django 5.2: Local-memory caching](https://docs.djangoproject.com/en/5.2/topics/cache/#local-memory-caching)  
   Đối chiếu phạm vi riêng từng process khi chọn cache trong ứng dụng nhiều worker.
4. [Python 3.12: sys.getsizeof](https://docs.python.org/3.12/library/sys.html#sys.getsizeof)  
   Tra giới hạn của phép đo trực tiếp một đối tượng so với toàn bộ đồ thị tham chiếu.
5. [Python 3.12: tracemalloc](https://docs.python.org/3.12/library/tracemalloc.html)  
   Tra cấp phát Python, snapshot và bộ nhớ hiện tại/đỉnh để phân biệt với RSS.
6. [Redis: Key eviction](https://redis.io/docs/latest/develop/reference/eviction/)  
   Tra `maxmemory`, chính sách loại khóa và phần bộ nhớ cần dự toán thêm khi cân nhắc cache dùng chung.
