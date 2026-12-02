# Duy trì nhiều chỉ mục trên cùng tập dữ liệu và tính nhất quán khi cập nhật

## Vì sao một tập dữ liệu cần nhiều chỉ mục?

Một tập dữ liệu thường được truy vấn theo nhiều cách. Hệ thống quản lý sản phẩm có thể tìm bản ghi theo mã, lọc theo danh mục, tìm theo tên và liệt kê theo giá. Nếu chỉ lưu sản phẩm trong một mảng hoặc danh sách, mỗi truy vấn có thể phải duyệt nhiều bản ghi. Nếu chỉ dùng bảng băm theo mã, việc tìm theo mã nhanh nhưng lọc theo giá vẫn phải quét dữ liệu.

Một cách giải quyết là giữ **một tập dữ liệu gốc** và xây dựng nhiều **chỉ mục phụ** phục vụ các kiểu truy vấn khác nhau. Chẳng hạn:

- Bảng băm ánh xạ mã sản phẩm tới bản ghi.
- Cây tìm kiếm có thứ tự ánh xạ giá tới mã sản phẩm, hỗ trợ truy vấn khoảng.
- Chỉ mục theo danh mục ánh xạ danh mục tới tập mã sản phẩm.
- Chỉ mục theo tên hỗ trợ tìm tiền tố hoặc tìm kiếm toàn văn tùy cấu trúc được chọn.

Cách tổ chức này giúp mỗi truy vấn dùng đường truy cập phù hợp. Tuy nhiên, khi một bản ghi được thêm, xóa hoặc thay đổi, mọi chỉ mục liên quan đều phải được cập nhật đúng. Nếu một chỉ mục còn giữ giá cũ trong khi bản ghi gốc đã đổi giá, truy vấn có thể trả về kết quả sai hoặc bỏ sót dữ liệu.

Vì vậy, thiết kế nhiều chỉ mục luôn phải giải quyết hai câu hỏi cùng lúc: **mỗi truy vấn cần chỉ mục nào, và làm thế nào để tất cả chỉ mục phản ánh cùng một phiên bản dữ liệu?**

## Dữ liệu gốc và chỉ mục phụ

Hãy chọn một nơi làm nguồn dữ liệu chuẩn (source of truth). Nơi này lưu bản ghi đầy đủ và quyết định giá trị hiện tại của từng trường. Các chỉ mục phụ thường lưu khóa tìm kiếm cùng mã định danh hoặc tham chiếu tới bản ghi, thay vì sao chép toàn bộ bản ghi.

Ví dụ, bản ghi sản phẩm:

~~~
Product {
    id: 501
    name: "Bàn phím cơ"
    category: "phụ kiện"
    price: 1250000
    updatedAt: 2026-11-30
}
~~~

Có thể duy trì các chỉ mục sau:

~~~
primaryById:
    501 -> Product

byCategory:
    "phụ kiện" -> {501, 508, 512}

byPrice:
    (1250000, 501) -> 501
    (1790000, 508) -> 508
    (2200000, 512) -> 512

byName:
    normalizedName -> {productId, ...}
~~~

Chỉ mục theo giá lưu cặp (price, id) để phân biệt các sản phẩm có cùng giá. Nếu chỉ dùng giá làm khóa duy nhất, hai sản phẩm cùng giá có thể ghi đè hoặc làm mất một mục. Với chỉ mục không duy nhất, khóa chỉ mục thường cần chứa thêm ID hoặc trỏ tới một tập ID.

### Chọn cấu trúc cho từng chỉ mục

