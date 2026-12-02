# Mô hình I/O và đơn vị truyền dữ liệu theo khối

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta học cách tổ chức dữ liệu bằng mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị. Khi dữ liệu lớn hơn bộ nhớ chính, một thao tác có thể mất nhiều thời gian vì phải đưa dữ liệu từ thiết bị lưu trữ vào RAM. Khi đó, chỉ đếm số phép so sánh hoặc số lần truy cập phần tử là chưa đủ. Ta cần hiểu dữ liệu được truyền giữa các mức bộ nhớ theo từng khối như thế nào.

**Mô hình I/O** (I/O model, hay external-memory model) mô tả chi phí của thuật toán bằng số lần truyền khối dữ liệu giữa bộ nhớ ngoài và bộ nhớ trong. Đơn vị truyền khối quyết định một lần đọc hoặc ghi mang theo bao nhiêu dữ liệu. Mô hình này giải thích vì sao quét tuần tự thường hiệu quả, vì sao cây B phù hợp với chỉ mục trên đĩa và vì sao một thuật toán có ít phép tính vẫn có thể chậm nếu tạo quá nhiều lần đọc ngẫu nhiên.

## 1. Vì sao phải mô hình hóa I/O?

RAM có độ trễ thấp và hỗ trợ truy cập trực tiếp đến địa chỉ bất kỳ. Thiết bị lưu trữ như SSD và HDD có dung lượng lớn hơn nhưng cách truy cập, độ trễ và thông lượng khác nhau. Đọc một bản ghi từ thiết bị lưu trữ thường không chỉ đưa đúng bản ghi đó vào RAM; hệ thống truyền một đơn vị dữ liệu lớn hơn, chẳng hạn một page hoặc một block.

Hãy tưởng tượng một tệp có vài trăm triệu bản ghi. Nếu chương trình đọc từng bản ghi bằng một yêu cầu I/O riêng, chi phí thiết lập và chờ cho từng yêu cầu có thể lấn át thời gian xử lý bản ghi. Nếu chương trình đọc một vùng liên tục gồm hàng nghìn bản ghi, một lần truyền có thể phục vụ nhiều thao tác liên tiếp.

Sự khác biệt này tạo ra hai kiểu truy cập:

- **Tuần tự (sequential):** đọc hoặc ghi các vùng dữ liệu liền kề theo thứ tự. Hệ thống có thể gom yêu cầu, đọc trước và tận dụng thông lượng cao.
- **Ngẫu nhiên (random):** truy cập các vùng cách xa nhau, thường phải chờ nhiều lần đọc riêng biệt. Trên HDD, việc di chuyển đầu đọc có thể rất tốn kém; trên SSD, không có đầu đọc cơ học nhưng độ trễ của nhiều yêu cầu nhỏ và chi phí điều khiển vẫn đáng kể.

Mục tiêu của thiết kế ngoài bộ nhớ là tổ chức dữ liệu và thứ tự thao tác sao cho mỗi lần I/O mang về nhiều dữ liệu hữu ích, giảm số lần truyền khối và tận dụng các lần đọc đã có trong bộ nhớ đệm.

## 2. Mô hình I/O hai mức

Mô hình I/O cơ bản giả sử có hai mức lưu trữ:

1. **Bộ nhớ trong:** RAM, có dung lượng giới hạn và cho phép CPU xử lý dữ liệu đang nằm trong đó.
2. **Bộ nhớ ngoài:** một tệp hoặc thiết bị lưu trữ có dung lượng lớn hơn, được đọc và ghi theo từng khối.

Ta dùng ba ký hiệu:

| Ký hiệu | Ý nghĩa |
|---|---|
| **N** | Số phần tử dữ liệu cần xử lý |
| **M** | Số phần tử có thể chứa trong bộ nhớ trong |
| **B** | Số phần tử được truyền trong một block |

Giả sử các phần tử có kích thước cố định và một block chứa **B** phần tử liên tiếp. RAM có thể giữ khoảng **M / B** block cùng lúc. Một thao tác đọc block đưa tối đa **B** phần tử từ bộ nhớ ngoài vào RAM; một thao tác ghi block chuyển tối đa **B** phần tử đã xử lý trở lại bộ nhớ ngoài.

