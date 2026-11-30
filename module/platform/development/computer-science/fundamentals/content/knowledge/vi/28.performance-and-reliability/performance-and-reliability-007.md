# Cache, tính cục bộ và bài toán vô hiệu hóa dữ liệu cũ

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích cache hoạt động như một lớp lưu bản sao và phân biệt **cache hit**, **cache miss**, nguồn dữ liệu có thẩm quyền (*source of truth*).
2. Liên hệ **tính cục bộ theo thời gian** và **tính cục bộ theo không gian** với bộ nhớ CPU, truy cập đĩa, cơ sở dữ liệu và ứng dụng web.
3. Ước lượng lợi ích và chi phí của cache bằng độ trễ, tỷ lệ hit, dung lượng, tỷ lệ miss và mức tải lên hệ thống phía sau.
4. Lựa chọn chính sách điền cache, thay thế, hết hạn và cập nhật theo nhu cầu về hiệu năng lẫn độ mới của dữ liệu.
5. Phân tích lỗi **dữ liệu cũ (stale data)** do cập nhật, xóa, đồng thời và truyền sự kiện chậm; nêu cách giảm rủi ro và kiểm thử.

Bài thuộc chương **Hiệu năng và tin cậy** của học phần **Nền tảng khoa học máy tính (COMPUTER_SCIENCE_FUNDAMENTALS)**. Các khái niệm kết nối tư duy thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu với cách chương trình hoạt động trong thực tế.

## 1. Vì sao phải dùng cache?

Hãy xét trang thông tin một sản phẩm. Mỗi lần người dùng mở trang, máy chủ có thể cần truy vấn tên, mô tả, ảnh, giá bán và số lượng hàng còn lại. Nếu một triệu lượt xem cùng yêu cầu một thông tin ít thay đổi, việc liên tục tính toán hoặc truy vấn dữ liệu giống nhau sẽ tốn CPU, I/O, băng thông và thời gian.

**Cache** lưu tạm kết quả đã có để lần truy cập tiếp theo có thể dùng lại nhanh hơn. Đây thường là **bản sao** của dữ liệu hoặc kết quả tính toán; dữ liệu gốc vẫn do một thành phần khác quản lý.

Ví dụ:

- **Nguồn có thẩm quyền:** bảng sản phẩm trong cơ sở dữ liệu.
- **Cache:** bản sao thông tin sản phẩm trong RAM của dịch vụ hoặc hệ thống cache dùng chung.
- **Cache hit:** đã có bản sao hợp lệ theo chính sách cache; trả về nhanh.
- **Cache miss:** không có bản sao dùng được; truy cập nguồn có thẩm quyền rồi có thể lưu kết quả.
- **Stale data:** cache trả dữ liệu đã lỗi thời so với trạng thái mới nhất của nguồn.

~~~mermaid
flowchart LR
    U[Người dùng] --> A[Dịch vụ ứng dụng]
    A -->|1. Tra khóa| C[(Cache)]
    C -->|Hit: trả dữ liệu| A
    A -->|Miss: đọc nguồn| D[(Cơ sở dữ liệu)]
    D -->|Kết quả| A
    A -->|Điền cache| C
~~~

Sơ đồ minh họa luồng **cache-aside**: ứng dụng tự kiểm tra cache rồi đọc cơ sở dữ liệu khi miss. Trong trường hợp hit, mũi tên đọc từ cơ sở dữ liệu không diễn ra.

Cache đánh đổi **bộ nhớ và độ phức tạp đồng bộ** lấy tốc độ. Mục tiêu không phải để mọi dữ liệu luôn nằm trong cache, mà là giảm chi phí truy cập trung bình và bảo vệ thành phần đắt hơn mà vẫn đáp ứng yêu cầu về tính đúng đắn.

## 2. Tính cục bộ: lý do cache thường có hiệu quả

Một chương trình hiếm khi truy cập tất cả dữ liệu với xác suất như nhau. Các yêu cầu thường tập trung vào một nhóm nhỏ dữ liệu hoặc các vị trí nằm gần nhau. Đó là **tính cục bộ (locality)**.

### 2.1. Cục bộ theo thời gian (temporal locality)

Nếu một mục vừa được dùng, khả năng nó được dùng lại trong thời gian gần có thể cao.

Ví dụ:

- Người dùng mở cùng trang sản phẩm nhiều lần.
- Một vòng lặp liên tục đọc biến đếm hoặc cùng phần tử cấu hình.
- Nhiều yêu cầu cùng hỏi tỷ giá, danh mục hàng hóa hay trang chủ.
- Trình biên dịch hoặc cơ sở dữ liệu thực hiện lặp lại một thao tác trên cùng cấu trúc.