| Nhu cầu truy vấn | Chỉ mục phù hợp | Thao tác nổi bật |
|---|---|---|
| Tìm chính xác theo ID | Bảng băm hoặc mảng trực tiếp nếu ID liên tiếp, nhỏ | Tra cứu kỳ vọng O(1) với bảng băm |
| Tìm tất cả bản ghi theo danh mục | Bảng băm từ danh mục tới tập ID | Lấy nhóm ID theo khóa |
| Tìm sản phẩm trong khoảng giá | Cây tìm kiếm có thứ tự hoặc B-tree | Tìm điểm bắt đầu rồi duyệt khoảng |
| Tìm theo tiền tố tên | Trie hoặc chỉ mục chuỗi phù hợp | Đi theo các ký tự tiền tố |
| Tìm kiếm toàn văn | Chỉ mục đảo (inverted index) | Từ thuật ngữ tới danh sách tài liệu |

Chọn cấu trúc dựa trên truy vấn thực tế. Bảng băm phù hợp cho so khớp chính xác, còn cây có thứ tự phù hợp với truy vấn khoảng và duyệt theo thứ tự. Không nên tạo chỉ mục chỉ vì cấu trúc đó có vẻ hữu ích; mỗi chỉ mục đều tiêu tốn bộ nhớ và làm tăng chi phí cập nhật.

## Bất biến giữa dữ liệu gốc và các chỉ mục

Bất biến (invariant) mô tả điều phải luôn đúng sau khi một thao tác hoàn tất. Với nhiều chỉ mục, các bất biến phải mô tả mối quan hệ giữa bản ghi gốc và từng chỉ mục phụ.

Giả sử có tập bản ghi P và các chỉ mục I_id, I_category, I_price. Các bất biến cơ bản là:

1. Mỗi ID hợp lệ trong P ánh xạ tới đúng một bản ghi.
2. Mỗi bản ghi trong P có đúng một mục tương ứng trong chỉ mục ID.
3. Với mỗi sản phẩm p, ID của nó nằm trong nhóm I_category[p.category].
4. Với mỗi sản phẩm p, cặp (p.price, p.id) tồn tại trong I_price.
5. Không chỉ mục nào chứa ID không còn tồn tại trong P.
6. Nếu một chỉ mục áp dụng ràng buộc duy nhất, không có hai bản ghi vi phạm ràng buộc đó.

Với chỉ mục không duy nhất, một khóa có thể ánh xạ tới nhiều ID. Với chỉ mục duy nhất, mỗi khóa chỉ được ánh xạ tới tối đa một ID. Phải ghi rõ quy tắc này trong hợp đồng dữ liệu.

Có thể diễn đạt điều kiện nhất quán tổng quát như sau:

~~~
For every live record p:
    every applicable secondary index contains the entry derived from p

For every secondary index entry e:
    e refers to a live record
    e.key equals the indexed value of that record
~~~

Điều kiện thứ nhất ngăn chỉ mục bỏ sót bản ghi; điều kiện thứ hai ngăn chỉ mục giữ mục thừa hoặc khóa cũ.

## Những thao tác làm thay đổi nhiều chỉ mục

### Thêm bản ghi

Khi thêm sản phẩm mới, hệ thống phải thêm bản ghi vào nguồn dữ liệu chuẩn và thêm các mục tương ứng vào mọi chỉ mục phụ.

~~~
insertProduct(product):
    begin transaction

    require product.id does not exist
    require product.sku is unique

    primaryById[product.id] = product
    bySku[product.sku] = product.id
    byCategory[product.category].add(product.id)
    byPrice.insert((product.price, product.id))

    commit transaction
~~~

Nếu mã SKU đã tồn tại, thao tác phải thất bại và không để lại bản ghi nửa chừng trong nguồn dữ liệu hoặc các chỉ mục khác. Kiểm tra duy nhất cần được thực thi đồng bộ với thao tác ghi: hai luồng cùng kiểm tra một SKU trống rồi cùng thêm không được phép cùng thành công.

### Cập nhật trường được đánh chỉ mục

Giả sử sản phẩm 501 đổi giá từ 1.250.000 thành 1.400.000. Chỉ mục theo ID không cần đổi vì ID không thay đổi. Chỉ mục theo giá phải bỏ cặp cũ và thêm cặp mới.

