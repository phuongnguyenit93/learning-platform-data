# Chọn kích thước nút theo trang lưu trữ và chi phí I/O

## 1. Vì sao kích thước nút ảnh hưởng tốc độ tìm kiếm?

Một cây tìm kiếm nhiều nhánh gom nhiều khóa phân cách và con trỏ con vào cùng một nút. Thiết kế này giúp một lần đọc nút có thể chọn trong nhiều khoảng khóa. Nhưng số khóa và số con trỏ trong một nút không thể tăng tùy ý: nút phải được lưu ở đâu đó, thường là trong một **trang lưu trữ** (*storage page*).

Khi chỉ mục lớn hơn bộ nhớ chính, tìm kiếm phải đưa các trang từ thiết bị lưu trữ vào RAM. Mỗi lần đọc một trang có thể tốn nhiều thời gian hơn nhiều phép so sánh khóa. Vì vậy, câu hỏi thiết kế không chỉ là “một nút có bao nhiêu khóa?” mà còn là:

- Một nút nên chiếm bao nhiêu byte?
- Nút có vừa trong một trang lưu trữ không?
- Trang chứa được bao nhiêu khóa và con trỏ?
- Fanout thực tế là bao nhiêu và chiều cao cây thay đổi thế nào?
- Kích thước trang lớn hơn có làm tăng dữ liệu đọc thừa hoặc áp lực cache không?
- Cần chừa bao nhiêu chỗ trống để chèn thêm mà không phải split ngay?

Một nút quá nhỏ làm fanout thấp, cây cao và có thể phải đọc nhiều trang. Một nút quá lớn có thể làm tăng lượng dữ liệu phải đọc cho mỗi lần truy cập, tốn RAM trong buffer pool và làm thao tác chèn/xóa trong nút đắt hơn.

Trong chương **Cây nhiều nhánh** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**, bài này xây dựng cách chọn kích thước nút từ dung lượng trang, kích thước khóa và con trỏ, rồi phân tích ảnh hưởng tới fanout, chiều cao và chi phí I/O. Các nguyên tắc này giúp hiểu vì sao B-tree và B+ tree được dùng rộng rãi cho chỉ mục lớn trong cơ sở dữ liệu và hệ thống tệp.

**Sau bài học, bạn có thể:**

1. Phân biệt kích thước trang, kích thước nút và lượng dữ liệu thực sự dùng trong một nút.
2. Lập công thức dung lượng nút từ header, khóa, slot và con trỏ.
3. Ước lượng fanout tối đa và số khóa phân cách có thể chứa.
4. Giải thích tác động của kích thước nút tới chiều cao cây và số lần đọc trang.
5. Phân biệt chi phí CPU, page I/O, read amplification và write amplification.
6. Chọn fill factor và kích thước nút phù hợp với workload, đồng thời hiểu các giới hạn của mô hình ước lượng.

## 2. Trang lưu trữ và nút cây là hai khái niệm liên quan

**Trang lưu trữ** (*page*) là đơn vị dữ liệu mà hệ thống lưu trữ hoặc hệ quản trị cơ sở dữ liệu đọc/ghi như một khối. Một trang thường có kích thước cố định trong một cấu hình cụ thể, chẳng hạn 4 KiB, 8 KiB hoặc 16 KiB.

**Nút cây** (*tree node*) là đơn vị logic của cấu trúc cây. Với chỉ mục B-tree/B+ tree trên đĩa, một nút thường được bố trí để nằm gọn trong một trang. Như vậy, một lần truy cập nút có thể tương ứng với một lần đọc trang nếu trang chưa có trong cache.

Hai khái niệm này không bắt buộc luôn giống hệt nhau:

- Một nút logic có thể dùng nhiều trang nếu nó quá lớn, nhưng điều đó làm mất lợi ích “một nút, một lần đọc trang”.
- Một trang có thể chứa nhiều bản ghi nhỏ hoặc nhiều slot, nhưng thường được quản lý như một đơn vị cấp phát/đọc/ghi.
- Một hệ thống có thể dùng kích thước trang khác nhau cho dữ liệu, chỉ mục, log hoặc tầng lưu trữ khác nhau.

Trong bài, ta xét trường hợp phổ biến: **một nút chỉ mục được thiết kế để vừa trong một trang**.

### 2.1. Page I/O là gì?

Khi truy cập một nút:

1. CPU xác định địa chỉ trang chứa nút.
2. Nếu trang đã nằm trong buffer pool hoặc cache, hệ thống có thể đọc trực tiếp từ RAM.
3. Nếu chưa có, hệ thống yêu cầu thiết bị lưu trữ đọc trang vào RAM.
4. CPU mới có thể xử lý các khóa và con trỏ trong trang.

Một lần đọc trang từ thiết bị lưu trữ được gọi là **page read** hoặc **page I/O**. Tương tự, khi cập nhật nút, hệ thống có thể đánh dấu trang bẩn và ghi nó xuống thiết bị ở một thời điểm thích hợp.

Do đó, khi nói tìm kiếm cần 3 lần I/O, ta thường đang giả định các trang trên đường tìm kiếm chưa có trong cache và mỗi nút nằm trong một trang riêng.

### 2.2. Cache làm thay đổi số I/O thực tế