Một cache có giới hạn dung lượng thường ưu tiên giữ những mục được truy cập gần đây vì giả thuyết cục bộ theo thời gian, dù quy luật này không đúng với mọi tải công việc.

### 2.2. Cục bộ theo không gian (spatial locality)

Nếu chương trình vừa truy cập một địa chỉ, có khả năng nó sẽ sớm truy cập các địa chỉ gần đó.

Ví dụ: khi duyệt tuần tự mảng trong bộ nhớ, CPU có thể lấy cả **cache line** chứa nhiều phần tử liên tiếp. Những phần tử kế tiếp vì thế đã ở gần bộ xử lý.

~~~c
// Ví dụ mảng hai chiều kiểu C được lưu theo thứ tự hàng (row-major).
for (int row = 0; row < ROWS; row++) {
    for (int col = 0; col < COLS; col++) {
        total += a[row][col];  // Duyệt liên tiếp trong mỗi hàng.
    }
}

// Đổi thứ tự hai vòng lặp có thể tạo nhiều bước nhảy trong bộ nhớ.
for (int col = 0; col < COLS; col++) {
    for (int row = 0; row < ROWS; row++) {
        total += a[row][col];
    }
}
~~~

Với mảng lớn vượt khả năng chứa của cache, cách duyệt theo hàng thường tận dụng cục bộ không gian tốt hơn. Mức chênh lệch thực tế phụ thuộc kích thước mảng, cache line, bộ tiền nạp dữ liệu (*prefetcher*), trình biên dịch và phần cứng; cần đo thay vì khẳng định mọi lần chạy đều nhanh hơn.

### 2.3. Cục bộ xuất hiện ở nhiều tầng

| Tầng | Dữ liệu được lưu gần nơi sử dụng | Lợi ích hoặc lưu ý |
|---|---|---|
| CPU L1/L2/L3 | Cache line của bộ nhớ chính | Giảm thời gian chờ truy cập RAM; phần lớn do phần cứng quản lý. |
| Hệ điều hành | Trang tệp trong page cache | Giảm lần đọc đĩa; không đồng nghĩa dữ liệu đã được ghi bền vững xuống đĩa. |
| Cơ sở dữ liệu | Trang dữ liệu, chỉ mục trong buffer pool; đôi khi cache kết quả | Giảm I/O hoặc tính toán lặp; phụ thuộc cấu hình và kiểu truy vấn. |
| Dịch vụ ứng dụng | Đối tượng, cấu hình, kết quả truy vấn | Tránh tính toán hoặc gọi dịch vụ phía sau; cần chính sách hết hạn. |
| Cache phân tán | Các bản sao ở bộ nhớ của hệ thống như Redis | Chia sẻ dữ liệu giữa nhiều tiến trình; phát sinh chi phí mạng và vận hành. |
| Trình duyệt/CDN | Tệp tĩnh, phản hồi HTTP | Giảm độ trễ tới người dùng và lưu lượng vào máy chủ gốc; có nhiều bản sao cần đồng bộ. |

Cần phân biệt hai nghĩa thường gặp: **cache line** của CPU phục vụ tính cục bộ ở mức địa chỉ; **cache key** của ứng dụng phục vụ việc tra cứu một mục dữ liệu logic. Cả hai đều khai thác khả năng dùng lại nhưng có cơ chế và rủi ro khác nhau.

## 3. Cache có thực sự làm hệ thống nhanh hơn?

Giả sử:

- Xác suất hit là \(h\).
- Một hit mất \(T_h\) mili giây.
- Một miss, tính cả việc truy cập nguồn, mất \(T_m\) mili giây.

Độ trễ trung bình xấp xỉ:

\[
T_{\mathrm{avg}} = hT_h + (1-h)T_m
\]

Nếu \(h=0{,}90\), \(T_h=2\) ms và \(T_m=50\) ms:

\[
T_{\mathrm{avg}} = 0{,}9 \times 2 + 0{,}1 \times 50 = 6{,}8\ \mathrm{ms}
\]

Đây là mô hình đơn giản, giả định đo trong cùng điều kiện và độ trễ miss đã bao gồm công việc liên quan. Trong thực tế còn có chi phí kiểm tra cache, tuần tự hóa, mạng, ghi cache và tranh chấp tài nguyên.

Với **10.000 yêu cầu/giây** và tỷ lệ hit 90%, phía sau vẫn nhận khoảng **1.000 miss/giây**. Nếu cơ sở dữ liệu chỉ chịu được 500 truy vấn/giây, cache chưa đủ bảo vệ hệ thống dù độ trễ trung bình trông tốt.

Ba hệ quả cần nhớ:

1. **Hit ratio cao chưa chắc là hệ thống tốt.** Có thể phần lớn hit là các yêu cầu rẻ, còn các yêu cầu đắt vẫn miss.
2. **Độ trễ p95/p99 có thể vẫn cao.** Nếu 10% yêu cầu miss và miss chậm, một phần đáng kể các phân vị đuôi sẽ phản ánh độ trễ miss.
3. **Warm cache khác cold cache.** Khi khởi động lại hoặc xóa nhiều khóa, các miss đồng thời có thể tạo đột biến tải lên cơ sở dữ liệu.

Đo hiệu quả bằng cả tỷ lệ hit, thời gian hit/miss, dung lượng cache, độ trễ từng phân vị, lưu lượng đến nguồn và tỷ lệ lỗi. Khi đánh giá một thay đổi, hãy so sánh trên tải truy cập có tính đại diện, không chỉ một lần benchmark thuận lợi.

## 4. Ba quyết định nền tảng: khóa, chứa gì và giữ bao lâu

### 4.1. Chọn khóa cache đúng

**Cache key** phải phân biệt tất cả yếu tố có thể khiến kết quả khác nhau. Ví dụ, kết quả tìm sản phẩm phụ thuộc mã danh mục, bộ lọc, ngôn ngữ, trang, quyền truy cập và đôi khi phiên bản dữ liệu.

Một khóa quá thô như `search:shoes` có thể trả sai kết quả cho yêu cầu khác ngôn ngữ hoặc bộ lọc. Với nội dung cá nhân hóa, quên định danh người dùng hoặc phạm vi quyền còn có thể làm lộ dữ liệu giữa các tài khoản.

Ví dụ khóa có chủ đích:

~~~text
product:42:lang=vi
search:category=shoes:sort=price_asc:page=2:lang=vi
account:tenant_7:user_123:permissions_rev=9
~~~

Định dạng cụ thể tùy hệ thống; quan trọng là các tham số ảnh hưởng tới dữ liệu và phạm vi truy cập đều được tính tới. Không đặt thông tin nhạy cảm như mật khẩu hay access token trực tiếp vào khóa dễ bị ghi log.

### 4.2. Chọn dung lượng và chính sách thay thế

Cache có dung lượng hữu hạn. Khi đầy, hệ thống phải loại một số mục (*eviction*):

| Chính sách | Ý tưởng | Khi nào phù hợp / giới hạn |
|---|---|---|
| LRU (Least Recently Used) | Loại mục ít được truy cập gần đây nhất | Tận dụng cục bộ theo thời gian; có thể kém với quét dữ liệu một lần rất lớn. |
| LFU (Least Frequently Used) | Ưu tiên giữ mục được truy cập nhiều | Hợp với nhóm mục phổ biến ổn định; cần cơ chế giảm ảnh hưởng của lịch sử cũ. |
| FIFO | Loại mục vào cache sớm nhất | Dễ triển khai nhưng không xét mức độ hữu dụng hiện tại. |
| TTL | Mục tự hết hạn sau một khoảng thời gian | Giới hạn thời gian sử dụng một mục; **TTL là chính sách hết hạn, không phải một thuật toán eviction theo độ phổ biến**. |

Các hệ thống thực tế có thể kết hợp TTL và cơ chế thay thế theo dung lượng. TTL ngắn thường giảm nguy cơ dùng dữ liệu cũ nhưng tăng miss; TTL dài cải thiện khả năng hit nhưng kéo dài thời gian tồn tại của bản sao chưa cập nhật.

### 4.3. Chọn mức độ mới bắt buộc

Không có một TTL đúng cho mọi loại dữ liệu:

- Ảnh phiên bản theo tên tệp có thể cache lâu nếu URL đổi khi nội dung đổi.
- Bài viết hay danh mục ít thay đổi có thể chấp nhận độ trễ cập nhật vài chục giây.
- Giá khuyến mại cần quy tắc rõ ràng về thời điểm có hiệu lực.
- **Tồn kho, số dư, quyền truy cập, trạng thái thanh toán** có thể cần đọc hoặc xác nhận lại ở nguồn có thẩm quyền trước thao tác quyết định.

**Một cache hit chỉ cho biết mục còn hợp lệ theo *chính sách cache*. Nó không chứng minh dữ liệu giống trạng thái mới nhất của nguồn.** Đó là khác biệt giữa *freshness* và *correctness*.

## 5. Cách điền và cập nhật cache

### 5.1. Cache-aside (lazy loading)

Ứng dụng đọc cache trước. Nếu miss, đọc cơ sở dữ liệu rồi ghi kết quả vào cache.

