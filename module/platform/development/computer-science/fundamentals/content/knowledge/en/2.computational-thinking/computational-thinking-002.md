# Nhận diện mẫu và tái sử dụng cách giải cho những bài toán tương tự

Trong tư duy tính toán, **nhận diện mẫu** (*pattern recognition*) là khả năng phát hiện những điểm chung có ý nghĩa giữa nhiều bài toán, bộ dữ liệu hoặc chuỗi thao tác. Khi điểm chung đó đủ rõ, ta có thể **tái sử dụng một cách giải đã hiểu** thay vì xây dựng lại mọi thứ từ đầu. Điều cần tái sử dụng là *cấu trúc logic của lời giải*, không nhất thiết là cùng một đoạn mã hay một lời giải giống hệt về chi tiết.

Ví dụ, một hệ thống học tập muốn đếm số lượt truy cập của từng bài học; một cửa hàng muốn đếm số đơn hàng theo trạng thái; một máy chủ muốn đếm lỗi theo mã phản hồi HTTP. Ba nghiệp vụ khác nhau, nhưng đều chứa cùng mẫu: **duyệt từng bản ghi → lấy khóa phân nhóm → tăng bộ đếm tương ứng**. Nhận ra mẫu này giúp ta dùng chung cách tư duy, cấu trúc dữ liệu và phép kiểm thử.

Bài học thuộc chương **Tư duy tính toán** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Khả năng nhận diện mẫu kết nối tư duy tính toán với biểu diễn dữ liệu, logic, thuật toán, cấu trúc dữ liệu, độ phức tạp; đồng thời giúp giải thích vì sao một số cách giải xuất hiện lặp lại trong ứng dụng, hệ điều hành, mạng và cơ sở dữ liệu.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

- Phân biệt sự giống nhau ở bề mặt với sự tương đồng về **cấu trúc bài toán**.
- Mô tả một mẫu bằng đầu vào, đầu ra, quan hệ cần duy trì, điều kiện áp dụng và độ phức tạp.
- Ánh xạ bài toán mới về mẫu quen thuộc như **đếm theo khóa**, **tìm kiếm trên điều kiện đơn điệu** hoặc **duyệt đồ thị**.
- Tái sử dụng lời giải dưới dạng thuật toán, hàm, cấu trúc dữ liệu hoặc quy trình kiểm thử, đồng thời chỉ ra phần cần điều chỉnh.
- Tìm phản ví dụ để phát hiện trường hợp việc áp dụng một mẫu là sai.

## 2. Mẫu trong bài toán là gì?

Một **mẫu** là một cấu trúc, quan hệ hoặc quy luật lặp lại đủ ổn định để có thể dự đoán, xử lý hoặc giải quyết theo cùng một nguyên lý.

Có thể nhận diện mẫu ở nhiều mức:

| Mức quan sát | Câu hỏi nhận diện | Ví dụ |
|---|---|---|
| Mẫu dữ liệu | Những bản ghi có chung hình dạng hoặc thuộc tính nào? | Log mạng cùng gồm thời điểm, mã trạng thái, địa chỉ nguồn. |
| Mẫu thao tác | Những bước nào lặp lại với từng phần tử? | Đọc bản ghi, trích khóa, cập nhật tổng. |
| Mẫu quan hệ | Các đối tượng liên hệ với nhau theo cấu trúc gì? | Trạm mạng và đường kết nối tạo thành đồ thị. |
| Mẫu điều kiện | Có quy luật nào giúp loại bỏ nhiều khả năng? | Nếu một mức sức chứa đã đủ, mọi mức lớn hơn cũng đủ. |

**Giống bề mặt chưa đủ để dùng chung giải thuật.** Hai bài toán đều có “danh sách số” nhưng một bài toán cần tìm giá trị lớn nhất, bài khác cần tìm tổng đoạn liên tiếp lớn nhất. Chúng dùng chung kiểu dữ liệu đầu vào, nhưng mục tiêu, trạng thái trung gian và cách giải có thể khác hẳn.

Ngược lại, tên miền nghiệp vụ khác nhau vẫn có thể dùng chung một mẫu:

- Tìm số lần một từ xuất hiện trong văn bản.
- Tìm số lượng sản phẩm thuộc mỗi danh mục.
- Tìm số lần mỗi mã lỗi xuất hiện trong nhật ký hệ thống.

Chúng đều là bài toán **tính tần suất theo khóa**.

### 2.1. Dấu hiệu nhận diện mẫu có ích

Một điểm chung thường đáng xem xét khi:

1. Có thể mô tả bằng cùng **kiểu đầu vào và yêu cầu đầu ra** sau khi bỏ chi tiết nghiệp vụ.
2. Cùng một **bất biến** hoặc quy tắc cập nhật làm cho lời giải đúng.
3. Các **giả định quan trọng** giống nhau, chẳng hạn dữ liệu đã sắp xếp, trọng số không âm hoặc quan hệ kết nối không có hướng.
4. Cách giải có **chi phí tính toán** chấp nhận được ở cả hai ngữ cảnh.

*Bất biến* (*invariant*) là tính chất được duy trì trong quá trình chạy thuật toán. Chẳng hạn, khi đếm sự kiện, sau khi xử lý một tiền tố dữ liệu, bộ đếm của mỗi khóa phải bằng số lần khóa đó xuất hiện trong tiền tố ấy. Đây là lý do logic quan trọng hơn sự giống nhau về tên biến hay màn hình giao diện.

## 3. Từ bài toán cụ thể đến một mẫu có thể tái sử dụng

Một cách làm thực dụng là viết lại mỗi bài toán theo cùng khung:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Đầu vào | Có những đối tượng nào? Chúng đã được sắp xếp hay có thể thiếu, trùng lặp? |
| Đầu ra | Cần trả về số lượng, danh sách, quyết định đúng/sai hay phương án tối ưu? |
| Quan hệ cốt lõi | Cần đếm, so sánh, gom nhóm, tìm đường hay chọn phương án? |
| Ràng buộc | Giới hạn số phần tử, miền giá trị, bộ nhớ, thời gian, thứ tự xử lý là gì? |
| Bất biến/điều kiện đúng | Trong suốt quá trình giải, tính chất nào phải luôn đúng? |
| Trường hợp biên | Điều gì xảy ra khi rỗng, trùng, chỉ có một phần tử, dữ liệu rất lớn? |

Lấy ví dụ:

> “Đếm số lỗi theo mã HTTP trong một ngày.”

Có thể trừu tượng hóa thành:

> “Với một dãy bản ghi, trích từ mỗi bản ghi một khóa và tính số lần xuất hiện của từng khóa.”

Khi thay “mã HTTP” bằng “loại bài học” hoặc “trạng thái đơn hàng”, **mẫu giữ nguyên**, chỉ thay cách trích khóa và ý nghĩa kết quả. Quá trình chuyển từ mô tả cụ thể sang cấu trúc chung này là **trừu tượng hóa**; nhận ra rằng nhiều tình huống chia sẻ cấu trúc đó là **nhận diện mẫu**. Hai kỹ năng bổ trợ nhau nhưng không đồng nghĩa.

## 4. Ví dụ 1: Tái sử dụng mẫu đếm theo khóa

### 4.1. Giải một bài toán cụ thể

Giả sử đầu vào là các loại sự kiện của nền tảng học tập:

```text
["view", "complete", "view", "start", "view", "complete"]
```

Đầu ra mong muốn:

```text
{"view": 3, "complete": 2, "start": 1}
```

Cách giải dễ hiểu là duyệt dãy một lần, dùng một bảng ánh xạ (*dictionary/hash map*) từ khóa sự kiện đến số lần xuất hiện:

```python
def dem_theo_loai(su_kien: list[str]) -> dict[str, int]:
    dem: dict[str, int] = {}

    for loai in su_kien:
        dem[loai] = dem.get(loai, 0) + 1

    return dem


du_lieu = ["view", "complete", "view", "start", "view", "complete"]
print(dem_theo_loai(du_lieu))
# {'view': 3, 'complete': 2, 'start': 1}
```

Sau khi xử lý `i` phần tử đầu tiên, `dem[k]` chính là số lần khóa `k` xuất hiện trong `i` phần tử đó. Mỗi vòng lặp chỉ làm tăng đúng một bộ đếm, vì thế bất biến tiếp tục được bảo toàn. Khi duyệt xong, kết quả chính là tần suất của toàn bộ dữ liệu.