Trong cây nhiều nhánh, trang gốc và một số trang tầng trên thường được truy cập rất thường xuyên. Chúng có thể được giữ trong RAM. Khi đó một truy vấn không nhất thiết phải đọc lại tất cả các trang từ thiết bị lưu trữ.

Phân tích chiều cao cho ta số trang tối đa hoặc số trang phải đi qua trên đường tìm kiếm trong trường hợp lạnh (*cold cache*). Số lần đọc thiết bị thực tế có thể thấp hơn nhờ cache, nhưng cây thấp vẫn giúp giảm số lần truy cập và áp lực quản lý cache.

## 3. Các thành phần chiếm dung lượng trong một nút

Một nút chỉ mục thường có các thành phần sau:

| Thành phần | Vai trò | Ví dụ kích thước |
| --- | --- | ---: |
| Header | Loại nút, số khóa, cờ, phiên bản, thông tin quản lý | Vài chục byte |
| Khóa phân cách | Giá trị dùng để định tuyến tìm kiếm | 4, 8, 16 byte hoặc biến độ dài |
| Slot/offset | Vị trí bản ghi trong trang nếu dữ liệu không liên tiếp | Vài byte mỗi mục |
| Con trỏ con | ID trang hoặc địa chỉ nút con | 4 hoặc 8 byte |
| Metadata mỗi mục | Cờ, độ dài, thông tin so sánh hoặc phiên bản | Tùy thiết kế |
| Khoảng trống | Dành cho chèn, cập nhật và phân mảnh | Phần còn lại |
| Trailer/checksum | Kiểm tra tính toàn vẹn hoặc thông tin cuối trang | Tùy hệ thống |

Kích thước nút không chỉ là tổng kích thước các khóa. Cần tính cả header, con trỏ, slot directory, alignment, checksum và vùng trống mà hệ thống muốn giữ lại.

### 3.1. Nút trong và nút lá có thể có layout khác nhau

Trong B-tree, nút trong có thể chứa khóa và bản ghi; trong B+ tree, nút trong chủ yếu chứa **separator và con trỏ định tuyến**, còn bản ghi hoặc con trỏ tới bản ghi thường nằm ở lá.

Vì vậy:

- Nút trong thường chứa nhiều con trỏ trang và khóa phân cách.
- Nút lá có thể chứa khóa cùng row ID, con trỏ bản ghi, hoặc payload.
- Một khóa ở lá có thể lớn hơn khóa separator rút gọn trong nút trong.
- Sức chứa của nút trong và lá không nhất thiết bằng nhau.

Khi ước lượng fanout, phải xác định đang tính **fanout của nút trong** hay số bản ghi chứa được ở **nút lá**.

## 4. Công thức dung lượng nút với khóa có kích thước cố định

Giả sử một nút trong có:

- `m` con trỏ con.
- `m-1` khóa phân cách.
- Mỗi con trỏ chiếm `P` byte.
- Mỗi khóa chiếm `K` byte.
- Mỗi slot hoặc metadata cho khóa chiếm `S` byte.
- Header và phần cố định chiếm `H` byte.

Dung lượng nút đầy theo mô hình đơn giản:

\[
B_{node}=H+mP+(m-1)(K+S).
\]

Nếu toàn bộ nút phải nằm trong một trang có `B` byte, điều kiện là:

\[
H+mP+(m-1)(K+S)\le B.
\]

Giải theo `m`:

\[
\boxed{m\le
\left\lfloor
\frac{B-H+K+S}{P+K+S}
\right\rfloor}
\]

Ở đây `m` là số con tối đa; số khóa phân cách tối đa là `m-1`.

### 4.1. Vì sao `m` con cần `m-1` khóa?

`m-1` khóa phân cách chia trục thứ tự thành `m` khoảng. Mỗi khoảng cần một con trỏ tới cây con tương ứng:

```text
               k1       k2       k3
                |        |        |
      C0 < k1 < C1 < k2 < C2 < k3 < C3

3 khóa phân cách → 4 khoảng → 4 con trỏ.
```

Nếu một nút có `m` con, nó cần tối đa `m-1` khóa để phân cách các khoảng đó. Công thức dung lượng phải tính số lượng hai loại phần tử theo quan hệ này.

### 4.2. Dùng dung lượng hữu dụng thay cho toàn bộ trang

Không nên mặc định toàn bộ `B` byte đều có thể dành cho khóa và con trỏ. Có thể cần:

- Dành chỗ cho header và checksum.
- Dành chỗ cho slot directory.
- Chừa khoảng trống để chèn và cập nhật.
- Chấp nhận một phần phân mảnh hoặc padding do alignment.

Ta có thể định nghĩa `U` là dung lượng tối đa dự kiến cho phần nội dung nút sau khi đã trừ các khoản cố định, hoặc dùng hệ số sử dụng `α`:

\[
U=\lfloor \alpha B\rfloor,\qquad 0<\alpha\le1.
\]

Khi đó thay `B` trong công thức bằng `U`, nhưng phải tránh trừ header hai lần. Một cách nhất quán là dùng:

\[
H+mP+(m-1)(K+S)\le\alpha B.
\]

Trong ví dụ tiếp theo, `α` biểu diễn tỷ lệ dung lượng trang tối đa dành cho toàn bộ layout, bao gồm header.

## 5. Ví dụ ước lượng fanout cho trang 16 KiB