- **Ưu điểm:** chỉ lưu dữ liệu được truy cập; tương đối dễ thêm vào ứng dụng sẵn có.
- **Nhược điểm:** miss đầu tiên chậm; ứng dụng tự xử lý vô hiệu hóa, cạnh tranh ghi và lỗi cache.
- **Cập nhật thường gặp:** ghi nguồn có thẩm quyền thành công, sau đó xóa khóa liên quan trong cache để lần đọc tiếp theo tải mới.

### 5.2. Read-through

Thành phần cache chủ động gọi bộ nạp dữ liệu khi miss; ứng dụng chỉ yêu cầu theo khóa. Điều này gom logic nạp dữ liệu vào một nơi, nhưng vẫn cần quy tắc hết hạn và đồng bộ với cập nhật ở nguồn.

### 5.3. Write-through và write-behind

| Kiểu ghi | Hành vi điển hình | Đánh đổi |
|---|---|---|
| Write-through | Mỗi lần ghi đi qua lớp cache, lớp này cập nhật cache và nguồn theo giao thức đã thiết kế | Dễ duy trì bản sao mới hơn trong một luồng ghi thống nhất; tăng độ trễ ghi; không tự giải quyết mọi ghi ngoài luồng. |
| Write-behind / write-back | Ghi vào lớp cache trước, đẩy xuống nguồn sau | Có thể tăng tốc ghi nhưng có nguy cơ mất dữ liệu chưa ghi bền vững, sai thứ tự hoặc khó phục hồi. |
| Cache-aside + invalidate | Ứng dụng cập nhật nguồn, rồi xóa cache | Đơn giản cho nhiều ứng dụng đọc nhiều; tồn tại khoảng thời gian dữ liệu cũ và các race đồng thời. |

Không suy ra rằng write-through luôn bảo đảm nhất quán mạnh. Điều đó còn tùy thứ tự xác nhận, lỗi từng bước, nhiều bản sao, giao dịch và khả năng có tác nhân cập nhật trực tiếp vào cơ sở dữ liệu.

## 6. Vì sao vô hiệu hóa cache khó?

**Vô hiệu hóa (invalidation)** là đánh dấu một bản sao không còn được phép dùng theo chính sách đã chọn. Khó khăn nảy sinh khi dữ liệu được cập nhật ở nhiều nơi và nhiều thao tác chồng lên nhau.

### 6.1. Cập nhật và xóa dữ liệu

Giả sử cache đang chứa `product:42 → price=100`, sau đó cơ sở dữ liệu đổi giá thành 120. Nếu không cập nhật hoặc xóa bản sao, ứng dụng vẫn trả 100. Tình huống xóa sản phẩm cũng tương tự: cache có thể tiếp tục hiển thị sản phẩm đã bị xóa.

Với cập nhật nhiều bảng hoặc dữ liệu tổng hợp, một thay đổi còn có thể ảnh hưởng nhiều khóa: chi tiết sản phẩm, danh sách danh mục, kết quả tìm kiếm, thống kê. Việc xác định **những khóa bị ảnh hưởng** thường phức tạp hơn thao tác xóa khóa.

### 6.2. Race: dữ liệu cũ quay trở lại sau khi đã xóa cache

Xét hai yêu cầu đồng thời; ban đầu cơ sở dữ liệu chứa giá 100:

| Thứ tự | Yêu cầu A: đọc | Yêu cầu B: cập nhật |
|---|---|---|
| 1 | Cache miss; bắt đầu đọc DB và lấy giá **100** | |
| 2 | Chưa kịp điền cache | DB ghi giá **120** và commit |
| 3 | | Xóa `product:42` khỏi cache |
| 4 | Điền cache bằng giá **100** đã đọc trước đó | |
| 5 | Những người đọc tiếp theo nhận **100** đến khi mục bị thay thế hoặc hết hạn | |

Như vậy quy tắc “ghi DB rồi xóa cache” tuy hữu ích vẫn có cửa sổ race. Chỉ thêm TTL giới hạn tuổi của mục theo chính sách, không tạo ra bảo đảm nhất quán tức thì.

### 6.3. Phân tán và sự kiện đến chậm

Nếu ba máy chủ có cache RAM riêng, xóa tại máy A không tự động xóa ở B và C. Với cache phân tán, các tầng trình duyệt và CDN vẫn có thể giữ bản sao khác. Nếu truyền sự kiện qua hàng đợi, sự kiện có thể đến muộn, lặp lại hoặc sai thứ tự; mạng còn có thể phân hoạch tạm thời.

Một lỗi nguy hiểm: người dùng bị thu hồi quyền nhưng một bản sao thông tin quyền cũ vẫn cho phép hành động nhạy cảm. Với các quyết định bảo mật, thiết kế phải xác định được điểm kiểm tra có thẩm quyền và quy tắc xử lý khi không thể xác nhận dữ liệu mới.