**Độ phức tạp I/O** là số lần truyền block mà thuật toán thực hiện. Ta thường ký hiệu số lần đó bằng IO(N; M; B) hoặc viết trực tiếp trong phân tích thuật toán. Mỗi lần đọc một block và mỗi lần ghi một block đều được tính là một I/O.

Ví dụ, nếu tệp có N = 1.000.000 phần tử và mỗi block chứa B = 1.000 phần tử, một lần quét toàn bộ tệp cần khoảng 1.000 lần đọc block. Phân tích theo từng phần tử có thể nói thuật toán xử lý một triệu phần tử; mô hình I/O cho thấy dữ liệu được chuyển vào RAM theo khoảng một nghìn đơn vị.

Mô hình cơ bản thường giả định:

- Dữ liệu trên bộ nhớ ngoài được chia thành các block có kích thước cố định.
- Một block được truyền giữa hai mức bộ nhớ trong một thao tác I/O.
- CPU chỉ thao tác trực tiếp trên dữ liệu đã nằm trong RAM.
- Bộ nhớ trong có thể giữ M phần tử, tương đương khoảng M / B block.
- Chi phí tính toán trong RAM được xem là không đáng kể so với chi phí truyền block.

Đây là mô hình phân tích, không phải mô tả đầy đủ mọi chi tiết của hệ điều hành hay thiết bị. Nó giúp so sánh thuật toán bằng số lần truyền dữ liệu. Khi triển khai thực tế, ta còn phải đo độ trễ, thông lượng, cache, hàng đợi I/O và chi phí hệ thống.

## 3. Block, page và các đơn vị truyền dữ liệu

Trong tài liệu kỹ thuật, các từ *block*, *page*, *sector* và *buffer* đôi khi xuất hiện gần nhau, nhưng chúng không nhất thiết chỉ cùng một đơn vị.

| Khái niệm | Vai trò thường gặp |
|---|---|
| Sector | Đơn vị địa chỉ hóa hoặc ghi đọc ở mức thiết bị; kích thước logic và vật lý có thể khác nhau |
| Block của hệ thống tệp | Đơn vị hệ thống tệp dùng để cấp phát hoặc quản lý vùng dữ liệu |
| Page của hệ điều hành | Đơn vị quản lý bộ nhớ ảo và thường là đơn vị nạp dữ liệu từ tệp vào page cache |
| Page của cơ sở dữ liệu | Đơn vị cơ sở dữ liệu dùng để lưu bản ghi, chỉ mục và metadata trong buffer pool |
| Block trong mô hình I/O | Đơn vị trừu tượng mà thuật toán truyền giữa bộ nhớ ngoài và bộ nhớ trong |

Kích thước các đơn vị trên có thể khác nhau. Một lần đọc page của cơ sở dữ liệu có thể được phục vụ từ page cache của hệ điều hành; một yêu cầu đọc từ tệp có thể được chia thành nhiều thao tác thiết bị hoặc được gộp với yêu cầu lân cận. Vì vậy, không nên mặc định page của cơ sở dữ liệu, page hệ điều hành và block vật lý luôn bằng nhau.

Trong mô hình thuật toán, **B** được tính theo số phần tử dữ liệu trong một block. Khi chuyển sang triển khai, ta thường bắt đầu từ kích thước byte của block hoặc page rồi suy ra số bản ghi có thể chứa.

Nếu một page có **P** byte và mỗi bản ghi cố định chiếm **s** byte, số bản ghi nguyên vẹn có thể chứa trong page xấp xỉ:

~~~text
b = floor(P / s)
~~~

Ví dụ, page 4 KiB có 4.096 byte, mỗi bản ghi chiếm 100 byte. Page chứa được 40 bản ghi, sử dụng 4.000 byte và còn 96 byte chưa đủ cho một bản ghi tiếp theo. Nếu có một triệu bản ghi, số page dữ liệu tối thiểu xấp xỉ:

~~~text
ceil(1.000.000 / 40) = 25.000 page
~~~

