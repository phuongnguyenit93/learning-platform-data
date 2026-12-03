# Phân biệt số phép toán RAM với số lần truy cập thiết bị

Phân tích thời gian theo mô hình RAM thường đếm số phép toán của CPU và giả định truy cập một ô nhớ có chi phí hằng số. Giả định này hữu ích khi dữ liệu nằm trong bộ nhớ chính và vừa với mô hình tính toán, nhưng có thể đánh giá sai hiệu năng khi dữ liệu phải đọc từ SSD, HDD hoặc thiết bị lưu trữ khác.

Khi dữ liệu lớn hơn bộ nhớ chính, thuật toán phải chuyển các khối dữ liệu giữa bộ nhớ nhanh và thiết bị lưu trữ. Một thuật toán có ít phép toán CPU vẫn có thể chậm nếu thực hiện nhiều lần đọc/ghi nhỏ, ngẫu nhiên. Ngược lại, thuật toán có nhiều phép toán tuần tự có thể nhanh hơn nếu gom dữ liệu thành các khối lớn và tận dụng tính cục bộ.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, đánh giá hiệu năng cần xét cả chi phí tính toán, bộ nhớ và I/O. Bài này phân biệt số phép toán RAM với số lần truyền khối, xây dựng mô hình external-memory với `N`, `M`, `B`, phân tích quét tuần tự, truy cập ngẫu nhiên và sắp xếp ngoài bộ nhớ, rồi liên hệ với tính cục bộ và thiết kế thuật toán.

## 1. Hai loại chi phí khác nhau

**Chi phí RAM** đếm các phép toán thực hiện trên dữ liệu đang nằm trong bộ nhớ chính: cộng, so sánh, gán, duyệt mảng hoặc cập nhật cấu trúc dữ liệu. Trong mô hình RAM đơn giản, mỗi thao tác cơ bản được xem là có chi phí hằng số.

**Chi phí I/O** đếm số lần truyền dữ liệu giữa bộ nhớ nhanh và một tầng lưu trữ chậm hơn. Hệ thống thường truyền theo khối (block), không đọc từng byte hoặc từng phần tử riêng lẻ. Vì vậy, một lần đọc khối có thể mang vào nhiều phần tử mà thuật toán sẽ dùng sau đó.

Một thuật toán có thể có `Θ(N)` phép toán RAM nhưng chỉ cần `Θ(N/B)` lần I/O nếu quét tuần tự các khối. Ngược lại, `N` lần truy cập ngẫu nhiên có thể gây đến `Θ(N)` lần I/O nếu mỗi truy cập chạm một khối khác nhau và khối đó không còn trong bộ nhớ.

## 2. Mô hình external-memory

Mô hình external-memory (hay I/O model) dùng ba đại lượng:

- `N`: số phần tử hoặc số từ dữ liệu cần xử lý.
- `M`: dung lượng bộ nhớ trong, tính bằng số từ có thể giữ đồng thời.
- `B`: số từ được truyền trong một khối I/O.

Bộ xử lý chỉ thao tác trực tiếp trên dữ liệu đang ở bộ nhớ trong. Khi cần phần dữ liệu khác, thuật toán đọc một khối từ thiết bị vào bộ nhớ; khi cần lưu kết quả, thuật toán ghi một khối trở lại thiết bị.

Đơn vị chi phí chính là một lần truyền khối. Ký hiệu thường dùng là `I/Os`. Mô hình cơ bản giả định việc đọc hoặc ghi một khối có cùng chi phí đơn vị; hệ thống thực tế có thể có chi phí khác nhau giữa đọc, ghi, tuần tự và ngẫu nhiên.

Trong mô hình này, một phép toán CPU trên phần tử đã ở RAM thường không tính là I/O. Thuật toán phải quản lý bộ nhớ trong để giữ các khối cần thiết và tránh đọc đi đọc lại cùng dữ liệu.