Với `n` bản ghi và `k` khóa phân biệt, thời gian **trung bình** là `O(n)` khi các thao tác tra cứu/cập nhật bảng băm có chi phí trung bình `O(1)`; bộ nhớ phụ là `O(k)`. Đây không phải bảo đảm `O(1)` cho mọi thao tác và mọi trường hợp băm.

### 4.2. Từ giải pháp riêng sang công cụ tái sử dụng

Bước tiếp theo là đưa quy tắc **trích khóa** thành tham số của hàm:

```python
from collections.abc import Callable, Iterable
from typing import Hashable, TypeVar

T = TypeVar("T")


def dem_theo_khoa(
    ban_ghi: Iterable[T],
    lay_khoa: Callable[[T], Hashable],
) -> dict[Hashable, int]:
    ket_qua: dict[Hashable, int] = {}

    for muc in ban_ghi:
        khoa = lay_khoa(muc)
        ket_qua[khoa] = ket_qua.get(khoa, 0) + 1

    return ket_qua


don_hang = [
    {"id": 101, "status": "new"},
    {"id": 102, "status": "paid"},
    {"id": 103, "status": "new"},
]

print(dem_theo_khoa(don_hang, lambda don: don["status"]))
# {'new': 2, 'paid': 1}
```

Nhờ tách phần ổn định và phần thay đổi, hàm có thể dùng cho nhiều loại bản ghi. **Điều kiện áp dụng:** giá trị do `lay_khoa` trả về phải dùng được làm khóa từ điển (kiểu *hashable*, ví dụ chuỗi, số hoặc tuple chứa các phần tử hashable).

Không nên tổng quát hóa quá sớm. Nếu chỉ có một trường hợp sử dụng, hàm đơn giản có thể dễ hiểu hơn. Khi gặp nhiều tình huống thực sự cùng một mẫu, việc trừu tượng hóa mới giảm trùng lặp một cách có cơ sở.

### 4.3. Những trường hợp “gần giống” nhưng cần sửa lời giải

- **Đếm số người dùng duy nhất:** không thể chỉ tăng bộ đếm cho mọi sự kiện; cần xác định khóa định danh người dùng và cơ chế loại trùng, thường là tập hợp (*set*).
- **Đếm theo cửa sổ 5 phút:** phải đưa thời gian vào phép phân nhóm hoặc duy trì trạng thái của cửa sổ.
- **Đếm trên dữ liệu quá lớn để lưu trong RAM:** có thể cần xử lý theo luồng, chia nhóm hoặc đẩy phép tổng hợp xuống cơ sở dữ liệu.
- **Nhiều tiến trình cập nhật cùng một bộ đếm:** cần giải quyết truy cập đồng thời; tính đúng đắn của thuật toán đơn luồng không tự bảo đảm tính đúng đắn khi nhiều luồng cập nhật trạng thái chung.

Điểm quyết định là: **mẫu “đếm theo khóa” vẫn hữu ích, nhưng không được bỏ qua những ràng buộc đã đổi**.

## 5. Ví dụ 2: Nhận diện điều kiện đơn điệu để tìm đáp án tối ưu

Mẫu không chỉ nằm ở thao tác lặp mà còn có thể nằm trong **quan hệ đúng/sai của các phương án**.

### 5.1. Bài toán giao hàng

Có các kiện hàng với trọng lượng theo thứ tự:

```text
[3, 2, 2, 4, 1, 4]
```

Mỗi ngày xe chở một nhóm **liên tiếp** các kiện hàng; không đổi thứ tự. Hãy tìm **sức chứa nhỏ nhất** để chuyển hết hàng trong **không quá 3 ngày**.

Đây là bài toán tối ưu giá trị nhỏ nhất. Thử từng mức sức chứa là khả thi về mặt ý tưởng nhưng tốn thời gian nếu miền giá trị rộng.

Hãy đổi góc nhìn: với mức sức chứa `C` đã cho, ta có thể kiểm tra *liệu chuyển xong trong không quá 3 ngày hay không*. Gọi phép kiểm tra đó là `du_suc_chua(C)`.