Phép tính này chưa tính header của page, slot directory, metadata, căn chỉnh hoặc không gian dành cho cập nhật. Nếu bản ghi có độ dài biến đổi, số bản ghi trên mỗi page không cố định; cần tính theo bố cục thực tế hoặc dùng một ước lượng trung bình có nêu rõ giả định.

Khi bản ghi lớn hơn phần dung lượng còn lại của page, hệ thống có thể chuyển bản ghi sang page overflow, chia bản ghi qua nhiều page hoặc dùng một cơ chế lưu trữ riêng. Quyết định này ảnh hưởng đến số I/O cần thiết để đọc một bản ghi hoàn chỉnh.

## 4. Đọc và ghi theo khối

Giả sử một mảng ngoài bộ nhớ chứa **N** phần tử, mỗi block chứa **B** phần tử. Nếu cần đọc toàn bộ mảng theo thứ tự, ta chia nó thành các đoạn liên tiếp:

~~~text
for mỗi block từ đầu đến cuối tệp:
    đọc block vào RAM
    xử lý các phần tử trong block
    nếu có kết quả cần lưu:
        ghi block kết quả ra tệp
~~~

Số lần đọc để quét toàn bộ tệp là:

~~~text
ceil(N / B)
~~~

Nếu phải ghi toàn bộ kết quả ra một tệp khác, số lần ghi cũng xấp xỉ ceil(N / B). Tổng chi phí có thể gần 2 × ceil(N / B) I/O: một lượt đọc và một lượt ghi.

Nếu chỉ đọc một phần dữ liệu, chi phí phụ thuộc số block chứa phần đó. Nếu các phần tử cần thiết nằm rải rác ở nhiều block, số lần I/O có thể gần số block được chạm tới, ngay cả khi tổng số phần tử cần xử lý nhỏ.

Ví dụ, muốn đọc 100 bản ghi:

- Nếu chúng nằm liên tiếp trong một page có đủ chỗ, có thể chỉ cần một lần đọc page.
- Nếu mỗi bản ghi nằm ở một page khác nhau, có thể cần tới 100 lần đọc page.
- Nếu các page đã nằm trong cache, không nhất thiết phát sinh I/O thiết bị cho từng lần truy cập.

Vì vậy, số bản ghi được yêu cầu không tự quyết định chi phí I/O. Vị trí của bản ghi và cách nhóm chúng theo block cũng quan trọng.

## 5. Truy cập tuần tự và truy cập ngẫu nhiên

Truy cập tuần tự tận dụng việc các phần tử liên tiếp thường nằm trong cùng một số ít block. Một lần đọc block có thể cung cấp nhiều phần tử cho các bước xử lý kế tiếp.

Với N phần tử và B phần tử mỗi block, quét tuần tự có chi phí:

~~~text
O(N / B) I/Os
~~~

Đây là lý do các thao tác như quét toàn bộ bảng, đọc tệp lớn, duyệt danh sách kề trong bố cục liên tục hoặc hợp nhất các luồng đã sắp xếp thường có hiệu năng I/O tốt.

Truy cập ngẫu nhiên có thể cần một lần đọc cho mỗi block mới được chạm tới. Nếu một thuật toán thực hiện K lần truy cập nằm ở K block khác nhau và không có cache hit, chi phí có thể là O(K) I/Os. Một thuật toán chỉ thực hiện vài phép so sánh vẫn có thể tốn nhiều thời gian nếu mỗi phép so sánh buộc phải chờ một page khác.

Với một tệp đã sắp xếp, tìm kiếm nhị phân trên các phần tử có thể cần nhiều lần đọc block. Nếu sau khi đọc một page ta tìm trong RAM và thu hẹp khoảng tìm kiếm theo ranh giới page, số lần đọc giảm theo số tầng chia đôi các page, xấp xỉ O(log₂(N / B)) trong cách tổ chức phù hợp. Một chỉ mục nhiều nhánh như cây B có thể thu hẹp vùng tìm kiếm mạnh hơn: mỗi page chứa nhiều khóa phân cách và các con trỏ đến page con, tạo ra chi phí O(log_B N) I/Os theo giả định fan-out tỷ lệ với B.