Giả sử một hệ thống minh họa dùng trang 16 KiB:

- Kích thước trang `B = 16.384` byte.
- Header và phần cố định `H = 144` byte.
- Mỗi con trỏ trang `P = 8` byte.
- Mỗi khóa separator `K = 16` byte.
- Slot cho mỗi khóa `S = 4` byte.
- Mục tiêu sử dụng tối đa `α = 0,80` (80% trang).

Dung lượng mục tiêu:

\[
U=\lfloor0,80\times16.384\rfloor=13.107\text{ byte}.
\]

Điều kiện:

\[
144+8m+(16+4)(m-1)\le13.107.
\]

Rút gọn:

\[
144+8m+20m-20\le13.107
\]

\[
28m+124\le13.107
\]

\[
m\le\frac{12.983}{28}\approx463,67.
\]

Do đó:

- Tối đa `m = 463` con trỏ.
- Tối đa `m-1 = 462` khóa separator.
- Dung lượng theo công thức là `144 + 8×463 + 20×462 = 13.088` byte, không vượt mục tiêu 13.107 byte.

Đây không phải cấu hình khuyến nghị cho mọi cơ sở dữ liệu. Nó chỉ cho thấy cách tính từ layout. Một hệ thống thật có thể cần nhiều metadata hơn, khóa biến độ dài, con trỏ lớn hơn, page directory, checksum, hoặc chọn fill ratio thấp hơn.

## 6. Kích thước khóa ảnh hưởng fanout ra sao?

Giữ nguyên trang và con trỏ, nếu khóa separator lớn hơn thì mỗi nút chứa được ít khóa hơn, fanout giảm.

Ví dụ vẫn dùng:

- Trang 16 KiB.
- Header 144 byte.
- Con trỏ 8 byte.
- Slot 4 byte.
- Dùng tối đa 80% trang.

| Kích thước khóa `K` | Byte mỗi separator gồm slot | Fanout ước lượng `m` |
| ---: | ---: | ---: |
| 4 byte | 8 byte | 810 |
| 8 byte | 12 byte | 648 |
| 16 byte | 20 byte | 463 |
| 32 byte | 36 byte | 295 |
| 64 byte | 68 byte | 171 |

Kết quả là xấp xỉ theo cùng công thức, giả định khóa cố định và mọi con trỏ đều 8 byte. Khi khóa dài hơn, số tầng của cây có thể tăng vì fanout giảm.

### 6.1. Separator rút gọn và prefix compression

Một số chỉ mục không cần lưu toàn bộ khóa ở nút trong. Nếu khóa là chuỗi có chung tiền tố, có thể lưu separator ngắn nhất đủ để phân biệt các khoảng. Ví dụ các khóa:

```text
customer-000123
customer-000178
customer-000245
```

Một separator rút gọn có thể chỉ cần một phần tiền tố khác biệt, tùy quy tắc so sánh. Prefix compression giúp tăng số separator trong trang, nhưng phải giải mã hoặc so sánh theo định dạng nén và bảo đảm thứ tự khóa.

Không phải mọi cấu trúc đều có thể nén separator tùy ý. Việc nén phải giữ đủ thông tin để phân biệt khoảng và xử lý đúng khi chèn/xóa.

## 7. Khóa biến độ dài và cách ước lượng an toàn

Với khóa là chuỗi, JSON path hoặc cấu trúc phức hợp, kích thước mỗi khóa có thể khác nhau. Khi đó công thức dùng một `K` cố định chỉ là xấp xỉ.

Có ba cách lập kế hoạch:

1. **Worst-case sizing:** dùng độ dài khóa tối đa được phép. Cách này an toàn về dung lượng nhưng có thể đánh giá thấp fanout nếu khóa thực tế ngắn.
2. **Average/percentile sizing:** dùng độ dài trung bình hoặc phân vị 90/95/99 từ dữ liệu đại diện. Cách này phản ánh workload hơn nhưng không bảo đảm mọi tổ hợp đều vừa trang.
3. **Variable-page layout:** lưu slot directory và dữ liệu biến độ dài trong trang, kiểm tra số byte còn lại mỗi lần chèn. Khi hết chỗ, split trang.

Nếu hệ thống dùng compression, phải đo kích thước sau nén trên dữ liệu thực tế. Không nên dùng một tỷ lệ nén giả định để bảo đảm an toàn dung lượng.

### 7.1. Overflow key và bản ghi lớn

Một số hệ thống có thể lưu giá trị lớn ngoài trang chỉ mục, còn nút chỉ giữ khóa ngắn và con trỏ tới payload. Cách này giúp fanout ổn định hơn, nhưng truy vấn cần lấy payload có thể phát sinh thêm I/O.

Vì thế cần phân biệt:

- I/O để tìm vị trí khóa trong chỉ mục.
- I/O để đọc bản ghi hoặc payload sau khi đã tìm thấy khóa.

Một chỉ mục có thể có chiều cao thấp nhưng truy vấn vẫn tốn nhiều I/O nếu phải đọc nhiều trang dữ liệu không liên tiếp.

## 8. Từ fanout đến chiều cao cây

Gọi `m` là số con tối đa của một nút. Nếu cây được lấp đầy gần mức tối đa, mỗi tầng có thể mở rộng khoảng `m` lần. Số tầng tìm kiếm có xu hướng giảm theo:

\[
h=O(\log_m n).
\]

Trong B-tree, các nút không phải gốc còn phải đạt số con tối thiểu. Với bậc tối thiểu `t`, nút trong không phải gốc có ít nhất `t` con và tối đa `2t` con; số khóa tối thiểu là `t-1`, tối đa `2t-1`. Nhờ occupancy tối thiểu, chiều cao được chặn theo logarithm với cơ số liên quan tới `t`.

### 8.1. Một ước lượng số tầng

Giả sử cần phân nhánh tới khoảng một triệu vùng:

| Fanout `m` | `ceil(log_m 1.000.000)` |
| ---: | ---: |
| 2 | 20 |
| 4 | 10 |
| 16 | 5 |
| 64 | 4 |
| 256 | 3 |

Đây là phép tính minh họa cho cây đầy đủ, không phải số tầng chính xác của một B-tree cụ thể. B-tree có mức chiếm dụng tối thiểu, ngoại lệ gốc và số khóa ở lá khác nhau. Điều cần rút ra là **fanout lớn làm giảm số tầng theo logarit cơ số lớn hơn**.

### 8.2. Tại sao không chỉ tăng fanout vô hạn?

Fanout bị giới hạn bởi số byte của trang. Tăng số con đồng nghĩa:

- Tăng số con trỏ.
- Tăng số separator.
- Có thể tăng metadata/slot.
- Tăng lượng dữ liệu CPU phải xét trong một nút.
- Có thể làm giảm số trang khác cùng nằm trong buffer pool hoặc cache.

Do đó, chọn fanout là bài toán cân bằng giữa số tầng và chi phí xử lý từng nút.

## 9. Chi phí I/O của một lần tìm kiếm

Giả sử:

- Mỗi nút nằm gọn trong một trang.
- Một truy vấn đi qua một đường từ gốc tới lá.
- Không trang nào trên đường đi có sẵn trong cache.

Nếu cây có `h` cạnh từ gốc tới lá, đường tìm kiếm đọc tối đa khoảng `h+1` trang:

\[
\boxed{\text{Page reads}\approx h+1.}
\]

Đối với B-tree/B+ tree cân bằng, `h` là logarithm theo fanout tối thiểu. Vì vậy số lần đọc trang có thể rất nhỏ ngay cả khi số khóa lớn.

### 9.1. Ví dụ so sánh

Giả sử một BST nhị phân cân bằng có khoảng 1 triệu khóa và một chỉ mục nhiều nhánh có fanout lớn. Chỉ để minh họa:

- BST nhị phân có thể cần khoảng 20 tầng.
- Một cây nhiều nhánh có fanout 100 có thể chỉ cần khoảng 3–4 tầng trong mô hình phân nhánh gần đầy.

Nếu mỗi tầng tương ứng một trang chưa cache, khác biệt về số lần đọc trang có thể rất đáng kể.

Đây không phải so sánh tuyệt đối giữa hai implementation. Cách bố trí nút, occupancy, cache, kích thước bản ghi và số tầng thực tế mới quyết định số I/O.

### 9.2. Trang gốc và tầng trên thường được cache

Trong chỉ mục hoạt động lâu dài, gốc và các trang gần gốc thường được truy cập trong hầu hết truy vấn. Hệ thống có thể giữ chúng trong RAM.

Khi đó:

- Số lần đọc thiết bị có thể ít hơn `h+1`.
- Số lần truy cập logic tới nút vẫn có thể là `h+1`.
- Cache hit không đồng nghĩa CPU không phải xử lý khóa và con trỏ.

Phân tích hiệu năng nên đo riêng **logical page access**, **cache hit/miss** và **physical read I/O**.

## 10. Read amplification và dữ liệu đọc thừa

**Read amplification** là lượng dữ liệu phải đọc so với lượng dữ liệu hữu ích mà truy vấn thực sự cần. Nếu một truy vấn chỉ cần một khóa nhưng hệ thống đọc cả trang 16 KiB, phần lớn byte trong trang có thể chưa được dùng ở truy vấn đó.

Tuy nhiên, đọc cả trang không hoàn toàn lãng phí:

- Các khóa lân cận có thể được dùng ngay để định tuyến.
- Trang có thể được tái sử dụng cho truy vấn kế tiếp.
- Một lần đọc trang thay thế nhiều lần đọc nhỏ rời rạc.

Vấn đề là trang quá lớn có thể khiến truy vấn ngẫu nhiên đọc nhiều byte không cần thiết và làm giảm số trang có thể giữ trong RAM.

### 10.1. Truy vấn điểm và truy vấn khoảng

- **Point lookup:** tìm một khóa cụ thể. Trang lớn có thể đọc nhiều dữ liệu không cần thiết nếu không tận dụng locality.
- **Range scan:** đọc một dải khóa liên tiếp. Trang lá lớn và liên kết lá có thể giúp đọc tuần tự hiệu quả hơn.

Kích thước trang tốt cho range scan có thể khác lựa chọn tối ưu cho point lookup có tính ngẫu nhiên cao.

## 11. Write amplification và chi phí split

Chèn vào một nút chưa đầy có thể chỉ cần ghi lại một trang sau khi dịch khóa và con trỏ. Nhưng nếu nút đầy, hệ thống có thể phải:

1. Cấp phát một trang mới.
2. Phân chia khóa và con trỏ giữa hai trang.
3. Cập nhật separator ở trang cha.
4. Nếu cha đầy, split tiếp lên trên.
5. Nếu gốc đầy, tạo gốc mới.
6. Ghi các trang thay đổi và có thể ghi thêm log để bảo đảm phục hồi.

**Write amplification** mô tả lượng dữ liệu hệ thống phải ghi so với lượng dữ liệu logic mà ứng dụng cập nhật. Một lần chèn một khóa có thể khiến nhiều trang thay đổi, đặc biệt khi split lan lên cha.

Kích thước trang lớn có thể làm mỗi lần ghi/split chuyển nhiều byte hơn. Nhưng fanout lớn lại giảm số tầng và có thể giảm số trang cha cần cập nhật trong một đường đi. Đánh đổi phụ thuộc workload và cơ chế ghi của hệ thống.

### 11.1. Split không phải lúc nào cũng xảy ra ở mọi lần chèn

Nếu trang còn đủ chỗ, chèn chỉ sửa một trang lá và có thể một số metadata. Split chỉ xảy ra khi không thể chứa thêm mục theo layout hiện tại. **Fill factor** và khoảng trống dự phòng giúp giảm tần suất split ngay sau khi tạo hoặc bulk-load chỉ mục.

## 12. Fill factor và khoảng trống dự phòng

**Fill factor** là tỷ lệ dung lượng trang được lấp đầy tại một thời điểm hoặc sau một thao tác xây dựng chỉ mục, theo định nghĩa cụ thể của hệ thống.

Ví dụ fill factor 80% nghĩa là mục tiêu ban đầu chỉ dùng khoảng 80% dung lượng có thể dùng, chừa lại khoảng trống cho cập nhật. Đây không phải quy tắc bắt buộc cho mọi B-tree.

### 12.1. Workload chèn ngẫu nhiên

Nếu khóa mới thường xuất hiện ở nhiều vị trí trong cây:

- Khoảng trống trong nhiều trang lá giúp trì hoãn split.
- Fill factor thấp hơn có thể giảm split sớm.
- Đổi lại, số trang cần dùng tăng và fanout hữu dụng có thể giảm.

### 12.2. Workload chèn tăng dần

Nếu khóa luôn tăng:

- Các lần chèn chủ yếu đi tới trang lá phải cùng.
- Chừa chỗ ở mọi trang cũ có thể không giúp nhiều vì trang mới ở cuối được tạo dần.
- Một số hệ thống có chiến lược append/right-edge insertion để xử lý trường hợp này.

Vì vậy, fill factor nên dựa trên **phân bố khóa và hướng cập nhật**, không chỉ chọn một tỷ lệ chung.

### 12.3. Occupancy tối thiểu khác fill factor

Hai khái niệm không giống nhau:

- **Fill factor** là mục tiêu sử dụng dung lượng ở một thời điểm hoặc khi tạo chỉ mục.
- **Minimum occupancy** là ràng buộc cấu trúc để cây duy trì chiều cao và cân bằng.

B-tree có thể split một nút đầy thành các nút con gần mức tối thiểu cho phép. Việc chừa 20% trang khi bulk-load không thay thế các quy tắc split/merge và occupancy của B-tree.

## 13. Nút trong và nút lá cần tính riêng

Trong B+ tree, nút trong thường chỉ lưu separator và con trỏ tới trang con. Nút lá lưu khóa và thông tin bản ghi, đồng thời có thể chứa con trỏ tới lá kế tiếp.

Do đó nên tính hai sức chứa:

### 13.1. Fanout nút trong

Với `m` con trỏ và `m-1` separator:

\[
H_i+mP+(m-1)(K_i+S_i)\le U_i.
\]

Trong đó:

- `H_i`: header nút trong.
- `P`: kích thước con trỏ trang.
- `K_i`: kích thước separator.
- `S_i`: slot/metadata cho separator.
- `U_i`: dung lượng hữu dụng của trang trong.

### 13.2. Sức chứa nút lá

Nếu một lá lưu `q` mục, mỗi mục gồm khóa, row pointer và metadata:

\[
H_l+q(K_l+R+S_l)+L\le U_l.
\]

Trong đó `L` là dung lượng cho liên kết lá hoặc metadata riêng. Số mục tối đa:

\[
q\le\left\lfloor
\frac{U_l-H_l-L}{K_l+R+S_l}
\right\rfloor.
\]

Fanout nút trong quyết định số trang con một tầng có thể mở ra; sức chứa lá quyết định số bản ghi lưu trong mỗi trang lá. Cả hai cùng ảnh hưởng số tầng và tổng số trang.

## 14. Kích thước trang ảnh hưởng buffer pool và cache

Buffer pool giữ các trang đang dùng trong RAM. Nếu mỗi trang lớn hơn:

- Mỗi cache frame chiếm nhiều byte hơn.
- Với cùng lượng RAM, buffer pool chứa được ít trang hơn.
- Một page read mang về nhiều dữ liệu hơn, có thể có lợi cho truy cập tuần tự.
- Truy cập ngẫu nhiên có thể đọc nhiều dữ liệu không cần thiết.