Nếu `C` đủ sức chở hết trong 3 ngày, thì mọi mức `C' ≥ C` cũng đủ. Tính chất “một khi đúng thì các giá trị lớn hơn đều đúng” gọi là **tính đơn điệu của điều kiện khả thi**.

Do đó dải sức chứa có dạng:

```text
Không đủ | Không đủ | ... | Không đủ | Đủ | Đủ | Đủ | ...
                                            ^
                                   Ngưỡng nhỏ nhất
```

Đó chính là dấu hiệu của mẫu **tìm kiếm nhị phân trên đáp án** (*binary search on the answer*).

### 5.2. Triển khai

```python
def so_ngay_can(trong_luong: list[int], suc_chua: int) -> int:
    ngay = 1
    tai_hien_tai = 0

    for kien in trong_luong:
        if kien > suc_chua:
            raise ValueError("Sức chứa không thể nhỏ hơn trọng lượng một kiện")

        if tai_hien_tai + kien <= suc_chua:
            tai_hien_tai += kien
        else:
            ngay += 1
            tai_hien_tai = kien

    return ngay


def suc_chua_nho_nhat(trong_luong: list[int], gioi_han_ngay: int) -> int:
    if not trong_luong or gioi_han_ngay < 1:
        raise ValueError("Cần có kiện hàng và số ngày hợp lệ")
    if any(kien < 0 for kien in trong_luong):
        raise ValueError("Trọng lượng phải không âm")

    trai = max(trong_luong)
    phai = sum(trong_luong)

    while trai < phai:
        giua = (trai + phai) // 2

        if so_ngay_can(trong_luong, giua) <= gioi_han_ngay:
            phai = giua
        else:
            trai = giua + 1

    return trai


print(suc_chua_nho_nhat([3, 2, 2, 4, 1, 4], 3))
# 6
```

- **Cận dưới:** sức chứa phải ít nhất bằng kiện nặng nhất.
- **Cận trên:** tổng trọng lượng luôn đủ để chở tất cả trong một ngày.
- **Phép kiểm tra:** tham lam chất các kiện liên tiếp cho đến khi kiện kế tiếp vượt sức chứa, rồi chuyển sang ngày mới. Với các trọng lượng không âm, cách này dùng ít ngày nhất cho mức sức chứa đã cố định.
- **Bất biến của tìm kiếm:** ngưỡng khả thi nhỏ nhất luôn nằm trong đoạn [`trai`, `phai`]. Nếu `giua` đủ, giữ nửa trái; nếu không đủ, bỏ cả các giá trị không lớn hơn `giua`.

Kết quả là `6`: có thể chia thành `[3, 2]`, `[2, 4]` và `[1, 4]`. Với sức chứa `5`, cần ít nhất 4 ngày.

Với `n` kiện hàng, mỗi lần kiểm tra tốn `O(n)`; số lần kiểm tra tăng theo logarit kích thước khoảng giá trị. Tổng thời gian là `O(n log(S − M + 2))`, với `S` là tổng trọng lượng và `M` là trọng lượng lớn nhất; biểu thức này cũng bao gồm trường hợp khoảng tìm kiếm chỉ có một giá trị. Bộ nhớ phụ cho quá trình kiểm tra/tìm kiếm là `O(1)`, ngoài dữ liệu đầu vào.

### 5.3. Cách nhận ra mẫu trong một bài toán khác

Giả sử một dịch vụ cần xác định **số máy chủ nhỏ nhất** để xử lý lưu lượng không vượt quá thời gian mục tiêu. Có thể xuất hiện cùng mẫu nếu ta xây dựng được điều kiện:

> “Với `k` máy chủ, hệ thống có đáp ứng thời gian mục tiêu không?”

Để tái sử dụng tìm kiếm nhị phân, phải **chứng minh hoặc thiết lập được** rằng khi `k` máy chủ đáp ứng mục tiêu thì `k + 1` máy chủ cũng đáp ứng, trong mô hình đang xét. Trong hệ thống thực tế, việc thêm máy chủ đôi khi gây chi phí phối hợp hoặc tắc nghẽn mới; do đó tính đơn điệu không thể mặc nhiên suy ra từ ví dụ giao hàng.