Hai con số phản ánh hai cách tổ chức khác nhau. Tìm kiếm nhị phân trên tệp phẳng phải giảm khoảng tìm kiếm qua nhiều lần đọc; cây B dùng mỗi page như một nút có nhiều nhánh để loại bỏ nhiều vùng tìm kiếm sau một lần đọc.

## 6. Vì sao cây B phù hợp với bộ nhớ ngoài?

Cây tìm kiếm nhị phân trong RAM có mỗi nút thường chỉ có một hoặc hai nhánh. Nếu mỗi nút nằm trên một page riêng, tìm kiếm có thể cần nhiều lần đọc page. Cây B và cây B+ tăng số nhánh của mỗi nút để một lần đọc page mang về nhiều khóa phân cách và nhiều con trỏ con.

Giả sử một page có **P** byte, mỗi khóa chiếm **k** byte, mỗi con trỏ page chiếm **p** byte và phần header chiếm **h** byte. Số khóa và con trỏ có thể đặt trong một node bị giới hạn bởi:

~~~text
h + n × k + (n + 1) × p ≤ P
~~~

Giá trị **n** càng lớn thì fan-out càng cao. Fan-out lớn làm chiều cao cây giảm, nhờ đó số page phải đọc từ gốc đến lá cũng giảm.

Một cây B+ thường lưu khóa phân cách và con trỏ ở các node trong, còn bản ghi hoặc con trỏ đến bản ghi nằm ở các node lá. Các node lá được liên kết theo thứ tự, giúp truy vấn khoảng và quét tuần tự thuận tiện.

Với fan-out trung bình **F**, số mức tìm kiếm có thể xấp xỉ:

~~~text
O(log_F N) = O(log_B N)
~~~

Kết quả này giả định F tăng theo số khóa có thể chứa trong một page, tức có quan hệ tỷ lệ với B khi kích thước khóa và con trỏ cố định. Chiều cao thực tế còn phụ thuộc hệ số lấp đầy, kích thước khóa, cách chia node và số lượng bản ghi.

Cây B+ minh họa một nguyên tắc thiết kế ngoài bộ nhớ: chọn cấu trúc node sao cho mỗi lần I/O mang về nhiều thông tin giúp quyết định bước tiếp theo.

## 7. Sắp xếp dữ liệu lớn hơn RAM

Nếu toàn bộ **N** phần tử vừa trong RAM, ta có thể đọc dữ liệu vào, sắp xếp bằng thuật toán trong bộ nhớ rồi ghi kết quả. Khi N > M, không thể giữ toàn bộ dữ liệu trong RAM. **External merge sort** giải quyết bài toán bằng cách tạo các đoạn đã sắp xếp rồi trộn nhiều đoạn theo block.

Quá trình gồm hai giai đoạn:

1. **Tạo các run đã sắp xếp:** đọc tối đa M phần tử vào RAM, sắp xếp trong RAM và ghi thành một run tuần tự ra bộ nhớ ngoài. Lặp lại cho đến khi hết dữ liệu. Số run ban đầu xấp xỉ ceil(N / M).
2. **Trộn nhiều run:** dành một buffer đọc cho mỗi run đang trộn và một buffer ghi cho kết quả. Mỗi lần lấy phần tử nhỏ nhất trong các buffer, ghi kết quả theo block. Khi buffer của một run hết dữ liệu, đọc block kế tiếp của run đó.

Nếu RAM giữ được khoảng M / B block, sau khi dành chỗ cho buffer đầu ra và metadata, ta có thể trộn xấp xỉ M / B - 1 run trong một lượt. Số lượt trộn phụ thuộc số run và số run có thể trộn cùng lúc.

Trong mô hình I/O, chi phí sắp xếp ngoài bộ nhớ thường được biểu diễn:

~~~text
O((N / B) × log_(M/B)(N / B)) I/Os
~~~

Công thức này mô tả bậc chi phí của external merge sort dưới các giả định chuẩn về block và bộ nhớ; các hằng số phụ thuộc cách tạo run, số buffer và số lượt đọc/ghi. Nếu dữ liệu đã vừa trong RAM, chỉ cần khoảng một lượt đọc và một lượt ghi, tức O(N / B) I/Os.