~~~
updatePrice(id, newPrice):
    begin transaction

    product = primaryById[id]
    oldPrice = product.price

    if oldPrice != newPrice:
        byPrice.remove((oldPrice, id))
        product.price = newPrice
        byPrice.insert((newPrice, id))

    commit transaction
~~~

Nếu chỉ sửa product.price mà quên cập nhật byPrice, truy vấn khoảng giá sẽ không còn phản ánh bản ghi. Nếu chỉ cập nhật chỉ mục mà không đổi bản ghi gốc, kết quả truy vấn có thể trỏ tới sản phẩm có giá khác với khóa chỉ mục.

Với bản ghi có nhiều trường được đánh chỉ mục, cần xác định chính xác những chỉ mục nào bị ảnh hưởng. Ví dụ đổi category chỉ cần chuyển ID từ nhóm danh mục cũ sang nhóm mới; đổi name có thể yêu cầu xóa mục tên chuẩn hóa cũ và thêm mục tên mới.

### Xóa bản ghi

Xóa bản ghi phải loại bỏ tất cả mục phụ thuộc vào bản ghi đó:

~~~
deleteProduct(id):
    begin transaction

    product = primaryById[id]
    if product does not exist:
        rollback
        return NOT_FOUND

    bySku.remove(product.sku)
    byCategory[product.category].remove(id)
    byPrice.remove((product.price, id))
    byName.remove(normalize(product.name), id)
    primaryById.remove(id)

    commit transaction
~~~

Nếu chỉ xóa bản ghi gốc, các chỉ mục còn lại trở thành mục mồ côi. Nếu chỉ xóa mục trong chỉ mục, bản ghi vẫn tồn tại nhưng một số truy vấn không thể tìm thấy nó.

Trong một số hệ thống, thao tác xóa được biểu diễn bằng tombstone (dấu xóa) thay vì giải phóng ngay. Tombstone giúp đồng bộ các bản sao hoặc chỉ mục cập nhật bất đồng bộ, nhưng cần chính sách dọn dẹp để dữ liệu đã xóa không tồn tại vô thời hạn.

## Giao dịch giúp cập nhật nhất quán

Khi tất cả dữ liệu gốc và chỉ mục nằm trong cùng một hệ quản trị có hỗ trợ transaction, hãy cập nhật chúng trong một giao dịch. Mục tiêu là bảo đảm các thay đổi được commit cùng nhau hoặc bị rollback cùng nhau.

Các thuộc tính ACID thường được dùng để mô tả giao dịch:

- **Atomicity:** tất cả thay đổi của giao dịch cùng thành công hoặc cùng bị hủy.
- **Consistency:** giao dịch đưa dữ liệu từ một trạng thái thỏa bất biến sang trạng thái khác cũng thỏa bất biến.
- **Isolation:** các giao dịch đồng thời không quan sát trạng thái trung gian theo cách vi phạm mức cô lập đã chọn.
- **Durability:** sau khi commit thành công, thay đổi được bảo đảm tồn tại theo cam kết của hệ thống.

Ví dụ, khi đổi giá sản phẩm, transaction có thể xóa khóa giá cũ, cập nhật bản ghi gốc và thêm khóa giá mới. Trước commit, các thao tác khác theo mức cô lập phù hợp sẽ không nhìn thấy một trạng thái đã commit chỉ có một nửa thay đổi. Nếu xảy ra lỗi trước commit, hệ thống rollback toàn bộ.

Cần phân biệt transaction với việc gọi lần lượt nhiều hàm cập nhật. Việc viết ba lệnh liền nhau trong chương trình không tự tạo tính nguyên tử. Cơ chế lưu trữ phải hỗ trợ transaction hoặc ứng dụng phải tự thiết kế quy trình phục hồi.

### Điểm commit và khả năng phục hồi

Một transaction thường có các giai đoạn:

1. Đọc phiên bản hiện tại của bản ghi và các khóa chỉ mục cũ.
2. Kiểm tra điều kiện nghiệp vụ và ràng buộc duy nhất.
3. Ghi các thay đổi cho bản ghi gốc và các chỉ mục liên quan.
4. Ghi đủ thông tin phục hồi theo cơ chế của hệ thống.
5. Commit để công bố kết quả.
6. Nếu thất bại trước commit, rollback các thay đổi đã thực hiện.

Trong cơ sở dữ liệu dùng write-ahead logging (WAL), thông tin log cần được ghi bền vững theo quy tắc của hệ thống trước khi trang dữ liệu tương ứng được ghi ra đĩa. Khi phục hồi sau sự cố, hệ thống dùng log để redo các thay đổi đã commit và undo các thay đổi chưa commit theo thiết kế. WAL là một kỹ thuật triển khai độ bền và phục hồi; nó không thay thế việc xác định đúng tập chỉ mục cần cập nhật.

## Cập nhật nhiều chỉ mục trong môi trường đồng thời

Transaction xử lý tính nguyên tử ở mức lưu trữ, nhưng nhiều giao dịch vẫn có thể cạnh tranh trên cùng bản ghi hoặc cùng khóa chỉ mục. Cần có cơ chế cô lập và đồng bộ để tránh mất cập nhật, vi phạm khóa duy nhất hoặc deadlock.

### Cập nhật cùng một bản ghi

Hai luồng cùng đọc giá sản phẩm là 100, một luồng đổi thành 120, luồng kia đổi thành 90. Nếu cả hai ghi mà không có kiểm soát xung đột, kết quả cuối cùng có thể ghi đè cập nhật trước. Chỉ mục giá có thể phản ánh giá của luồng ghi sau, trong khi nghiệp vụ mong muốn phát hiện xung đột.

Các cách xử lý phổ biến:

- **Khóa bi quan (pessimistic locking):** khóa bản ghi hoặc khóa cần thiết trước khi sửa; giao dịch khác phải chờ.
- **Kiểm soát lạc quan (optimistic concurrency):** đọc kèm version, chỉ cập nhật nếu version chưa đổi; nếu xung đột thì thử lại hoặc báo lỗi.
- **MVCC:** giữ nhiều phiên bản để giao dịch đọc theo snapshot, trong khi ghi tạo phiên bản mới và kiểm soát xung đột theo quy tắc của hệ thống.

Ví dụ cập nhật lạc quan:

~~~
updateProduct(id, expectedVersion, newPrice):
    begin transaction

    product = read(id)

    if product.version != expectedVersion:
        rollback
        return CONFLICT

    update product.price = newPrice
    update all indexes affected by price
    product.version = product.version + 1

    commit
    return OK
~~~

Điều kiện version phải được kiểm tra và cập nhật một cách nguyên tử, thường thông qua câu lệnh cập nhật có điều kiện hoặc cơ chế tương đương. Nếu chỉ đọc version rồi kiểm tra ở phía ứng dụng mà không khóa hoặc so sánh khi ghi, hai luồng vẫn có thể cùng vượt qua kiểm tra.

### Ràng buộc duy nhất và hai khóa mới trùng nhau

Giả sử hai luồng cùng thêm người dùng với email a@example.test. Cả hai có thể cùng kiểm tra rằng email chưa tồn tại. Nếu sau đó mỗi luồng tự thêm bản ghi mà không có bảo vệ ở mức chỉ mục, hai bản ghi trùng email có thể được tạo.

Cách đúng là để chỉ mục duy nhất hoặc cơ chế ràng buộc tương đương phân xử xung đột ngay trong thao tác ghi. Một bước kiểm tra trước chỉ giúp đưa ra thông báo sớm; nó không thay thế ràng buộc duy nhất được thực thi nguyên tử.

### Thứ tự lấy nhiều khóa

Một giao dịch có thể cần khóa bản ghi, bucket của bảng băm và nút lá của cây chỉ mục. Nếu hai giao dịch lấy các khóa theo thứ tự khác nhau, chúng có thể deadlock.