**Bài học:** đừng tìm kiếm nhị phân chỉ vì đầu ra là một con số. Hãy nhận diện và kiểm chứng quy luật đơn điệu trước.

## 6. Ví dụ 3: Cùng cấu trúc đồ thị, khác tên đối tượng

Xét ba tình huống:

1. Tìm số bước ít nhất từ phòng học A đến phòng học B qua các cửa.
2. Tìm số lần chuyển tiếp ít nhất để gói tin đi từ bộ định tuyến nguồn đến đích.
3. Tìm số mối quan hệ trung gian ít nhất giữa hai người trong một mạng kết nối.

Nếu mô hình hóa đối tượng thành **đỉnh** và quan hệ đi được thành **cạnh**, cả ba bài toán đều có thể quy về **đường đi ngắn nhất tính theo số cạnh** trên đồ thị không trọng số.

Trong điều kiện đó, **duyệt theo chiều rộng (BFS)** là một mẫu giải phù hợp:

```python
from collections import deque


def so_buoc_ngan_nhat(do_thi: dict[str, list[str]],
                      bat_dau: str, dich: str) -> int | None:
    hang_doi = deque([(bat_dau, 0)])
    da_tham = {bat_dau}

    while hang_doi:
        dinh, so_buoc = hang_doi.popleft()

        if dinh == dich:
            return so_buoc

        for ke in do_thi.get(dinh, []):
            if ke not in da_tham:
                da_tham.add(ke)
                hang_doi.append((ke, so_buoc + 1))

    return None
```

BFS xét các đỉnh ở khoảng cách 0, rồi 1, rồi 2 cạnh, v.v. Vì vậy, khi đến đích lần đầu, số bước thu được là nhỏ nhất trong đồ thị không trọng số. Thời gian là `O(V + E)` và bộ nhớ là `O(V)` với danh sách kề, trong đó `V` là số đỉnh và `E` là số cạnh.

**Điều kiện cần xem lại:** nếu mỗi đường kết nối có độ trễ khác nhau và mục tiêu là tổng độ trễ nhỏ nhất, đếm số cạnh không còn tương đương với tối ưu chi phí. Với trọng số không âm, có thể cần Dijkstra thay cho BFS; với trọng số âm, lại cần xem xét phương pháp khác và điều kiện chu trình âm. Ta vẫn nhận ra mẫu “đường đi ngắn nhất”, nhưng lựa chọn thuật toán phải dựa trên thuộc tính cạnh.

## 7. Một số mẫu thuật toán thường gặp

Bảng dưới đây là **gợi ý để đặt giả thuyết**, không phải công thức tự động quyết định lời giải.

| Dấu hiệu trong đề bài | Mẫu có thể phù hợp | Điều kiện phải kiểm tra |
|---|---|---|
| Cần thống kê theo loại hoặc tìm bản ghi trùng khóa | Bảng băm / tập hợp | Định nghĩa khóa, quy tắc bằng nhau, chi phí bộ nhớ |
| Cần tìm trên dữ liệu đã sắp xếp | Tìm kiếm nhị phân | Thứ tự đã bảo đảm, cách xử lý phần tử trùng |
| Cần tìm ngưỡng đầu tiên thỏa một điều kiện | Tìm kiếm nhị phân trên đáp án | Điều kiện đúng/sai **đơn điệu** |
| Cần xét những đoạn liên tiếp khi mở rộng/thu hẹp | Cửa sổ trượt (*sliding window*) | Đại lượng có cập nhật được khi dịch biên? Có cần giả định số không âm? |
| Cần phối hợp hai đầu dãy | Hai con trỏ (*two pointers*) | Dữ liệu đã sắp xếp hoặc có quy luật loại trừ lựa chọn? |
| Cần tìm ít bước nhất giữa các trạng thái | BFS | Mỗi chuyển tiếp có cùng chi phí? |
| Cần khám phá tất cả thành phần liên thông | DFS hoặc BFS | Định nghĩa cạnh, hướng kết nối, cách đánh dấu đã thăm |
| Bài toán tối ưu có nhiều bài toán con trùng lặp | Quy hoạch động | Xác định đúng trạng thái, chuyển trạng thái và tính chất bài toán con |
| Dữ liệu có cấu trúc cha–con phân cấp | Duyệt cây / đệ quy | Trường hợp cơ sở, độ sâu, nguy cơ lặp vô hạn khi có chu trình |