Điểm quan trọng là thuật toán trộn đọc các run theo block tuần tự. Nó giảm số lần truy cập ngẫu nhiên bằng cách giữ một buffer cho mỗi luồng đầu vào và chỉ yêu cầu block kế tiếp khi buffer hiện tại đã dùng hết.

## 8. I/O trong các cấu trúc dữ liệu khác

Mô hình block ảnh hưởng đến cách ta thiết kế và chọn cấu trúc dữ liệu:

- **Mảng:** lưu liên tục nên rất thuận lợi cho quét tuần tự. Truy cập theo chỉ số có thể nhanh nếu page tương ứng đã ở cache; truy cập rải rác trên tệp lớn có thể gây nhiều I/O.
- **Danh sách liên kết:** mỗi nút thường chứa con trỏ đến nút kế tiếp. Nếu các nút nằm rải rác, duyệt danh sách có thể phát sinh nhiều lần đọc page. Gom nhiều nút vào cùng một page hoặc dùng bố cục liên tục giúp tăng số nút được đọc trong một lần I/O.
- **Stack và queue:** nếu dữ liệu có thể được xử lý theo lô, buffer theo block giúp gom thao tác đọc/ghi. Một queue ngoài bộ nhớ có thể dùng các vùng đầu vào và đầu ra tuần tự thay vì cập nhật từng phần tử trên đĩa.
- **Bảng băm:** bucket được tổ chức theo page để một lần đọc có thể kiểm tra nhiều khóa. Nếu bucket tràn, overflow page hoặc cơ chế phân vùng có thể làm tăng số I/O; cần kiểm soát hệ số tải và độ dài chuỗi tràn.
- **Cây và heap:** cây B/B+ dùng node lớn theo page để tăng fan-out. Heap ngoài bộ nhớ có thể dùng buffer và phân vùng dữ liệu để gom nhiều thao tác ưu tiên, thay vì giả định toàn bộ heap nằm trong RAM.
- **Đồ thị:** biểu diễn CSR lưu danh sách kề trong các mảng liên tục. Khi duyệt một vùng đỉnh, các block của mảng neighbors có thể được đọc tuần tự. Với đồ thị lớn hơn RAM, phân vùng đỉnh/cạnh và sắp xếp dữ liệu theo vùng có thể giảm việc đọc page rải rác.

Cùng một giao diện logic có thể có chi phí I/O rất khác tùy bố cục vật lý. Ví dụ, tìm một khóa trong bảng băm RAM thường được phân tích theo số phép băm và so sánh; khi bảng nằm trên đĩa, ta phải tính thêm số page bucket và page overflow được đọc.

## 9. Bộ đệm và cache làm thay đổi số I/O thực tế

Mô hình cơ bản đếm số lần block được truyền giữa RAM và bộ nhớ ngoài. Trong hệ thống thực, nhiều tầng cache có thể giữ dữ liệu đã đọc:

- CPU cache giữ các dòng cache từ RAM.
- Page cache của hệ điều hành giữ các page của tệp trong RAM.
- Buffer pool của cơ sở dữ liệu giữ các page mà hệ quản trị đang sử dụng.
- Buffer của ứng dụng giữ dữ liệu đã đọc để xử lý theo lô.

Nếu page đã có trong cache, thao tác đọc có thể không cần truy cập thiết bị lưu trữ. Vì vậy, một benchmark chạy lần thứ hai có thể nhanh hơn đáng kể so với lần đầu. Cũng cần chú ý rằng cache miss ở một tầng chưa chắc tạo ra một lần đọc thiết bị; tầng kế tiếp có thể đã có dữ liệu.

Để tận dụng cache:

1. Xử lý các phần tử của một block trước khi chuyển sang block khác.
2. Tái sử dụng dữ liệu đã đọc thay vì đọc lại cùng page nhiều lần.
3. Gom các lần ghi nhỏ thành buffer lớn.
4. Duyệt dữ liệu theo thứ tự vật lý khi thao tác cho phép.
5. Giữ working set vừa với bộ nhớ khả dụng nếu có thể.