## 7. Các cách kiểm soát dữ liệu cũ

Không phương pháp riêng lẻ nào giải quyết mọi tình huống; cần chọn dựa trên ngưỡng chấp nhận dữ liệu cũ và mô hình lỗi.

| Cách làm | Cơ chế | Giới hạn chính |
|---|---|---|
| TTL | Tự coi mục hết hạn sau thời gian định trước | Có khoảng thời gian dùng bản sao cũ; miss và tải nguồn tăng khi TTL ngắn. |
| Invalidate khi ghi | Sau khi thay đổi nguồn thành công, xóa các khóa bị ảnh hưởng | Cần tìm đủ khóa, xử lý race và lỗi giữa commit với thao tác xóa. |
| Cập nhật cache khi ghi | Thay nội dung cache bằng giá trị mới | Có thể bị ghi đè bởi thao tác đồng thời, cập nhật thiếu hoặc sai thứ tự. |
| Khóa có phiên bản | Đưa số phiên bản hoặc hash nội dung vào khóa, ví dụ `product:42:v8` | Phải biết **phiên bản hiện hành** từ một cơ chế đủ tin cậy; nếu con trỏ phiên bản cũ thì vẫn có thể đọc dữ liệu cũ. |
| Sự kiện thay đổi | Sau cập nhật, phát sự kiện để các cache liên quan xóa/làm mới | Phải xử lý mất, trễ, trùng, đảo thứ tự và phát lại sự kiện. |
| Revalidation | Kiểm tra lại với nguồn bằng phiên bản/ETag hoặc truy vấn có điều kiện | Thêm lượt trao đổi; chất lượng phụ thuộc độ tin cậy của thông tin phiên bản. |
| Bỏ qua cache khi quyết định quan trọng | Xác nhận dữ liệu ở nguồn giao dịch trước khi ra quyết định | Tăng độ trễ và tải nguồn nhưng giúp tránh phụ thuộc vào bản sao cũ. |

Một số kỹ thuật bổ trợ:

- **Thứ tự commit rồi invalidate:** không xóa cache *trước* khi giao dịch nguồn thành công, vì một lượt đọc xen giữa có thể tải lại giá trị cũ.
- **Generation/version token hoặc compare-and-set:** khi bắt đầu tải, ghi nhận phiên bản; trước lúc điền cache phải kiểm tra phiên bản vẫn tương ứng. Đọc/so sánh/ghi phải có cơ chế đồng bộ thích hợp, nếu không vẫn có race.
- **Outbox/CDC:** ghi dấu hiệu thay đổi trong cùng giao dịch với dữ liệu, rồi chuyển thành sự kiện; giảm nguy cơ commit thành công nhưng bỏ sót thông báo, tuy người tiêu thụ vẫn phải xử lý trễ và lặp.
- **Idempotency và phiên bản tăng dần:** xử lý lại một sự kiện không gây thêm tác dụng sai; tránh để sự kiện cũ ghi đè nội dung mới.
- **Ghi đè bằng khóa nội dung:** với tài nguyên tĩnh, URL chứa hash nội dung khiến bản mới có khóa khác, giảm nhu cầu xóa các bản cũ; vẫn cần cập nhật tham chiếu tới URL mới.
- **Giảm tính cục bộ bị lệch:** dữ liệu “nóng” và dữ liệu bị quét một lần nên được giám sát riêng để tránh cache đầy bởi những mục ít tái sử dụng.

Trường hợp yêu cầu **đọc ngay giá trị mới nhất sau ghi**, ví dụ người dùng đổi mật khẩu hay hệ thống duyệt thanh toán, cần thiết kế theo bảo đảm nhất quán của nguồn và tuyến đọc. TTL hay sự kiện bất đồng bộ chỉ đáp ứng độ mới *có giới hạn mong muốn*, không tự cung cấp tính tuyến tính (*linearizability*).

## 8. Ví dụ lập trình: cache-aside có TTL

Đoạn mã Python sau minh họa cache trong bộ nhớ một tiến trình. Hai hàm truy cập cơ sở dữ liệu được giả định đã tồn tại và thao tác ghi phải commit trước khi trả về.

~~~python
from time import monotonic

TTL_SECONDS = 10
cache = {}  # key -> (expires_at, product)

def get_product(product_id):
    key = f"product:{product_id}"
    now = monotonic()
    entry = cache.get(key)

    if entry is not None:
        expires_at, product = entry
        if now < expires_at:
            return product                  # Cache hit

    product = db_get_product(product_id)    # Cache miss; có thể trả None
    cache[key] = (monotonic() + TTL_SECONDS, product)
    return product