Một cách giải có thể kết hợp nhiều mẫu. Chẳng hạn, phân tích nhật ký truy cập có thể **gom nhóm theo người dùng**, **sắp xếp theo thời gian**, rồi dùng **hai con trỏ** để tính số lần truy cập trong một khoảng thời gian di động. Việc phân rã thành các phần nhỏ giúp nhận diện từng mẫu và kết hợp có chủ đích.

## 8. Tái sử dụng cách giải trong hệ thống thực tế

Nhận diện mẫu cũng hữu ích bên ngoài các bài tập thuật toán.

### 8.1. Hệ điều hành: nhiều việc chờ được phục vụ

Một số tác vụ như xử lý yêu cầu, lập lịch công việc hoặc điều phối hàng đợi đều có điểm chung là các **đơn vị công việc** đang chờ tài nguyên. Ta có thể bắt đầu với mẫu hàng đợi:

- Công việc mới được thêm vào một cấu trúc chờ.
- Bộ điều phối chọn công việc theo một chính sách.
- Công việc được xử lý và trạng thái được cập nhật.

Tuy nhiên, FIFO, hàng đợi ưu tiên và lập lịch chia thời gian không tương đương. Mẫu chung giúp nhận ra **cấu trúc trạng thái**, còn mục tiêu như công bằng, độ trễ hay ưu tiên quyết định chính sách cụ thể.

### 8.2. Mạng: nhận diện trạng thái và xử lý lại có kiểm soát

Khi gửi thông điệp qua mạng, có thể gặp mẫu **gửi yêu cầu → chờ xác nhận → xử lý hết hạn → thử lại**. Mẫu này liên quan đến timeout và retry.

Nhưng “thử lại” không bảo đảm tác vụ chỉ được thực hiện một lần. Nếu bên nhận đã xử lý nhưng phản hồi bị mất, phía gửi có thể lặp yêu cầu. Muốn tái sử dụng mẫu an toàn trong nghiệp vụ như thanh toán hoặc tạo đơn, có thể cần **khóa idempotency** và quy tắc nhận diện yêu cầu trùng.

### 8.3. Cơ sở dữ liệu: lọc, nhóm, tổng hợp

Mẫu đếm theo khóa ở phần 4 có thể được thực hiện bằng câu truy vấn:

```sql
SELECT status, COUNT(*) AS so_luong
FROM orders
GROUP BY status;
```

Về mục tiêu logic, đây vẫn là nhóm bản ghi theo `status` và đếm mỗi nhóm. Nhưng cơ sở dữ liệu có các chi tiết cần xét như giá trị `NULL`, chỉ mục, kích thước bảng và kế hoạch thực thi. Tái sử dụng **ý tưởng** không có nghĩa chi phí hoặc kết quả biên sẽ giống hoàn toàn với một từ điển trong chương trình.

Ba ngữ cảnh này cho thấy cùng một tư duy: tìm phần ổn định của cấu trúc xử lý, rồi lựa chọn cơ chế phù hợp với ràng buộc của hệ thống.

## 9. Quy trình nhận diện và tái sử dụng mẫu

Khi gặp một bài toán mới, hãy thực hiện lần lượt:

1. **Xác định mục tiêu chính xác.** Viết rõ đầu vào, đầu ra và tiêu chí đúng. “Nhanh nhất” có thể là ít bước, ít thời gian hay ít tài nguyên; những mục tiêu này khác nhau.
2. **Tạo vài ví dụ nhỏ.** Bao gồm trường hợp điển hình và trường hợp biên: rỗng, trùng lặp, đã sắp xếp, lệch thứ tự hoặc giá trị lớn.
3. **Tìm hành động hoặc quan hệ lặp lại.** Có phải đang đếm theo khóa, thu hẹp một khoảng, duyệt các kết nối hay ghi nhớ kết quả bài toán con?
4. **Phát biểu mẫu theo dạng trừu tượng.** Ví dụ: “Tìm giá trị nguyên nhỏ nhất làm cho hàm điều kiện đơn điệu chuyển sang đúng.”
5. **Đối chiếu các giả định.** Kiểm tra thứ tự, miền giá trị, trọng số, tính đơn điệu, giới hạn bộ nhớ và môi trường đồng thời.
6. **Giải thích vì sao cách giải đúng.** Dùng bất biến, lập luận phản chứng hoặc phân tích trường hợp. Nếu không giải thích được, chưa nên tái sử dụng mù quáng.
7. **Điều chỉnh phần đặc thù.** Có thể thay bộ trích khóa, cách sinh hàng xóm, điều kiện hợp lệ hoặc cách khôi phục kết quả, trong khi giữ phần lõi.
8. **Kiểm thử bằng phản ví dụ.** Tìm đầu vào làm giả định bị phá vỡ; so sánh với lời giải đơn giản trên bộ dữ liệu nhỏ khi có thể.
9. **Đánh giá chi phí.** Xem `n`, miền giá trị và bộ nhớ có khiến giải pháp phù hợp hay không; đo thực tế khi cần.

Có thể mô tả quy trình bằng một chuỗi quyết định:

```text
Bài toán mới
    ↓
Mô tả đầu vào / đầu ra / ràng buộc
    ↓
Nhận ra cấu trúc giống bài toán đã biết?
    ├─ Chưa → Phân rã, thử ví dụ nhỏ, tìm quan hệ lặp lại
    └─ Có
         ↓
    Các giả định cốt lõi còn đúng?
         ├─ Không → Điều chỉnh mẫu hoặc chọn thuật toán khác
         └─ Có
              ↓
         Áp dụng + kiểm chứng tính đúng đắn
              ↓
         Kiểm thử biên + đánh giá độ phức tạp
```

## 10. Những lỗi thường gặp

**1. Nhầm cùng dữ liệu với cùng mục tiêu.** Cùng một mảng số có thể chứa bài toán tìm kiếm, xếp hạng, tối ưu hay đếm; tên kiểu dữ liệu không quyết định thuật toán.

**2. Áp dụng mẫu mà không kiểm tra điều kiện.** Hai con trỏ dựa trên thứ tự có thể sai nếu dãy chưa sắp xếp. BFS có thể tìm ít cạnh nhất nhưng không tìm tổng chi phí nhỏ nhất trên đồ thị có trọng số khác nhau.

**3. Phát hiện mẫu từ quá ít ví dụ.** Một quy luật đúng với 3 trường hợp đầu chưa chắc đúng với mọi dữ liệu. Cần chủ động tìm trường hợp phản bác giả thuyết.

**4. Trừu tượng hóa mất thông tin cần thiết.** Nếu chỉ giữ “mã người dùng” mà bỏ thời gian, ta không thể phân biệt một lần đăng nhập hợp lệ và hai lượt trong hai phiên khác nhau nếu nghiệp vụ cần điều đó.

**5. Tái sử dụng mã nhưng quên điều kiện hệ thống.** Dữ liệu liên tục, phân tán hoặc cập nhật đồng thời có thể làm thay đổi tính đúng đắn, yêu cầu đồng bộ và chi phí lưu trữ.

**6. Tối ưu trước khi biết bài toán thực sự cần gì.** Một lời giải trực tiếp `O(n²)` đôi khi đủ cho vài chục phần tử và dễ xác minh; một giải pháp phức tạp hơn chỉ đáng chọn khi giới hạn đầu vào hoặc yêu cầu vận hành thực sự đòi hỏi.

## 11. Bài luyện tập tự kiểm tra

### Bài 1 — Thống kê lượt xem

Một dịch vụ lưu các bản ghi `(user_id, lesson_id, time)`. Hãy thống kê **số người dùng phân biệt** của từng bài học.

**Câu hỏi:** Có thể dùng nguyên hàm `dem_theo_khoa` ở phần 4 không? Cần thay đổi gì?

<details>
<summary>Gợi ý và hướng giải</summary>

Không thể chỉ đếm mọi bản ghi, vì một người dùng có thể xem cùng bài nhiều lần. Với mỗi `lesson_id`, duy trì một tập hợp các `user_id` đã thấy, sau đó lấy kích thước tập hợp. Mẫu vẫn là gom theo khóa, nhưng phép tổng hợp của từng nhóm chuyển từ “tăng bộ đếm” sang “thêm vào tập hợp”. Với bảng băm và tập hợp, thời gian trung bình tuyến tính theo số bản ghi, bộ nhớ phụ phụ thuộc số cặp người dùng–bài học phân biệt.