Cache không làm biến mất giới hạn bộ nhớ. Nếu thuật toán liên tục truy cập tập page lớn hơn cache theo thứ tự khó dự đoán, dữ liệu có thể bị đẩy ra trước khi được dùng lại. Hiện tượng này làm số lần đọc thực tế tăng lên.

## 10. Ước lượng chi phí I/O bằng ví dụ

Giả sử một hệ thống phân tích có:

- 12.000.000 bản ghi.
- Mỗi bản ghi chiếm 128 byte.
- Page dữ liệu có kích thước 8 KiB = 8.192 byte.
- Bỏ qua header, metadata và phần đệm trong phép tính ban đầu.

Mỗi page chứa:

~~~text
B = floor(8.192 / 128) = 64 bản ghi
~~~

Số page cần đọc để quét toàn bộ dữ liệu là:

~~~text
ceil(12.000.000 / 64) = 187.500 page
~~~

Dung lượng dữ liệu là:

~~~text
12.000.000 × 128 = 1.536.000.000 byte
~~~

Tương đương khoảng 1,536 GB theo hệ thập phân, hoặc khoảng 1,43 GiB theo hệ nhị phân. Một lượt quét tuần tự cần đọc khoảng 1,536 GB dữ liệu. Nếu phải ghi toàn bộ kết quả sang tệp khác, tổng dữ liệu truyền có thể gần gấp đôi.

Giả sử chương trình chỉ cần 12.000 bản ghi:

- Nếu chúng liên tiếp trong tệp, có thể đọc khoảng ceil(12.000 / 64) = 188 page.
- Nếu mỗi bản ghi nằm ở một page khác nhau, trường hợp xấu có thể cần tới 12.000 page.
- Nếu một phần page đã nằm trong cache, số lần đọc thiết bị thực tế sẽ thấp hơn số page được truy cập.

Chỉ thay đổi vị trí bản ghi cần đọc đã tạo ra khác biệt lớn về số page. Đây là lý do thiết kế chỉ mục, sắp xếp dữ liệu và nhóm bản ghi theo workload có tác động rõ rệt.

## 11. So sánh một số chi phí I/O thường gặp

Bảng sau tóm tắt các bậc độ phức tạp phổ biến trong mô hình ngoài bộ nhớ. Các công thức giả định dữ liệu và chỉ mục được tổ chức phù hợp với cấu trúc tương ứng.

| Thao tác | Chi phí I/O điển hình | Giả định chính |
|---|---:|---|
| Quét N phần tử | O(N / B) | Dữ liệu liên tục, đọc tuần tự |
| Đọc K block đã biết | O(K) | Mỗi block được yêu cầu một lần |
| Tìm kiếm trong cây B/B+ | O(log_B N) | Fan-out tỷ lệ với số khóa chứa trong page |
| Tìm kiếm trong hash ngoài bộ nhớ | O(1) kỳ vọng | Hàm băm tốt, hệ số tải được kiểm soát, số page bucket/overflow trung bình nhỏ |
| Sắp xếp N phần tử | O((N / B) log_(M/B)(N / B)) | External merge sort và đủ RAM cho nhiều buffer |

Các bậc chi phí không thay thế phép đo thực tế. Ví dụ, tìm kiếm hash có thể có chi phí kỳ vọng hằng số nhưng tăng mạnh khi nhiều khóa rơi vào cùng bucket hoặc chuỗi overflow dài. Cây B có thể cần thêm I/O khi node bị chia hoặc khi cập nhật gây ghi lan truyền. Một lượt quét có số I/O tuyến tính nhưng vẫn có thể mất thời gian nếu page bị đọc rời rạc hoặc thiết bị đang chịu tải cao.

## 12. Cách đọc một phân tích thuật toán ngoài bộ nhớ

Khi gặp một công thức I/O, hãy kiểm tra các giả định trước khi so sánh:

1. **Đơn vị của N, M, B:** chúng được tính theo byte, bản ghi hay phần tử? Không được trộn kích thước byte với số lượng phần tử.
2. **Block có bao nhiêu dữ liệu hữu ích:** header, con trỏ, metadata và phần đệm làm giảm số bản ghi thực tế trong một page.
3. **Đang đếm đọc hay cả đọc và ghi:** một thuật toán có thể đọc một lần nhưng phải ghi nhiều lượt trung gian.
4. **Truy cập tuần tự hay ngẫu nhiên:** cùng số byte truyền nhưng độ trễ và thông lượng có thể khác nhau.
5. **RAM có giữ được bao nhiêu block:** số buffer quyết định số luồng có thể trộn cùng lúc và working set có thể giữ.
6. **Có giả định cache hay không:** phân tích có thể xem mỗi block miss là một I/O; benchmark cần nêu trạng thái cache.
7. **Có tính chi phí cập nhật không:** cấu trúc tối ưu cho truy vấn có thể cần nhiều page split, ghi log hoặc tái tổ chức khi cập nhật.

Một phép so sánh có ý nghĩa phải dùng cùng giả định về kích thước bản ghi, page, RAM và mẫu thao tác. Nếu thay đổi B hoặc M, bậc chi phí hoặc số lượt truyền có thể thay đổi đáng kể.

## 13. Quy trình thiết kế và đo lường

Khi xây dựng cấu trúc dữ liệu ngoài bộ nhớ, có thể áp dụng quy trình sau:

1. **Mô tả workload.** Xác định tỷ lệ truy vấn, cập nhật, quét tuần tự, tìm kiếm ngẫu nhiên và truy vấn khoảng.
2. **Ước lượng kích thước dữ liệu.** Tính kích thước bản ghi, số bản ghi trên page, tổng số page và kích thước metadata.
3. **Chọn đơn vị tổ chức.** Chọn page hoặc block phù hợp với tầng lưu trữ và thư viện đang dùng; ghi rõ cách các đơn vị phần mềm ánh xạ xuống I/O thực tế.
4. **Chọn cấu trúc.** Dùng bố cục liên tục cho quét, cây nhiều nhánh cho tìm kiếm có thứ tự, bucket theo page cho hash và CSR cho danh sách kề cần duyệt tuần tự.
5. **Gom thao tác.** Đọc và ghi theo lô, dùng buffer và tái sử dụng page để giảm yêu cầu nhỏ lẻ.
6. **Đo trong điều kiện xác định.** Ghi lại số byte đọc/ghi, số I/O, độ trễ, thông lượng, cache hit, kích thước working set và trạng thái cache nóng/lạnh.
7. **Kiểm tra trường hợp biên.** Thử dữ liệu lớn hơn RAM, page gần đầy, bucket overflow, node split và truy vấn có tính phân bố lệch.

Trong thực nghiệm, hãy phân biệt **số lần I/O logic** mà thuật toán yêu cầu với **số thao tác thiết bị thực tế**. Hệ điều hành có thể gộp hoặc chia yêu cầu, đọc trước, trì hoãn ghi và phục vụ dữ liệu từ cache. Cả hai góc nhìn đều hữu ích: mô hình giúp giải thích thuật toán, còn số đo hệ thống giúp đánh giá triển khai.

## 14. Kết luận

Mô hình I/O xem bộ nhớ ngoài như một dãy block và đo chi phí bằng số lần truyền block giữa thiết bị lưu trữ và RAM. Kích thước block quyết định lượng dữ liệu mỗi lần đọc hoặc ghi; dung lượng RAM quyết định số block có thể được giữ và xử lý đồng thời.

Thiết kế tốt thường tận dụng truy cập tuần tự, gom thao tác theo page và chọn cấu trúc có nhiều thông tin hữu ích trong mỗi lần I/O. Mảng và CSR thuận lợi cho quét liên tục, cây B/B+ giảm số mức truy cập nhờ fan-out lớn, còn hash ngoài bộ nhớ cần tổ chức bucket và overflow theo page. Khi đánh giá một cấu trúc, hãy xem cả bất biến và độ phức tạp thao tác trong RAM lẫn số block phải truyền, bởi với dữ liệu lớn, chi phí di chuyển dữ liệu thường quyết định hiệu năng tổng thể.