def change_price(product_id, new_price):
    db_update_price_and_commit(product_id, new_price)
    cache.pop(f"product:{product_id}", None)
~~~

Vì sao dùng `monotonic()`? Đồng hồ đơn điệu phù hợp để đo khoảng thời gian trong **cùng một tiến trình**: thay đổi giờ hệ thống không làm TTL bị nhảy bất thường. Không lưu thời điểm đơn điệu để so sánh giữa các máy hoặc qua lần khởi động khác.

Đoạn mã có các giới hạn cố ý để dễ học:

1. Từ điển chưa giới hạn dung lượng; ứng dụng thật cần chính sách eviction.
2. Không có khóa đồng bộ khi nhiều luồng đọc/ghi, không xử lý **cache stampede** và race ở mục 6.2.
3. Cache chỉ tồn tại trong một tiến trình; tiến trình khác không nhận lệnh xóa.
4. Kết quả `None` cũng được cache 10 giây (*negative caching*), có thể làm một sản phẩm mới tạo chưa xuất hiện ngay. Cần chọn TTL riêng nếu cache kết quả không tồn tại.
5. Khi cache lỗi hoặc dữ liệu cần nhất quán giao dịch, ứng dụng phải có đường đọc nguồn thích hợp; riêng mã ví dụ chưa mô tả cơ chế chịu lỗi.

Trong hệ thống nhiều tiến trình, có thể dùng cache chung, thông báo vô hiệu hóa, hoặc khóa có phiên bản để giảm các bất cập. Tuy nhiên, việc dùng Redis thay cho từ điển **không tự động sửa race**: đó là vấn đề thứ tự cập nhật, phiên bản và bảo đảm nhất quán.

## 9. Mạng và web: cache HTTP, trình duyệt, CDN

Ở web, bản sao có thể nằm trong trình duyệt, proxy, CDN và máy chủ ứng dụng. Phản hồi HTTP có thể chỉ định:

~~~http
Cache-Control: public, max-age=60
ETag: "product-list-v17"
~~~

- `max-age=60` cho phép coi phản hồi còn mới theo quy tắc HTTP trong tối đa 60 giây; sau đó cache cần xác thực lại hoặc lấy mới nếu muốn dùng.
- `ETag` là định danh phiên bản của biểu diễn tài nguyên. Với `If-None-Match`, máy chủ có thể trả **304 Not Modified** nếu phiên bản chưa đổi, giúp giảm băng thông.
- `public` cho phép cache dùng chung lưu phản hồi khi các điều kiện khác cho phép; chỉ nên áp dụng khi nội dung phù hợp để chia sẻ.
- Với dữ liệu cá nhân hóa cần lựa chọn `private`, `no-store` hoặc cơ chế phân vùng/phân biệt phù hợp; `Vary` cũng ảnh hưởng đến cách tạo khóa cache cho các biến thể phản hồi.
- `stale-while-revalidate` có thể cho phép tạm phục vụ bản cũ trong lúc làm mới. Chỉ dùng khi bài toán chấp nhận được độ cũ này.

Khi thay một tệp JavaScript/CSS dùng chung, chiến lược phổ biến là tên tệp gắn hash, ví dụ `app.3f8a.js`. Nội dung mới có URL mới nên không phụ thuộc vào việc tất cả CDN edge xóa bản cũ tức thì. Với giá, quyền hoặc kết quả giao dịch, chiến lược “chỉ đổi URL” chưa giải quyết được dữ liệu động và trạng thái quyền.

## 10. Cache giúp hiệu năng nhưng cũng có thể làm giảm tin cậy

Một cache hữu ích phải có hành vi rõ ràng khi cache hoặc nguồn gặp sự cố:

**Cache stampede:** nhiều yêu cầu cùng miss một khóa nổi tiếng, chẳng hạn ngay khi TTL hết hạn, rồi cùng gọi DB. Biện pháp gồm gộp yêu cầu đang tải (*single-flight/request coalescing*), khóa ngắn hạn theo khóa, làm mới sớm, hoặc cho phép dùng bản cũ trong thời gian có giới hạn đối với dữ liệu không nhạy cảm. Khóa cần giới hạn thời gian, tránh một tác vụ chết giữ khóa vĩnh viễn.

**Cache avalanche:** hàng loạt khóa hết hạn cùng lúc hoặc cache mất dữ liệu do khởi động lại. Có thể phân tán TTL bằng một khoảng ngẫu nhiên nhỏ (*jitter*), nạp trước dữ liệu nóng và giới hạn tốc độ fallback xuống nguồn.