## 3. Quét tuần tự: N phép toán nhưng N/B lần I/O

Giả sử mảng có `N` phần tử được lưu liên tiếp và mỗi khối chứa `B` phần tử. Quét toàn bộ mảng:

```python
total = 0
for x in data:
    total += x
```

Thuật toán thực hiện `Θ(N)` phép cộng và truy cập phần tử. Nhưng nếu các phần tử nằm liên tiếp, mỗi lần đọc khối mang vào `B` phần tử. Số lần truyền khối là:

`Θ(ceil(N/B)) = Θ(1 + N/B)`.

Khi `N` lớn hơn nhiều `B`, thường viết `Θ(N/B)` I/Os. Đây là lý do quét tuần tự thường hiệu quả trên thiết bị lưu trữ: mỗi lần I/O mang về nhiều dữ liệu mà thuật toán sẽ sử dụng liên tiếp.

## 4. Truy cập ngẫu nhiên: cùng số phép toán, nhiều I/O hơn

Giả sử thuật toán cần đọc `N` phần tử, nhưng mỗi lần chọn một vị trí gần như ngẫu nhiên:

```python
for index in random_indices:
    process(data[index])
```

Thuật toán vẫn có `Θ(N)` lần truy cập phần tử trong mô hình RAM. Tuy nhiên, nếu mỗi lần truy cập chạm một khối khác nhau và khối đó không nằm trong bộ nhớ trong, số I/O có thể là `Θ(N)`.

So sánh hai trường hợp:

| Kiểu truy cập | Phép toán hoặc lần truy cập RAM | I/O điển hình trong mô hình khối |
|---|---:|---:|
| Quét tuần tự `N` phần tử | `Θ(N)` | `Θ(1+N/B)` |
| Đọc `N` phần tử ngẫu nhiên ở các khối khác nhau | `Θ(N)` | Có thể `Θ(N)` |
| Đọc lại một tập nhỏ nằm trong RAM | `Θ(N)` | Có thể chỉ cần đọc các khối ban đầu |

Vì thế, chỉ báo cáo `Θ(N)` truy cập RAM không đủ để dự đoán chi phí thiết bị. Cần biết mẫu truy cập, mức tái sử dụng dữ liệu và khả năng giữ khối trong bộ nhớ.

## 5. Sắp xếp ngoài bộ nhớ

Khi `N` phần tử lớn hơn nhiều dung lượng RAM `M`, không thể giữ toàn bộ dữ liệu để sắp xếp trong bộ nhớ. Một cách phổ biến là external merge sort:

1. Đọc từng đoạn tối đa `M` phần tử vào RAM.
2. Sắp xếp đoạn đó trong RAM và ghi thành một run đã sắp xếp.
3. Đọc nhiều run cùng lúc, trộn chúng thành run lớn hơn.
4. Lặp lại các lượt trộn cho đến khi chỉ còn một run.

Ban đầu có khoảng `N/M` run. Trong một lượt trộn, RAM giữ một khối từ mỗi run và một bộ đệm đầu ra. Vì có thể dành chỗ cho xấp xỉ `M/B` khối đầu vào, số run có thể trộn đồng thời (fan-in) có bậc `M/B`.

Số lượt trộn có bậc `log_(M/B)(N/B)`. Mỗi lượt đọc và ghi tổng cộng `Θ(N/B)` khối. Vì vậy, cận I/O điển hình của external merge sort là:

`Θ((N/B) · (1 + log_(M/B)(N/B)))`.


## 6. Vì sao số phép toán RAM không dự đoán được số I/O?

Xét hai thuật toán cùng thực hiện `Θ(N log N)` phép so sánh:

- Thuật toán A liên tục truy cập các phần tử ở vị trí xa nhau, khiến mỗi so sánh có thể kéo theo một khối mới.
- Thuật toán B sắp xếp các đoạn vừa RAM rồi trộn tuần tự, tái sử dụng các khối đang có trong bộ nhớ.