Hãy quy định thứ tự toàn phần, chẳng hạn:

1. Khóa bản ghi theo ID tăng dần.
2. Khóa bucket theo chỉ số tăng dần.
3. Khóa vùng cây theo thứ tự từ gốc xuống lá.

Mọi đường thực thi cần tuân thủ cùng quy tắc. Với hệ quản trị cơ sở dữ liệu, phần lớn khóa nội bộ do engine quản lý; ứng dụng vẫn cần xử lý deadlock hoặc serialization failure bằng cách thử lại transaction theo chính sách giới hạn.

Không nên tự giả định một thứ tự khóa vật lý của engine nếu tài liệu hệ thống không cam kết. Hãy dựa vào hợp đồng của cơ chế lưu trữ và xử lý các lỗi xung đột mà nó trả về.

## Khi các chỉ mục nằm ở nhiều hệ thống khác nhau

Có trường hợp bản ghi gốc nằm trong cơ sở dữ liệu quan hệ, chỉ mục tìm kiếm nằm trong search engine và cache nằm trong Redis. Một transaction thông thường trong cơ sở dữ liệu gốc không thể tự động commit nguyên tử thay đổi ở tất cả hệ thống bên ngoài.

Khi đó, cần chọn rõ mức nhất quán:

- **Nhất quán mạnh:** người đọc chỉ thấy thay đổi sau khi tất cả thành phần cần thiết đã xác nhận commit; thường cần giao thức giao dịch phân tán hoặc kiến trúc đồng bộ chặt chẽ.
- **Nhất quán cuối cùng (eventual consistency):** bản ghi gốc được commit trước, sự kiện cập nhật chỉ mục được xử lý sau; trong một khoảng thời gian, chỉ mục có thể cũ.
- **Nhất quán theo phiên bản:** chỉ mục mang version của bản ghi; truy vấn có thể kiểm tra và bỏ qua kết quả cũ hoặc yêu cầu chờ tới version tối thiểu.

Không nên gọi một hệ thống là nhất quán mạnh nếu các chỉ mục bên ngoài được cập nhật bất đồng bộ và người đọc có thể thấy dữ liệu cũ.

### Transactional outbox

Một cách phổ biến để không mất sự kiện cập nhật là transactional outbox:

1. Trong cùng transaction của cơ sở dữ liệu gốc, cập nhật bản ghi và thêm một sự kiện vào bảng outbox.
2. Commit cả hai thay đổi.
3. Một worker đọc sự kiện chưa xử lý và gửi tới hệ thống chỉ mục hoặc cache.
4. Worker đánh dấu sự kiện đã xử lý sau khi nhận xác nhận.
5. Nếu gửi thất bại, worker thử lại theo chính sách retry.

Vì bản ghi và sự kiện outbox được ghi trong cùng transaction, hệ thống không gặp tình huống bản ghi đã commit nhưng sự kiện chưa từng được lưu. Tuy nhiên, worker có thể gửi một sự kiện nhiều lần nếu bị lỗi sau khi gửi nhưng trước khi đánh dấu hoàn tất. Vì vậy, consumer phải xử lý idempotent (có thể nhận lại cùng sự kiện mà không áp dụng thay đổi nhiều lần).

Sự kiện nên có ID duy nhất, ID bản ghi, version hoặc số thứ tự thay đổi, loại thao tác và dữ liệu cần thiết để cập nhật chỉ mục. Nếu sự kiện đến sai thứ tự, consumer có thể dùng version để từ chối cập nhật cũ hơn phiên bản hiện tại.

### Ví dụ luồng outbox

~~~text
Ứng dụng
   |
   v
Transaction trong DB gốc
   |-- cập nhật Product
   |-- thêm IndexUpdateEvent vào Outbox
   |
   v
Commit
   |
   v
Outbox Worker ---- retry khi lỗi
   |
   +----> Search Index
   |
   +----> Cache