**Cache penetration:** yêu cầu liên tục đến các khóa không tồn tại, tất cả đều đi tới DB. Negative caching với TTL ngắn hoặc kiểm tra đầu vào có thể giảm tải; phải chú ý dữ liệu vừa được tạo không bị che bởi “không tồn tại” quá lâu.

**Cache unavailable:** nếu cache chung mất kết nối, việc bỏ qua cache và dồn tất cả truy vấn tới DB có thể làm DB quá tải. Cần timeout ngắn, giới hạn số yêu cầu đồng thời, cơ chế ngắt mạch (*circuit breaker*), giới hạn tốc độ và phương án suy giảm chức năng. Với dữ liệu ảnh hưởng an toàn hoặc quyền truy cập, không được tự động coi bản cũ là đúng chỉ để giữ tốc độ.

**Cache không phải bản sao lưu:** dữ liệu cache có thể bị loại hoặc mất khi khởi động lại. Không lưu thông tin quan trọng mà chỉ tồn tại ở cache trừ khi hệ thống được thiết kế rõ ràng cho độ bền và cơ chế khôi phục tương ứng.

## 11. Thiết kế cache theo yêu cầu nghiệp vụ

Giả sử một cửa hàng có ba loại dữ liệu:

| Dữ liệu | Tính cục bộ / tần suất thay đổi | Cách tiếp cận tham khảo |
|---|---|---|
| Ảnh sản phẩm gắn hash | Nhiều lượt dùng lại, nội dung bất biến theo URL | Cache dài ở trình duyệt/CDN; tạo URL mới khi đổi nội dung. |
| Tên và mô tả sản phẩm | Đọc nhiều, sửa ít | Cache-aside, TTL theo yêu cầu, xóa/đổi phiên bản sau khi sửa; đo độ trễ truyền sự kiện. |
| Số lượng có thể bán | Đọc nhiều nhưng thay đổi theo đơn hàng | Có thể cache để **hiển thị gần đúng**, nhưng quyết định đặt hàng phải kiểm tra và giữ hàng bằng giao dịch/điều kiện nguyên tử ở nguồn. |

Ví dụ phản ví dụ: hai khách cùng nhìn thấy “còn 1 sản phẩm” từ cache. Nếu cả hai đơn đều được chấp nhận chỉ dựa trên số 1 đó, cửa hàng bán vượt tồn kho. Cách đúng là dùng thao tác có điều kiện ở nguồn (chẳng hạn cập nhật số lượng chỉ nếu còn đủ trong một giao dịch). Cache chỉ cải thiện việc **hiển thị**, không thay thế bất biến “không bán quá số lượng”.

Trước khi thêm cache, nên trả lời các câu hỏi:

1. **Nguồn có thẩm quyền** là đâu? Có bao nhiêu đường ghi vào nguồn?
2. Người dùng chịu được bản sao cũ tối đa bao lâu, với từng loại dữ liệu?
3. Khóa cache có chứa đủ tham số, phạm vi tài khoản và phiên bản quyền không?
4. Sau khi sửa/xóa, cần xử lý những khóa và tầng cache nào?
5. Nếu cache mất toàn bộ dữ liệu hoặc trở nên chậm, nguồn có chịu được tải miss không?
6. Sẽ đo tỷ lệ hit, tải nguồn, độ trễ p95/p99, lỗi và **độ tuổi dữ liệu cũ** như thế nào?

Các câu trả lời quyết định chiến lược. Không nên chọn TTL tùy ý chỉ vì một giá trị đã được dùng ở hệ thống khác.

## 12. Kiểm thử và quan sát

Các kiểm thử có giá trị thường nhắm vào **thứ tự sự kiện**, không chỉ kiểm tra hai lần gọi hàm có trả cùng kết quả:

- **Hit/miss/TTL:** lần đầu miss, lần kế tiếp hit, hết TTL thì đọc nguồn. Nên dùng đồng hồ giả lập để kiểm tra chính xác ranh giới hết hạn.
- **Cập nhật và xóa:** sau commit, các khóa liên quan được vô hiệu hóa; thao tác ghi thất bại không làm cache tuyên bố dữ liệu mới đã tồn tại.
- **Race tái điền:** cố tình dừng một reader giữa đọc DB và ghi cache, cho writer commit và xóa, sau đó thả reader; kiểm tra chính sách phiên bản có ngăn giá trị cũ quay lại không.
- **Phân tán:** mô phỏng sự kiện tới muộn, lặp, đảo thứ tự và máy tiêu thụ khởi động lại.
- **Tải cao/cold start:** cho nhiều yêu cầu cùng miss khóa nóng; xác nhận giới hạn số truy vấn DB đồng thời và hành vi suy giảm.
- **Phân vùng quyền:** yêu cầu của người dùng/tenant khác nhau không trả nhầm bản sao; thay đổi quyền được áp dụng theo yêu cầu bảo mật.