Ở CPU cache, kích thước trang lưu trữ thường lớn hơn cache line nhiều lần. Nút lớn có thể cần đọc nhiều cache line để tìm một separator. Một nút có fanout cao làm giảm số tầng nhưng tăng số dữ liệu phải xử lý trong mỗi tầng.

Vì thế không nên chỉ tối ưu số lần page I/O mà bỏ qua:

- Tỷ lệ cache hit.
- Dung lượng RAM dành cho buffer pool.
- Số truy vấn đồng thời.
- Mức locality của workload.
- Số byte trung bình thực sự đọc cho mỗi truy vấn.

## 15. Mô hình chọn kích thước nút theo workload

Trước khi chọn page size hoặc node layout, hãy mô tả workload:

| Câu hỏi | Ảnh hưởng tới thiết kế |
| --- | --- |
| Khóa cố định hay biến độ dài? | Quyết định cách ước lượng sức chứa |
| Point lookup hay range scan? | Cân bằng read amplification và locality |
| Tỷ lệ chèn/xóa cao không? | Quyết định khoảng trống dự phòng và split cost |
| Khóa tăng dần hay phân bố ngẫu nhiên? | Ảnh hưởng phân bố trang lá và split |
| Dữ liệu lớn hơn RAM bao nhiêu? | Quyết định mức quan trọng của page I/O |
| Trang gốc/tầng trên có cache tốt không? | Ảnh hưởng số lần đọc thiết bị thực tế |
| Có yêu cầu ghi bền vững hoặc logging không? | Ảnh hưởng write amplification |
| Có quét nhiều bản ghi liên tiếp không? | Tăng giá trị của liên kết lá và trang lá dày |

### 15.1. Quy trình chọn ban đầu

1. Chọn đơn vị trang theo hệ thống lưu trữ và engine đang dùng.
2. Xác định layout riêng cho nút trong và nút lá.
3. Đo hoặc giới hạn kích thước khóa, con trỏ, row ID và metadata.
4. Trừ header, slot directory, checksum và các trường cố định.
5. Chọn fill factor dựa trên tỷ lệ cập nhật dự kiến.
6. Tính fanout và sức chứa lá.
7. Ước lượng chiều cao theo occupancy tối thiểu.
8. Ước lượng số page reads cho point lookup và range scan.
9. Đo split rate, cache hit, bytes read và write volume trên dữ liệu đại diện.
10. Điều chỉnh kích thước trang hoặc layout nếu số đo cho thấy bottleneck.

Đây là quy trình thiết kế/đánh giá, không phải công thức tự động cho ra một kích thước tối ưu duy nhất.

## 16. Hàm ước lượng fanout bằng Python

Đoạn code sau tính số con tối đa theo mô hình khóa và con trỏ có kích thước cố định. Nó dùng fill ratio để chừa dung lượng và kiểm tra rằng nút vừa trong mục tiêu.

```python
from math import floor


def estimate_internal_fanout(
    page_bytes,
    header_bytes,
    pointer_bytes,
    separator_bytes,
    slot_bytes,
    fill_ratio=0.80,
):
    if not 0 < fill_ratio <= 1:
        raise ValueError("fill_ratio phải thuộc (0, 1]")
    if min(page_bytes, pointer_bytes, separator_bytes) <= 0:
        raise ValueError("Page, pointer và separator phải có kích thước dương")
    if slot_bytes < 0:
        raise ValueError("slot_bytes không được âm")
    if header_bytes < 0:
        raise ValueError("header_bytes không được âm")

    usable = floor(page_bytes * fill_ratio)
    per_separator = separator_bytes + slot_bytes

    # H + m*P + (m-1)*(K+S) <= usable
    numerator = usable - header_bytes + per_separator
    denominator = pointer_bytes + per_separator
    max_children = floor(numerator / denominator)

    if max_children < 2:
        raise ValueError("Trang không đủ chỗ cho nút trong hợp lệ")

    used = (
        header_bytes
        + max_children * pointer_bytes
        + (max_children - 1) * per_separator
    )

    return {
        "max_children": max_children,
        "max_separators": max_children - 1,
        "usable_bytes": usable,
        "estimated_used_bytes": used,
        "remaining_bytes": usable - used,
    }


result = estimate_internal_fanout(
    page_bytes=16_384,
    header_bytes=144,
    pointer_bytes=8,
    separator_bytes=16,
    slot_bytes=4,
    fill_ratio=0.80,
)

print(result)
# {
#   'max_children': 463,
#   'max_separators': 462,
#   'usable_bytes': 13107,
#   'estimated_used_bytes': 13088,
#   'remaining_bytes': 19
# }
```

Hàm này chỉ là **máy tính ước lượng cho khóa cố định**. Nó chưa tính alignment, checksum riêng, biến độ dài, nén, page directory phức tạp, fragmentation hoặc khác biệt layout giữa nút trong và nút lá.

### 16.1. Kiểm tra công thức bằng bất đẳng thức

Với kết quả trên:

- `m = 463` cho tổng 13.088 byte, nhỏ hơn hoặc bằng 13.107 byte.
- Nếu tăng lên `m = 464`, dung lượng sẽ tăng thêm 28 byte thành 13.116 byte, vượt mục tiêu.

Do đó `463` là fanout lớn nhất theo các giả định đã khai báo.