~~~

Trong mô hình này, nguồn dữ liệu gốc có thể đã phản ánh thay đổi trong khi search index chưa cập nhật. API cần quyết định có chấp nhận độ trễ đó không. Với thao tác cần đọc ngay giá trị mới, có thể đọc trực tiếp từ nguồn dữ liệu gốc, chờ chỉ mục đạt version yêu cầu hoặc trả trạng thái đang đồng bộ.

## Thiết kế cập nhật idempotent và có thể thử lại

Trong môi trường phân tán, retry là điều bình thường. Một yêu cầu có thể được gửi lại vì timeout dù lần trước đã được xử lý. Nếu thao tác thêm mục chỉ mục không idempotent, cùng một sự kiện có thể tạo hai mục trùng.

Ví dụ, thao tác set index[key] = id thường idempotent nếu cùng khóa và cùng ID; thao tác list.append(id) không idempotent nếu không kiểm tra trùng. Với chỉ mục nhiều giá trị, có thể dùng set hoặc khóa duy nhất trên cặp (key, id).

Một consumer cập nhật chỉ mục theo version có thể hoạt động như sau:

~~~
applyIndexEvent(event):
    current = indexVersion[event.recordId]

    if event.version <= current:
        return ALREADY_APPLIED

    apply change described by event
    indexVersion[event.recordId] = event.version
    return APPLIED
~~~

Để tránh việc thay đổi chỉ mục thành công nhưng cập nhật version thất bại, hai bước đó cần được thực hiện nguyên tử trong hệ thống chỉ mục, hoặc có cơ chế phục hồi tương đương. Kiểm tra version giúp bỏ qua sự kiện cũ; nó không tự tạo transaction nếu các thao tác lưu trữ riêng rẽ có thể thất bại độc lập.

Với sự kiện xóa, cần lưu tombstone hoặc version xóa đủ lâu để sự kiện cũ đến trễ không tạo lại mục đã xóa. Nếu xóa sạch cả bản ghi version ngay lập tức, consumer có thể không phân biệt được sự kiện thêm cũ với trạng thái mới nhất.

## Chi phí của nhiều chỉ mục

Mỗi chỉ mục làm truy vấn phù hợp nhanh hơn, nhưng làm tăng chi phí lưu trữ và cập nhật. Khi thêm một bản ghi, hệ thống có thể phải cập nhật nguồn dữ liệu và m chỉ mục. Nếu mỗi chỉ mục cần thao tác O(log n), tổng chi phí ghi có thể có quy mô O(m log n), chưa tính transaction, I/O và khóa.

Các chi phí chính gồm:

- **Bộ nhớ:** mỗi chỉ mục lưu khóa, ID, con trỏ, node hoặc cấu trúc phụ.
- **Write amplification:** một cập nhật logic tạo ra nhiều thao tác ghi vật lý.
- **Độ trễ ghi:** transaction phải chờ cập nhật và commit các chỉ mục liên quan.
- **Tranh chấp:** nhiều giao dịch có thể cùng cập nhật một khóa hoặc vùng chỉ mục.
- **Bảo trì:** cần xây dựng lại, kiểm tra, compact hoặc loại bỏ chỉ mục không còn hữu ích.

Không phải mọi trường đều cần chỉ mục riêng. Chỉ mục nên phục vụ truy vấn đủ thường xuyên hoặc đủ quan trọng để bù chi phí ghi và bộ nhớ.

### Chỉ mục ghép

Nếu thường xuyên truy vấn theo nhiều trường cùng lúc, có thể dùng chỉ mục ghép thay vì tạo nhiều chỉ mục đơn. Ví dụ, chỉ mục (category, price) có thể hỗ trợ lọc theo danh mục rồi lấy sản phẩm theo khoảng giá trong danh mục đó.