Trong mô hình RAM, hai thuật toán có thể có cùng bậc số phép so sánh. Trong mô hình I/O, B có thể cần ít lần truyền khối hơn nhiều vì tận dụng truy cập tuần tự và trộn theo khối.

Ngược lại, thuật toán có số phép toán CPU thấp hơn vẫn có thể chậm nếu liên tục chờ I/O ngẫu nhiên. Khi thiết kế cho dữ liệu lớn, cần tối ưu cả số phép toán và cách dữ liệu được di chuyển.

## 7. Tính cục bộ không gian và thời gian

**Tính cục bộ không gian (spatial locality)**: khi một phần tử được truy cập, các phần tử gần nó có khả năng sớm được truy cập. Lưu và xử lý dữ liệu liên tiếp giúp một khối I/O phục vụ nhiều thao tác.

**Tính cục bộ thời gian (temporal locality)**: dữ liệu vừa được truy cập có khả năng được truy cập lại trong thời gian gần. Giữ khối đó trong RAM hoặc cache tránh phải đọc lại từ tầng lưu trữ chậm.

Ví dụ, duyệt một ma trận theo từng hàng thường tận dụng cục bộ không gian nếu các phần tử của hàng được lưu liên tiếp. Duyệt theo cột trong ma trận lưu theo hàng có thể tạo bước nhảy lớn, gây nhiều cache miss hoặc page fault hơn.

## 8. Ví dụ: nhân ma trận theo khối

Nhân hai ma trận vuông kích thước `n` bằng thuật toán cơ bản cần `Θ(n^3)` phép nhân-cộng. Nếu thực hiện theo cách truy cập không phù hợp với thứ tự lưu trữ, dữ liệu có thể bị nạp lại nhiều lần.

Blocked matrix multiplication chia ma trận thành các khối con sao cho một số khối của hai ma trận đầu vào và khối kết quả có thể cùng nằm trong RAM. Thuật toán tính một phần kết quả trên các khối đang có, rồi mới chuyển sang khối khác.

Với mô hình external-memory chuẩn và giả định dung lượng RAM đủ lớn so với bình phương kích thước khối, cận I/O tối ưu tiệm cận cho nhân ma trận dày là:

`Θ(n^3/(B√M) + n^2/B)`.

Số phép nhân-cộng vẫn là `Θ(n^3)`, nhưng số lần truyền khối giảm nhờ tái sử dụng dữ liệu trong RAM. Ví dụ này cho thấy tối ưu thứ tự truy cập và kích thước khối có thể cải thiện hiệu năng mà không thay đổi số phép toán số học.

## 9. Bộ nhớ đệm, cache line và page

Trong máy tính hiện đại có nhiều tầng lưu trữ:

- Thanh ghi và cache CPU.
- RAM.
- SSD hoặc HDD.
- Lưu trữ mạng hoặc thiết bị từ xa.

Ở mỗi tầng, đơn vị truyền dữ liệu có thể khác nhau: cache line, trang bộ nhớ (page), khối lưu trữ hoặc gói dữ liệu mạng. Một cache miss không nhất thiết là một lần đọc đĩa; nó có thể chỉ gây nạp dữ liệu từ cache cấp thấp hơn hoặc RAM.

Vì vậy, khi báo cáo hiệu năng, cần nói rõ đang đếm loại sự kiện nào: cache miss, page fault, lần đọc/ghi block thiết bị hay tổng số byte truyền qua một giao diện. Các đại lượng có liên quan nhưng không thể thay thế cho nhau.

## 10. Mô hình I/O và các giả định

Khi dùng external-memory model, cần nêu:

1. `N`: số phần tử hoặc số từ đầu vào.
2. `M`: số từ có thể giữ trong bộ nhớ trong.
3. `B`: số từ trong một khối truyền.
4. Chi phí đọc và ghi có được xem như nhau không.
5. Dữ liệu có được lưu liên tiếp hay phân mảnh.
6. Thuật toán có được phép truy cập ngẫu nhiên trong RAM hay chỉ đọc tuần tự.
7. Các khối đã đọc có thể được giữ lại trong RAM bao lâu và có bị thay thế không.

Trong mô hình lý thuyết, thường giả định RAM có thể truy cập ngẫu nhiên với chi phí đơn vị, còn thiết bị ngoài chỉ trao đổi theo khối. Một số phân tích dùng giả định tall-cache `M=Ω(B^2)` để đạt cận tối ưu cho các thuật toán cache-aware hoặc cache-oblivious; nếu dùng giả định này, cần ghi rõ.

## 11. Những lỗi thường gặp

**Đồng nhất một truy cập RAM với một I/O.** Một khối có thể chứa nhiều phần tử; truy cập phần tử đã ở RAM không tạo I/O mới.

**Báo số phép toán CPU nhưng bỏ số lần truyền dữ liệu.** Với dữ liệu ngoài RAM, chi phí I/O có thể chi phối thời gian.

**Coi mọi I/O đều như nhau trong thực tế.** Đọc tuần tự, đọc ngẫu nhiên, ghi đồng bộ và truyền mạng có độ trễ khác nhau.

**Nhầm cache miss với truy cập đĩa.** Cache miss có thể được phục vụ từ cache cấp thấp hơn hoặc RAM.

**Bỏ qua kích thước khối `B`.** Quét tuần tự `N` phần tử cần `Θ(N/B)` lần truyền khối, không phải `Θ(N)` I/O trong mô hình khối.

**Không tính bộ đệm và fan-in khi trộn.** Số run trộn cùng lúc phụ thuộc dung lượng RAM dành cho các khối đầu vào và đầu ra.

**Chỉ tối ưu số phép toán.** Thay đổi thứ tự truy cập, bố trí dữ liệu và kích thước khối có thể giảm I/O mà không giảm số phép toán RAM.

## 12. Quy trình phân tích chi phí RAM và I/O

Khi đánh giá thuật toán xử lý dữ liệu lớn, hãy thực hiện:

1. **Định nghĩa kích thước:** ghi số phần tử `N`, dung lượng RAM `M` và kích thước khối `B`.
2. **Đếm công việc RAM:** số phép toán, so sánh, truy cập mảng và thao tác trên cấu trúc dữ liệu.
3. **Mô tả mẫu truy cập:** tuần tự, theo khối, ngẫu nhiên, theo cột hay lặp lại.
4. **Đếm khối truyền:** xác định số lần đọc/ghi giữa các tầng lưu trữ.
5. **Tính khả năng tái sử dụng:** xác định khối nào có thể ở lại trong RAM hoặc cache.
6. **Xét thuật toán ngoài bộ nhớ:** dùng quét tuần tự, chia run, trộn nhiều đường hoặc xử lý theo khối.
7. **Nêu mô hình đo:** cache miss, page fault, device I/O, byte truyền hay thời gian chờ.
8. **Đối chiếu thực nghiệm:** đo riêng CPU time, I/O count, throughput và độ trễ nếu hệ thống cung cấp.
9. **Báo cáo hai cận:** nêu cả chi phí RAM và chi phí I/O, cùng các giả định của từng mô hình.

Số phép toán RAM và số lần truy cập thiết bị đo hai loại công việc khác nhau. Quét tuần tự `N` phần tử có thể cần `Θ(N)` phép toán nhưng chỉ `Θ(N/B)` lần truyền khối; truy cập ngẫu nhiên có thể gây gần một I/O cho mỗi lần đọc. Khi dữ liệu vượt RAM, phân tích phải tính `N`, `M`, `B`, mẫu truy cập và khả năng tái sử dụng khối để giải thích đúng chi phí của thuật toán.