</details>

### Bài 2 — Chọn cấu trúc duyệt

Có sơ đồ các phòng, mỗi cánh cửa đi qua tốn một bước. Cần tìm ít bước nhất từ phòng A đến B. Sau đó đề bài đổi: mỗi cửa có thời gian đi qua khác nhau nhưng không âm.

**Câu hỏi:** Phần nào của mẫu giữ nguyên, phần nào phải đổi?

<details>
<summary>Gợi ý và hướng giải</summary>

Cả hai đều mô hình được bằng đồ thị với phòng là đỉnh và cửa là cạnh. Trường hợp số bước tối thiểu phù hợp với BFS trên đồ thị không trọng số. Khi cần thời gian tối thiểu với chi phí cạnh không âm, vẫn là bài toán đường đi ngắn nhất nhưng thường sử dụng Dijkstra. Phải đổi cách chọn đỉnh tiếp theo và cập nhật chi phí.

</details>

### Bài 3 — Nhận diện tính đơn điệu

Với một dãy số nguyên dương và một ngưỡng `T`, cần tìm độ dài nhỏ nhất của đoạn liên tiếp có tổng ít nhất `T`.

**Câu hỏi:** Nên cân nhắc mẫu nào? Vì sao tính “nguyên dương” quan trọng?

<details>
<summary>Gợi ý và hướng giải</summary>

Cửa sổ trượt với hai con trỏ là một lựa chọn phù hợp. Khi mở rộng biên phải, tổng không giảm; khi thu hẹp biên trái, tổng không tăng. Nhờ vậy có thể duy trì cửa sổ và tìm đáp án trong thời gian `O(n)`. Nếu cho phép số âm, tính chất này không còn, nên cách co/giãn cửa sổ đơn giản có thể bỏ sót đáp án; cần xem xét phương pháp khác.

</details>

### Bài 4 — Tìm phản ví dụ

Một nhóm đề xuất dùng tìm kiếm nhị phân để tìm “số nhân viên tối ưu” vì “càng nhiều người thì công việc chắc chắn luôn hoàn tất nhanh hơn”.

**Câu hỏi:** Kết luận đó đã đủ cơ sở chưa?

<details>
<summary>Gợi ý và hướng giải</summary>

Chưa. Cần xác định chính xác hàm mục tiêu, miền giá trị và điều kiện khả thi. Trong một mô hình phân chia công việc lý tưởng, số nhân viên nhiều hơn có thể không làm xấu đi thời gian. Nhưng chi phí phối hợp, giới hạn tài nguyên hoặc xung đột truy cập có thể khiến thời gian thực tế không đơn điệu. Chỉ áp dụng tìm kiếm nhị phân khi đã chứng minh điều kiện cần tìm có dạng đơn điệu trong mô hình đang sử dụng.

</details>

## 12. Ghi nhớ cốt lõi

Nhận diện mẫu tốt không dừng ở câu “bài này trông giống bài kia”. Nó trả lời được bốn câu hỏi:

1. **Giống ở đâu?** — Cấu trúc dữ liệu, thao tác, quan hệ hay điều kiện nào đang lặp lại?
2. **Vì sao dùng lại được?** — Bất biến và giả định nào làm cách giải cũ vẫn đúng?
3. **Phải thay gì?** — Khóa dữ liệu, quy tắc cập nhật, cấu trúc lưu trữ, điều kiện dừng hay môi trường thực thi?
4. **Kiểm chứng thế nào?** — Có phản ví dụ, trường hợp biên, lập luận đúng đắn và giới hạn hiệu năng nào?

Khi trả lời rõ bốn câu hỏi ấy, bạn sẽ dần hình thành một **kho mẫu giải quyết vấn đề**: mỗi bài toán mới giúp hiểu sâu hơn các mẫu cũ, đồng thời bổ sung những điều kiện và ngoại lệ chưa từng gặp. Đây là cầu nối quan trọng từ tư duy tính toán sang thiết kế thuật toán và xây dựng phần mềm thực tế.