Tuy nhiên, thứ tự trường trong chỉ mục ghép có ý nghĩa. Chỉ mục (category, price) thường phù hợp với truy vấn có điều kiện trên category và có thể thêm điều kiện khoảng trên price. Nó không nhất thiết phục vụ hiệu quả truy vấn chỉ lọc theo price mà không có category. Cần chọn thứ tự trường theo mẫu truy vấn.

### Chỉ mục bao phủ

Một chỉ mục bao phủ (covering index) chứa đủ các trường cần trả về cho một truy vấn, giúp không phải đọc lại bản ghi gốc. Điều này có thể giảm I/O đọc nhưng làm chỉ mục lớn hơn và tăng chi phí cập nhật khi các trường được sao chép thay đổi.

Chỉ mục bao phủ phù hợp với truy vấn đọc thường xuyên, có tập trường đầu ra ổn định. Không nên đưa mọi trường vào chỉ mục vì bộ nhớ và write amplification có thể tăng đáng kể.

## Kiểm tra và sửa chữa tính nhất quán

Ngay cả khi đã có transaction hoặc outbox, vẫn cần công cụ phát hiện sai lệch. Lỗi phần mềm, migration, import dữ liệu, sự cố vận hành hoặc bug trong consumer có thể khiến chỉ mục không khớp nguồn dữ liệu.

### Đối chiếu từ nguồn dữ liệu gốc

Có thể chạy tác vụ kiểm tra theo lô:

1. Đọc từng bản ghi gốc.
2. Tính khóa chỉ mục cần có từ các trường hiện tại.
3. Kiểm tra các mục tương ứng có tồn tại không.
4. Tìm mục chỉ mục trỏ tới ID không còn tồn tại.
5. Ghi nhận sai lệch và sửa bằng transaction hoặc quy trình rebuild an toàn.

Pseudocode đối chiếu:

~~~
validateIndexes():
    for product in primaryById:
        assert bySku[product.sku] == product.id
        assert byCategory[product.category].contains(product.id)
        assert byPrice.contains((product.price, product.id))

    for id in everyIdInSecondaryIndexes:
        assert primaryById.contains(id)
~~~

Trong hệ thống lớn, không nhất thiết dừng toàn bộ dịch vụ để kiểm tra. Có thể chia dữ liệu thành phân vùng, dùng snapshot hoặc version, ghi báo cáo sai lệch rồi sửa theo lô. Nếu dữ liệu thay đổi trong lúc kiểm tra, cần đảm bảo phép đối chiếu so sánh cùng một snapshot hoặc xử lý lại các thay đổi phát sinh sau snapshot.

### Rebuild chỉ mục

Nếu chỉ mục phụ bị hỏng hoặc không đáng tin cậy, có thể xây dựng lại từ nguồn dữ liệu gốc:

1. Tạo một chỉ mục mới ở trạng thái riêng.
2. Quét snapshot của nguồn dữ liệu và tạo mục chỉ mục tương ứng.
3. Theo dõi các thay đổi phát sinh trong khi rebuild bằng log hoặc sự kiện.
4. Áp dụng các thay đổi mới lên chỉ mục đang xây dựng.
5. Kiểm tra số lượng và các bất biến.
6. Chuyển tham chiếu đọc sang chỉ mục mới bằng thao tác công bố nguyên tử hoặc cơ chế version phù hợp.
7. Giữ chỉ mục cũ đủ lâu để xử lý reader đang sử dụng nó rồi mới giải phóng.

Không nên xóa chỉ mục đang phục vụ truy vấn trước khi chỉ mục thay thế đã hoàn chỉnh và được xác minh. Với dữ liệu phân tán, quá trình chuyển đổi có thể cần theo dõi checkpoint và version để không bỏ sót sự kiện.

## Ví dụ tổng hợp: cửa hàng trực tuyến

Giả sử cửa hàng có một triệu sản phẩm. Các truy vấn chính gồm:

- Tìm một sản phẩm theo ID.
- Tìm sản phẩm theo SKU.
- Lọc sản phẩm theo danh mục và khoảng giá.
- Tìm theo tiền tố tên.
- Cập nhật giá, danh mục và trạng thái tồn kho.