## 17. Ước lượng số page reads

Nếu đã biết chiều cao cây theo cạnh `h`, một tìm kiếm đi qua `h+1` nút. Nếu mỗi nút nằm trong một trang:

```python
def cold_search_page_reads(height_edges):
    if height_edges < 0:
        return 0  # Cây rỗng.
    return height_edges + 1


print(cold_search_page_reads(0))  # 1 trang
print(cold_search_page_reads(2))  # 3 trang
```

Hàm này đếm số trang trên đường đi khi cache lạnh và mỗi tầng là một trang riêng. Nó không dự đoán cache hit, prefetch, I/O song song hoặc việc nhiều nút có thể cùng nằm trong một trang.

### 17.1. Range scan trên B+ tree

Với truy vấn khoảng trả về `r` bản ghi, nếu mỗi trang lá chứa khoảng `q` bản ghi và các lá được liên kết, chi phí I/O gần đúng gồm:

- Các trang trên đường tìm lá đầu tiên.
- Các trang lá tiếp theo để đọc hết vùng kết quả.

Một mô hình xấp xỉ:

\[
O(\log_m n+\lceil r/q\rceil)
\]

page reads, bỏ qua một số hằng số biên và giả định các trang lá được đọc tuần tự. Nếu bản ghi thực nằm ở trang heap riêng, còn có thể phát sinh I/O đọc dữ liệu bổ sung.

## 18. So sánh các lựa chọn kích thước trang

Không có một kích thước trang tối ưu cho mọi workload. Bảng dưới đây nêu các xu hướng thường gặp:

| Trang nhỏ hơn | Trang lớn hơn |
| --- | --- |
| Ít byte đọc thừa cho point lookup ngẫu nhiên | Có thể tăng fanout và giảm chiều cao |
| Nhiều trang hơn cho cùng dữ liệu | Ít trang hơn nếu sức chứa tăng |
| Có thể tăng số tầng và số lần I/O | Mỗi lần đọc/ghi có thể chuyển nhiều byte hơn |
| Buffer pool chứa được nhiều trang hơn | Cùng RAM chứa được ít trang hơn |
| Split có thể ít byte hơn mỗi trang | Split/ghi trang có thể tốn nhiều byte hơn |
| Có thể phù hợp với workload ngẫu nhiên, khóa nhỏ | Có thể phù hợp với range scan hoặc fanout cần cao |

Đây là xu hướng, không phải quy luật tuyệt đối. Compression, cache, thiết bị, concurrency và layout cụ thể có thể làm kết quả thay đổi.

## 19. Các lỗi thường gặp

### Lỗi 1 — Đồng nhất page size với kích thước khóa

Trang chứa header, khóa, con trỏ, slot, metadata và khoảng trống. Không thể lấy page size chia cho key size rồi coi đó là fanout.

### Lỗi 2 — Quên quan hệ `m` con và `m-1` khóa

Một nút trong có `m` con cần `m-1` separator. Tính sai số lượng này làm kết quả fanout sai.

### Lỗi 3 — Dùng toàn bộ dung lượng trang

Header, checksum, slot directory, alignment và free space làm dung lượng hữu dụng nhỏ hơn page size.

### Lỗi 4 — Dùng kích thước khóa trung bình như một bảo đảm

Khóa biến độ dài có thể lớn hơn trung bình. Nếu không có cơ chế overflow/split, nút có thể vượt trang.

### Lỗi 5 — Cho rằng fanout tối đa quyết định chính xác chiều cao

Chiều cao còn phụ thuộc occupancy tối thiểu, ngoại lệ gốc và phân bố khóa. Cần dùng giới hạn dưới của số con để lập bảo đảm.

### Lỗi 6 — Chỉ đếm CPU comparisons

Với dữ liệu ngoài RAM, page I/O có thể là chi phí chính. Cần tách số phép so sánh khỏi số trang đọc/ghi.

### Lỗi 7 — Cho rằng trang lớn luôn tốt

Trang lớn có thể tăng read amplification, chiếm buffer pool và làm split tốn byte hơn.

### Lỗi 8 — Cho rằng trang nhỏ luôn tốt

Trang nhỏ có thể làm fanout thấp, cây cao và tăng số lần đọc trang.

### Lỗi 9 — Nhầm fill factor với occupancy tối thiểu

Fill factor là mục tiêu sử dụng dung lượng; occupancy tối thiểu là ràng buộc cấu trúc giúp cây giữ chiều cao.

### Lỗi 10 — Bỏ qua layout riêng của nút lá

Nút lá có thể chứa row pointer, payload hoặc liên kết lá. Sức chứa lá không nhất thiết bằng số separator trong nút trong.

### Lỗi 11 — Quên chi phí split lan lên cha

Một lần chèn có thể thay đổi nhiều trang khi split lan lên. Phải tính cả chi phí đọc/ghi và logging liên quan.

### Lỗi 12 — Đánh giá range scan như point lookup

Range scan đọc nhiều trang lá liên tiếp; kích thước trang và liên kết lá ảnh hưởng locality khác với point lookup.

## 20. Bài tập tự kiểm tra

**Bài 1 — Layout.** Một nút trong có `m` con trỏ. Nó cần bao nhiêu khóa separator? Vì sao?