Khi vận hành, theo dõi ít nhất: tỷ lệ hit/miss theo nhóm khóa, latency cache và DB, kích thước bộ nhớ, số khóa bị loại/hết hạn, số lần timeout, tỷ lệ lỗi, lượng yêu cầu tải lại, độ trễ từ **DB commit đến invalidation**, độ mới đo được và p95/p99 ở người dùng. Không ghi nội dung riêng tư vào log chỉ để đo cache.

## 13. Tự kiểm tra

**Câu 1.** Một cache có \(h=80\%\), \(T_h=1\) ms, \(T_m=41\) ms. Độ trễ trung bình theo mô hình đơn giản là bao nhiêu?

**Đáp án:** \(0{,}8 \times 1 + 0{,}2 \times 41 = 9\) ms. Cứ 1.000 yêu cầu thì dự kiến khoảng 200 yêu cầu vẫn cần đường miss.

**Câu 2.** Vì sao duyệt mảng theo thứ tự liên tiếp thường hiệu quả hơn nhảy ngẫu nhiên qua nhiều vị trí?

**Đáp án:** Tính cục bộ theo không gian giúp các phần tử gần nhau được mang vào cùng cache line; cách duyệt tuần tự còn thường giúp bộ tiền nạp dữ liệu phát huy tác dụng.

**Câu 3.** Sau khi DB cập nhật và cache đã được xóa, liệu cache có thể chứa giá cũ trở lại không?

**Đáp án:** Có. Một reader có thể đọc giá cũ trước commit nhưng điền cache sau khi writer xóa. Cần xem xét phối hợp bằng phiên bản, generation token, điều kiện ghi và đồng bộ, hoặc chấp nhận độ cũ trong thời gian giới hạn.

**Câu 4.** Một trang hiển thị tồn kho bằng cache 5 giây. Có thể dùng chính giá trị đó để xác nhận bán món hàng cuối cùng không?

**Đáp án:** Không nên. Cần xác nhận và cập nhật tồn kho bằng thao tác có điều kiện/giao dịch tại nguồn có thẩm quyền.

**Câu 5.** Cache đạt hit ratio 99% nhưng DB liên tục quá tải. Điều gì cần kiểm tra?

**Gợi ý:** Tổng request/giây và số miss tuyệt đối, chi phí mỗi miss, các đợt miss đồng loạt, khóa nóng, phân bố tải và những truy vấn đắt đi vòng ngoài cache.

## 14. Ghi nhớ

- **Tính cục bộ** giải thích vì sao nhiều lần truy cập có thể dùng lại dữ liệu vừa dùng hoặc dữ liệu ở gần nhau.
- **Cache** có thể giảm độ trễ và số lần truy cập nguồn nhưng thêm một hoặc nhiều bản sao cần quản lý.
- **TTL, eviction, invalidation và consistency** là các vấn đề khác nhau: hết hạn hoặc loại một mục không chứng minh bản sao đang sử dụng là mới nhất.
- **Bài toán khó nhất thường nằm ở thay đổi và đồng thời:** cache bị xóa chưa chắc ngăn được dữ liệu cũ quay trở lại; nhiều tầng cache càng làm việc đồng bộ phức tạp.
- **Đúng đắn trước, tối ưu sau:** xác định dữ liệu nào được phép cũ, bảo vệ thao tác quan trọng ở nguồn có thẩm quyền, rồi đo hiệu năng và tình trạng dữ liệu cũ bằng kiểm thử thực tế.

### Thuật ngữ chính

| Thuật ngữ | Nghĩa |
|---|---|
| Cache hit / miss | Tìm thấy / không tìm thấy bản sao có thể dùng theo chính sách. |
| Temporal / spatial locality | Cục bộ theo thời gian / theo không gian. |
| TTL (Time to Live) | Thời gian hiệu lực của mục cache theo chính sách. |
| Eviction | Loại mục để giải phóng dung lượng hoặc theo cơ chế quản lý cache. |
| Invalidation | Làm cho bản sao không còn được dùng theo quy tắc đã đặt. |
| Stale data | Dữ liệu trong bản sao không còn phản ánh trạng thái mới nhất của nguồn. |
| Cache-aside | Ứng dụng tự đọc cache, tải từ nguồn khi miss và tự xử lý vô hiệu hóa. |
| Stampede | Nhiều lượt miss đồng thời gây dồn tải về nguồn. |
| Source of truth | Thành phần có thẩm quyền quyết định trạng thái dữ liệu đúng. |