Một thiết kế có thể là:

| Thành phần | Cấu trúc | Mục đích |
|---|---|---|
| Bản ghi chuẩn | Bảng hoặc mảng lưu theo ID | Nguồn dữ liệu chính |
| Chỉ mục ID | Bảng băm hoặc khóa chính | Tra cứu bản ghi |
| Chỉ mục SKU | Bảng băm có ràng buộc duy nhất | Tra cứu chính xác |
| Chỉ mục danh mục-giá | Cây có thứ tự hoặc B-tree ghép | Lọc và sắp xếp trong danh mục |
| Chỉ mục tên | Trie hoặc search index | Tìm tiền tố/từ khóa |

Khi đổi sản phẩm từ danh mục phụ kiện sang thiết bị, transaction cần:

1. Đọc bản ghi hiện tại và kiểm tra version.
2. Xóa ID khỏi nhóm phụ kiện.
3. Thêm ID vào nhóm thiết bị.
4. Cập nhật khóa ghép danh mục-giá.
5. Cập nhật bản ghi gốc và version.
6. Commit toàn bộ thay đổi.

Nếu search index nằm ở hệ thống riêng, transaction nguồn dữ liệu đồng thời thêm sự kiện outbox. Worker cập nhật search index theo version; nếu thất bại thì retry. Trong khoảng trễ, truy vấn tìm kiếm có thể chưa thấy danh mục mới, nên API cần quy định rõ mức nhất quán mà nó cam kết.

## Quy trình thiết kế nhiều chỉ mục

1. **Liệt kê truy vấn:** ghi rõ điều kiện lọc, thứ tự kết quả, trường trả về và tần suất.
2. **Chọn nguồn dữ liệu chuẩn:** xác định nơi quyết định giá trị hiện tại của mỗi bản ghi.
3. **Chọn chỉ mục tối thiểu:** ghép từng kiểu truy vấn với bảng băm, cây, trie, chỉ mục đảo hoặc chỉ mục ghép.
4. **Viết bất biến:** mô tả quan hệ giữa từng bản ghi và mọi mục chỉ mục liên quan.
5. **Thiết kế transaction cập nhật:** định nghĩa insert, update, delete và xử lý khóa trùng.
6. **Thiết kế đồng thời:** chọn isolation, khóa hoặc version; xác định cách xử lý deadlock và xung đột.
7. **Nếu có hệ thống ngoài:** chọn nhất quán mạnh hay eventual consistency; thiết kế outbox, retry, version và idempotency.
8. **Đo chi phí:** theo dõi bộ nhớ, độ trễ ghi, write amplification, cache hit và hiệu quả truy vấn.
9. **Kiểm tra và phục hồi:** xây công cụ đối chiếu, rebuild và chuyển chỉ mục an toàn.

## Kết luận

Nhiều chỉ mục giúp cùng một tập dữ liệu phục vụ các truy vấn khác nhau: bảng băm cho tra cứu chính xác, cây có thứ tự cho truy vấn khoảng, chỉ mục nhóm cho lọc theo thuộc tính và chỉ mục chuỗi cho tìm kiếm tên. Mỗi chỉ mục phải được xem là một phần của trạng thái dữ liệu cần duy trì.

Thiết kế đúng bắt đầu từ nguồn dữ liệu chuẩn và các bất biến giữa bản ghi với chỉ mục. Khi mọi thành phần nằm trong cùng hệ thống transaction, hãy cập nhật chúng trong một giao dịch. Khi chỉ mục ở hệ thống riêng, hãy xác định mức nhất quán, dùng outbox hoặc cơ chế tương đương, xử lý retry idempotent và theo dõi version. Cuối cùng, cân bằng lợi ích truy vấn với bộ nhớ, write amplification và chi phí vận hành để chỉ giữ những chỉ mục thực sự cần thiết.