**Bài 2 — Tính fanout.** Trang có 8.192 byte, header 128 byte, con trỏ 8 byte, separator 12 byte và slot 4 byte. Nếu dùng tối đa 75% trang, hãy tính số con tối đa theo công thức trong bài.

**Bài 3 — Thay đổi kích thước khóa.** Giữ các thông số khác, nếu khóa tăng từ 8 lên 32 byte thì fanout thay đổi theo hướng nào? Giải thích.

**Bài 4 — Page I/O.** Một cây có chiều cao 3 cạnh, mỗi nút nằm trong một trang và cache lạnh. Một lần tìm kiếm đi qua tối đa bao nhiêu trang?

**Bài 5 — Cache.** Nếu gốc và tầng ngay dưới gốc đã có trong buffer pool, một tìm kiếm vẫn đi qua 4 nút nhưng có thể cần bao nhiêu lần đọc thiết bị trong trường hợp đường đi chỉ còn một trang lá chưa cache?

**Bài 6 — Fill factor.** Vì sao workload chèn ngẫu nhiên có thể hưởng lợi từ khoảng trống dự phòng trong các trang lá? Đánh đổi là gì?

**Bài 7 — Nút trong và lá.** Vì sao không nên dùng cùng một công thức sức chứa cho nút trong và nút lá của B+ tree nếu layout hai loại trang khác nhau?

**Bài 8 — Range scan.** Một truy vấn bắt đầu ở lá đầu tiên và trả 2.500 bản ghi; mỗi trang lá chứa 250 bản ghi. Bỏ qua trang đầu/cuối biên, cần khoảng bao nhiêu trang lá?

**Bài 9 — Read amplification.** Một point lookup chỉ cần khóa 8 byte nhưng phải đọc một trang 16 KiB. Vì sao phần dữ liệu còn lại không nhất thiết hoàn toàn lãng phí?

**Bài 10 — Split.** Khi một trang lá đầy, vì sao có thể phải cập nhật trang cha? Nếu cha cũng đầy thì chuyện gì xảy ra tiếp?

**Bài 11 — Kích thước trang.** Nêu hai lợi ích và hai chi phí có thể có khi tăng page size.

**Bài 12 — Chọn thiết kế.** Một workload chủ yếu point lookup ngẫu nhiên, khóa ngắn, dữ liệu lớn hơn RAM. Một workload khác chủ yếu quét khoảng dài. Những yếu tố nào có thể khiến lựa chọn page size/fill factor khác nhau?

### Gợi ý đáp án chọn lọc

- **Bài 1:** `m-1` separator; chúng chia trục thứ tự thành `m` khoảng, mỗi khoảng ứng với một con.
- **Bài 2:** dung lượng mục tiêu `floor(0,75×8192)=6144`; công thức `128 + 8m + 16(m-1) ≤ 6144`, suy ra `24m+112≤6144`, nên `m≤251`; tối đa 251 con và 250 separator.
- **Bài 3:** fanout giảm vì mỗi separator chiếm nhiều byte hơn.
- **Bài 4:** tối đa `h+1=4` trang.
- **Bài 5:** có thể chỉ cần 1 lần đọc thiết bị cho trang lá nếu các trang trên đường đi đã cache.
- **Bài 6:** khoảng trống trì hoãn split ở nhiều vị trí; đánh đổi là trang dùng chưa đầy và số trang tổng có thể tăng.
- **Bài 7:** nút lá còn lưu row pointer/payload và liên kết lá; header và metadata cũng có thể khác.
- **Bài 8:** khoảng `ceil(2500/250)=10` trang lá trong mô hình đơn giản.
- **Bài 9:** các khóa lân cận có thể được dùng cho định tuyến hoặc truy vấn kế tiếp; đọc tuần tự cả trang có thể rẻ hơn nhiều lần đọc nhỏ.
- **Bài 10:** cha cần separator mới để định tuyến tới hai trang sau split; nếu cha đầy, split tiếp có thể lan lên gốc.
- **Bài 11:** lợi ích: fanout tăng, chiều cao giảm; chi phí: đọc thừa nhiều byte hơn, ít trang nằm trong buffer pool hơn, split/ghi trang có thể đắt hơn.
- **Bài 12:** point lookup ngẫu nhiên quan tâm read amplification và cache footprint; range scan hưởng lợi từ trang lá dày và đọc tuần tự. Cần đo khóa, cache, thiết bị và tỷ lệ cập nhật.

## 21. Ghi nhớ

Chọn kích thước nút bắt đầu từ **dung lượng trang và layout thực tế**: header, khóa separator, slot, con trỏ, metadata và khoảng trống. Với nút trong có `m` con, cần `m-1` khóa; công thức dung lượng giúp ước lượng fanout tối đa. Fanout lớn thường làm chiều cao và số page reads giảm, nhưng nút lớn cũng đọc nhiều byte hơn, chiếm buffer pool, tăng công việc trong nút và có thể làm split/ghi tốn kém. Cần tính riêng nút trong và nút lá, phân biệt fill factor với occupancy tối thiểu, và đánh giá point lookup, range scan, cache hit, split rate cùng write amplification trên workload đại diện. Không có page size tối ưu chung; lựa chọn tốt là lựa chọn phù hợp với trang lưu trữ, kích thước khóa, bộ nhớ và kiểu truy vấn thực tế.
