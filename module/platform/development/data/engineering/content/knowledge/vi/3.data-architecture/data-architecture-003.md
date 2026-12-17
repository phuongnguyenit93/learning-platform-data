# Phân tách lưu trữ với tài nguyên tính toán

Một bảng dữ liệu cần được lưu bền vững, nhưng không phải lúc nào cũng cần CPU và bộ nhớ để xử lý nó. Ngược lại, một đợt backfill có thể cần nhiều tài nguyên tính toán trong vài giờ mà không làm tăng tương ứng lượng dữ liệu cần giữ lâu dài. Nếu hai loại tài nguyên luôn phải mở rộng cùng nhau, nền tảng có thể phải trả chi phí cho phần không cần thiết hoặc khó điều chỉnh để đáp ứng nhiều tải công việc.

Phân tách lưu trữ với tính toán cho phép quản lý vòng đời và quy mô của hai nhóm tài nguyên độc lập hơn. Đây là một ý tưởng kiến trúc quan trọng trong warehouse và lakehouse. Nó cũng tạo ra những yêu cầu riêng về truy cập từ xa, metadata, giao dịch bảng, cache, bảo mật và quản trị chi phí.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích lưu trữ, tính toán và metadata đảm nhiệm những vai trò nào.
- So sánh mô hình gắn lưu trữ với các nút xử lý và mô hình dùng lớp lưu trữ dùng chung.
- Phân biệt phân tách ở mức logic, mức triển khai và mức quản lý tài nguyên.
- Thiết kế cách cô lập tải tiếp nhận, biến đổi, báo cáo và backfill.
- Nhận diện ảnh hưởng của mạng, cache, định dạng tệp, metadata và ghi đồng thời.
- Ước lượng chi phí bằng đơn vị rõ ràng và đặt các chỉ số kiểm chứng trước khi lựa chọn kiến trúc.

## 2. Ba vai trò phải được làm rõ

### 2.1. Lưu trữ: giữ dữ liệu qua vòng đời của tiến trình xử lý

Lớp lưu trữ chịu trách nhiệm giữ dữ liệu, chẳng hạn các tệp trên object storage, các khối trên hệ thống tệp phân tán hoặc dữ liệu trong hệ quản trị cơ sở dữ liệu.

Dữ liệu cần được giữ ngay cả khi một tác vụ kết thúc hoặc một cụm xử lý được tắt. Các yêu cầu bao gồm độ bền, khả năng đọc lại, vòng đời, truy cập, sao lưu và khôi phục phù hợp.

Cần phân biệt lưu trữ bền vững với vùng đĩa tạm của tác vụ. Đĩa tạm có thể chứa shuffle, spill hoặc cache, nhưng không nên trở thành nơi duy nhất giữ kết quả cần tồn tại sau khi compute bị thu hồi.

### 2.2. Tính toán: thực hiện thao tác trên dữ liệu

Tài nguyên tính toán gồm CPU, bộ nhớ và các thành phần phục vụ thực thi truy vấn hoặc chương trình. Nó làm những việc như:

- Đọc, giải mã và lọc dữ liệu.
- Join, sort, aggregate và tính hàm cửa sổ.
- Chạy biến đổi SQL do dbt tổ chức.
- Thực thi tác vụ Spark theo lô hoặc liên tục.
- Tính đặc trưng, tạo bảng tổng hợp hoặc chạy suy luận theo lô.

Compute cũng sử dụng mạng, đĩa tạm và cache. Vì vậy, “compute không giữ dữ liệu bền vững” không có nghĩa mọi nút xử lý hoàn toàn không chứa dữ liệu trong khi chạy.

### 2.3. Metadata và lớp quản lý: giúp dữ liệu trở thành tài nguyên có thể sử dụng

Biết rằng có một thư mục chứa các tệp chưa đủ để hiểu một bảng. Nền tảng còn cần thông tin như schema, vị trí dữ liệu, phiên bản bảng, phân vùng, quyền và trạng thái công bố.

Tùy hệ thống, metadata và điều khiển có thể được quản lý bởi catalog, dịch vụ giao dịch, thành phần điều phối hoặc các cơ chế riêng. Chúng có vòng đời và yêu cầu sẵn sàng riêng.

Nếu dữ liệu còn nguyên nhưng không tìm được metadata cần thiết, người dùng có thể không truy vấn đúng được. Do đó, phân tách compute với storage không có nghĩa chỉ cần bảo vệ các tệp dữ liệu mà bỏ qua catalog, cấu hình và lịch sử quản lý bảng.

## 3. Mô hình gắn lưu trữ với các nút tính toán

Trong nhiều kiến trúc shared-nothing truyền thống, dữ liệu được phân chia trên các nút, và mỗi nút xử lý phần dữ liệu mà nó giữ. Khái niệm shared-nothing mô tả việc các nút không dùng chung một bộ nhớ hoặc đĩa tập trung theo mô hình đơn giản; các thiết kế cụ thể vẫn có trao đổi mạng, sao chép và cơ chế phối hợp.

```mermaid
flowchart TB
    Q[Truy vấn hoặc tác vụ] --> C[Điều phối thực thi]
    C --> N1[Nút 1: CPU, RAM và dữ liệu cục bộ]
    C --> N2[Nút 2: CPU, RAM và dữ liệu cục bộ]
    C --> N3[Nút 3: CPU, RAM và dữ liệu cục bộ]
    N1 <--> N2
    N2 <--> N3
```

### 3.1. Những lợi thế có thể có

- Khai thác tính cục bộ dữ liệu, giảm một phần chi phí đọc từ xa.
- Kết hợp lưu trữ và xử lý trong một mô hình vận hành nhất quán.
- Tối ưu tốt cho các tải và cơ chế phân phối mà hệ thống được thiết kế phục vụ.

Không nên suy ra mô hình này luôn chậm hoặc lỗi thời. Với tải ổn định, yêu cầu độ trễ phù hợp và đội ngũ có năng lực vận hành, nó có thể đáp ứng tốt.

### 3.2. Những ràng buộc thường cần xem xét

Nếu muốn tăng CPU, có thể phải thêm nút mang cả dung lượng lưu trữ. Nếu cần nhiều dung lượng hơn, có thể phải thêm nút có CPU chưa cần sử dụng. Tăng hoặc giảm cụm có thể liên quan phân phối lại dữ liệu và ảnh hưởng tải đang chạy.

Tùy nền tảng, có thể có các nhóm nút chuyên dụng hoặc cơ chế mở rộng linh hoạt hơn mô tả đơn giản trên. Vì vậy, cần đánh giá cách hệ thống thực tế cấp phát và di chuyển dữ liệu, không kết luận chỉ từ một nhãn kiến trúc.

## 4. Mô hình dùng lưu trữ bền vững dùng chung và compute độc lập

Trong mô hình phân tách, dữ liệu bền vững nằm ở một lớp mà các nhóm compute có thể truy cập theo quyền. Mỗi nhóm compute đọc dữ liệu, xử lý và ghi kết quả theo cơ chế quản lý bảng hoặc công bố đã thiết kế.

```mermaid
flowchart TB
    CAT[Catalog, metadata và kiểm soát truy cập]
    S[(Lưu trữ dữ liệu bền vững dùng chung)]
    E[Compute tiếp nhận và chuẩn hóa]
    T[Compute biến đổi]
    B[Compute báo cáo]
    F[Compute backfill]
    CAT --- E
    CAT --- T
    CAT --- B
    CAT --- F
    E <--> S
    T <--> S
    B --> S
    F <--> S
```

Các nhóm compute có thể là các pool, cụm, warehouse thực thi hoặc tài nguyên cấp phát theo tác vụ. Tên gọi tùy sản phẩm. Một kiến trúc có thể che phần lớn chi tiết triển khai trong dịch vụ được quản lý.

### 4.1. Mở rộng độc lập hơn

Có thể giữ dữ liệu nhiều năm nhưng chỉ bật compute backfill khi cần. Cũng có thể tăng năng lực truy vấn trong giờ cao điểm mà không phải chủ động di chuyển toàn bộ dữ liệu sang các nút mới theo cách gắn chặt truyền thống.

Từ “độc lập” cần hiểu theo khả năng quản lý tài nguyên. Compute vẫn phụ thuộc vào khả năng phục vụ của storage, mạng, metadata và những giới hạn dùng chung khác. Độc lập cấp phát không có nghĩa độc lập hoàn toàn về hiệu năng hoặc sự cố.

### 4.2. Vòng đời compute có thể ngắn hơn vòng đời dữ liệu

Một tác vụ Spark có thể tạo cụm, đọc đầu vào, ghi bảng đầu ra rồi dừng. Một pool phục vụ truy vấn có thể tạm ngừng khi không dùng nếu nền tảng hỗ trợ.

Trước khi dừng, cần bảo đảm kết quả đã được commit hoặc công bố vào nơi bền vững. Không coi một tệp còn ở ổ tạm của executor là dữ liệu đã nạp thành công.

### 4.3. Phân tách ở nhiều mức

| Mức phân tách | Điều cần kiểm tra |
|---|---|
| Logic | API hoặc giao diện có mô tả storage và compute là hai loại tài nguyên không? |
| Cấp phát | Có thể tăng, giảm, tắt hoặc lập lịch compute mà không bắt buộc tăng storage tương ứng không? |
| Cô lập | Nhiều nhóm compute có tài nguyên thực thi tách biệt đến mức nào? |
| Vận hành | Sự cố hoặc bảo trì ở nhóm nào ảnh hưởng những thành phần nào? |
| Chi phí | Hệ thống tính chi phí storage, compute, I/O, mạng và dịch vụ liên quan ra sao? |

Hai sản phẩm cùng nói “tách storage và compute” có thể rất khác về những điểm này. Cần khảo sát khả năng thực tế trong phạm vi sử dụng dự kiến, thay vì xem cụm từ đó là một đặc tả đầy đủ.

## 5. Điều gì thay đổi với warehouse và lakehouse?

### 5.1. Trong warehouse

Một warehouse có thể cho phép nhiều nhóm compute truy vấn cùng tập dữ liệu được nền tảng quản lý. Các cơ chế giao dịch, lưu trữ, phân quyền và tối ưu thường được tích hợp ở mức độ tùy sản phẩm.

Người thiết kế vẫn cần xác định nhóm compute nào chạy biến đổi, nhóm nào phục vụ báo cáo, cách giới hạn đồng thời và khi nào tăng hoặc tạm ngừng tài nguyên. Các lớp cache, metadata hoặc dịch vụ nền có thể vẫn dùng chung.

### 5.2. Trong lakehouse

Một lakehouse thường đặt dữ liệu trong lớp lưu trữ như object storage và dùng engine để đọc/ghi các bảng được quản lý bằng metadata cùng cơ chế bảng tương ứng.

Cần phân biệt ba lớp:

```text
Định dạng tệp: cách dữ liệu của một tệp được mã hóa và tổ chức
Định dạng/giao thức bảng: cách một tập tệp tạo thành bảng, phiên bản và giao dịch
Catalog: cách tìm, quản lý và phối hợp truy cập metadata bảng theo thiết kế
```

Một thư mục tệp Parquet không tự có cùng mức quản lý với một bảng có giao thức giao dịch. Nhiều engine cùng đọc được Parquet cũng chưa chứng minh chúng cùng hiểu mọi tính năng của bảng hoặc có thể cùng ghi an toàn.

### 5.3. “Nhiều engine” cần có ma trận tương thích

Với mỗi engine, cần kiểm tra:

- Phiên bản bảng và các tính năng thực sự hỗ trợ.
- Cách hiểu kiểu dữ liệu, timestamp, `NULL` và phép tính số.
- Khả năng đọc, ghi, cập nhật, xóa và thay đổi schema.
- Cơ chế commit, kiểm soát xung đột và quyền qua catalog.
- Cách đọc snapshot và hành vi khi bảo trì hoặc dọn tệp.

Một engine hỗ trợ đọc không có nghĩa hỗ trợ ghi. Một engine hỗ trợ giao thức cơ bản không có nghĩa hiểu các tính năng nâng cao đã được bật bởi engine khác.

## 6. Cô lập tải công việc là lợi ích lớn nhưng có giới hạn

### 6.1. Tách tải theo mục tiêu phục vụ

Một thiết kế có thể phân bổ:

| Nhóm tải | Đặc trưng | Hướng quản lý compute |
|---|---|---|
| Tiếp nhận liên tục | Cần tiến độ ổn định và kiểm soát độ trễ | Tài nguyên ổn định, theo dõi backlog và checkpoint |
| Biến đổi định kỳ | Có phụ thuộc, thời hạn và mức tài nguyên dự kiến | Cấp phát theo lịch hoặc tác vụ; giới hạn phạm vi chạy |
| Báo cáo tương tác | Nhiều yêu cầu, nhạy với thời gian chờ | Pool riêng hoặc cơ chế ưu tiên/cô lập phù hợp |
| Backfill | Quét lớn, không chạy thường xuyên | Nhóm tạm, giới hạn đồng thời và tốc độ tác động |
| Khám phá | Tải khó dự đoán | Hạn mức và tài nguyên phù hợp, không chiếm phần phục vụ quan trọng |

Không bắt buộc mỗi hàng phải là một cụm riêng. Có thể bắt đầu bằng một nhóm compute với cơ chế quản lý tài nguyên, rồi tách khi số đo cho thấy tranh chấp hoặc yêu cầu phục vụ đủ rõ.

### 6.2. Compute riêng chưa loại bỏ mọi tranh chấp

Hai nhóm vẫn có thể cạnh tranh:

- Băng thông và số yêu cầu tới storage.
- Dịch vụ metadata hoặc catalog.
- Giới hạn tài khoản, mạng hoặc hạ tầng dùng chung.
- Quyền ghi, khóa và cơ chế commit cùng một bảng.
- Những tác vụ bảo trì thay đổi tập tệp hoặc phiên bản bảng.

Do đó, cần đo hiệu năng đầu cuối khi chạy đồng thời, không chỉ chạy từng nhóm riêng rồi kết luận đã cô lập hoàn toàn.

### 6.3. Tách đọc với ghi không tạo ra nhiều bản sao có thẩm quyền

Một bảng dùng chung nên có chính sách về ai được ghi và ghi theo cơ chế nào. Nhiều engine không nên tự cập nhật cùng một thư mục ngoài giao thức bảng.

Người đọc cũng cần biết đang dùng snapshot hoặc phiên bản nào khi yêu cầu tính tái lập. Nếu báo cáo gồm nhiều bảng được cập nhật độc lập, đọc snapshot nhất quán của từng bảng riêng lẻ chưa chắc tạo thành một phiên bản sản phẩm dữ liệu nhất quán giữa các bảng. Có thể cần manifest phiên bản hoặc cơ chế công bố phù hợp.

## 7. Hiệu năng: dữ liệu ở xa cần được tổ chức và đo đúng

### 7.1. Mạng và khả năng phục vụ của storage

Khi compute đọc dữ liệu qua mạng, độ trễ, băng thông, số yêu cầu và vị trí tài nguyên trở thành các yếu tố thiết kế. Đặt compute gần vùng lưu trữ về mặt hạ tầng có thể giảm độ trễ hoặc chi phí truyền, nhưng cần kiểm tra mô hình thực tế.

Tăng CPU không giải quyết được mọi nút thắt. Nếu tác vụ đang chờ đọc dữ liệu hoặc bị giới hạn tốc độ truy cập, thêm worker có thể làm tăng số yêu cầu và chi phí mà thời gian không giảm tương ứng.

### 7.2. Đọc ít dữ liệu hơn thường có ích hơn chỉ thêm máy

Các biện pháp có thể giảm I/O gồm:

- Chọn cột cần thiết với định dạng lưu trữ theo cột.
- Lọc sớm khi engine có thể đẩy điều kiện xuống lớp đọc.
- Tổ chức phân vùng phù hợp với cách truy vấn.
- Duy trì thống kê hoặc metadata hỗ trợ bỏ qua dữ liệu khi engine dùng được.
- Xây bảng tổng hợp có mục đích và quản lý được độ mới.

Không phải mọi bộ lọc đều được đẩy xuống hoặc giúp bỏ qua tệp. Cần xem kế hoạch thực thi và số byte thực sự được đọc. Việc viết một điều kiện trên cột ngày không tự bảo đảm truy vấn chỉ đọc một ngày nếu tổ chức dữ liệu không phù hợp.

### 7.3. Tệp quá nhỏ và phân vùng quá nhiều

Nhiều tệp nhỏ có thể làm tăng thời gian liệt kê, lập kế hoạch, mở tệp và xử lý metadata. Tệp quá lớn hoặc phân vùng không phù hợp cũng có thể ảnh hưởng mức song song và phạm vi cần đọc lại.

Không có một kích thước tệp tối ưu chung cho mọi engine và tải. Cần thử trên dữ liệu và truy vấn đại diện, đồng thời tính chi phí ghi, gộp tệp và bảo trì.

Khi thêm thao tác compaction hoặc tối ưu tệp, phải dùng cơ chế tương thích với giao thức bảng. Không xóa hoặc viết lại tệp tùy ý trong một bảng đang được quản lý.

### 7.4. Cache tạo khác biệt giữa lần chạy lạnh và ấm

Compute có thể giữ cache trong RAM, đĩa cục bộ hoặc lớp cache được quản lý. Một truy vấn lần đầu sau khi khởi động có thể chậm hơn những lần sau.

Khi so sánh:

- Ghi rõ compute vừa khởi động hay đã hoạt động.
- Phân biệt thời gian chờ cấp phát, lập kế hoạch và thực thi.
- Nêu dữ liệu đã được cache hay phải đọc từ storage.
- Kiểm tra cache có hợp lệ sau cập nhật không theo khả năng nền tảng.

Một thử nghiệm chỉ lặp cùng truy vấn trên cache ấm có thể đánh giá quá lạc quan hiệu năng của tải thực tế đa dạng. Ngược lại, chỉ đo lần khởi động lạnh cũng có thể không đại diện cho dịch vụ chạy liên tục.

### 7.5. Shuffle vẫn có thể cần đĩa và mạng giữa các nút

Tách storage bền vững không làm mất chi phí phân phối lại dữ liệu cho join hoặc aggregate. Spark và các engine phân tán khác vẫn có thể tạo shuffle, spill và dữ liệu tạm.

Cần cấp bộ nhớ, mạng và đĩa tạm phù hợp cho compute, theo dõi lệch khóa và tránh thu thập dữ liệu lớn về một tiến trình. Tính toán “không lưu trạng thái bền vững” không đồng nghĩa với nhu cầu tài nguyên cục bộ bằng không.

## 8. Chi phí: tách tài nguyên giúp nhìn rõ hơn, không tự bảo đảm rẻ hơn

### 8.1. Các thành phần cần đưa vào mô hình

Một mô hình khái niệm:

```text
Tổng chi phí trong kỳ
  = lưu trữ dữ liệu và lịch sử
  + compute đang chạy hoặc được cấp phát
  + I/O và yêu cầu storage khi có tính phí
  + truyền dữ liệu khi có tính phí
  + metadata, điều phối và dịch vụ nền liên quan
  + phần vận hành cần thiết
```

Không phải nền tảng nào cũng tính từng phần thành dòng phí riêng; một phần có thể đã được bao gồm trong đơn giá. Trước khi tính, xác nhận cấu trúc phí để tránh cộng hai lần hoặc bỏ sót.

Storage cũng gồm nhiều hơn dữ liệu nghiệp vụ hiện tại: lịch sử bảng, tệp chưa dọn, snapshot, bản sao và kết quả trung gian có thể làm tăng dung lượng thực tế.

### 8.2. Ví dụ tính đơn giản với số liệu giả định

Giả sử trong một tháng 30 ngày:

- Dung lượng trung bình được tính phí là 12 TB-tháng.
- Đơn giá lưu trữ giả định là 20 đơn vị tiền/TB-tháng.
- Compute báo cáo chạy 10 giờ/ngày, đơn giá giả định 2 đơn vị tiền/giờ.
- Compute biến đổi chạy 3 giờ/ngày, đơn giá giả định 4 đơn vị tiền/giờ.

Chỉ xét ba khoản đã nêu:

```text
Storage: 12 × 20 = 240
Compute báo cáo: 10 × 30 × 2 = 600
Compute biến đổi: 3 × 30 × 4 = 360
Tổng một phần: 240 + 600 + 360 = 1200 đơn vị tiền/tháng
```

Đây là mô hình học tập, không phải báo giá. Các đơn giá compute giả định đã gộp cấu hình tài nguyên của từng nhóm, không được nhân thêm số nút nếu đơn giá thực tế đã tính cho cả nhóm.

Nếu compute báo cáo cùng cấu hình phải chạy 24 giờ/ngày, phần đó trở thành `24 × 30 × 2 = 1440`, tăng 840 so với 600. Tuy nhiên, chỉ được so sánh hai phương án như tương đương khi việc dừng và khởi động đáp ứng được thời gian sẵn sàng, độ trễ và tải thực tế.

### 8.3. Những nguồn chi phí bất ngờ

- Nhiều cụm cùng quét lại một lượng dữ liệu lớn.
- Compute không tự dừng hoặc liên tục bị đánh thức bởi tác vụ nhỏ.
- Ghi quá nhiều tệp nhỏ rồi liên tục gộp lại.
- Backfill không giới hạn phạm vi.
- Di chuyển dữ liệu giữa vùng hoặc nền tảng không cần thiết.
- Giữ lịch sử và bản sao vượt nhu cầu.
- Tăng tài nguyên mà không xử lý phép nối sai hoặc dữ liệu lệch.

Cần gắn chi phí với sản phẩm dữ liệu, nhóm tải hoặc lần chạy khi nền tảng cho phép. Chỉ xem một tổng hóa đơn khó giải thích vì sao một thay đổi mô hình làm chi phí tăng.

## 9. Độ tin cậy và bảo mật trong kiến trúc phân tách

### 9.1. Dừng compute có an toàn không?

Tác vụ phải ghi checkpoint, kết quả và metadata cần thiết vào nơi bền vững theo giao thức được hỗ trợ. Nếu compute bị thu hồi giữa chừng, lần chạy lại cần biết dữ liệu nào đã commit và tránh tạo hiệu ứng lặp.

Với xử lý liên tục, trạng thái và checkpoint có yêu cầu riêng. Không mặc định có thể thu hồi bất kỳ nút hoặc cụm nào mà không ảnh hưởng tiến độ chỉ vì dữ liệu nguồn đã nằm ở storage dùng chung.

### 9.2. Storage dùng chung là một miền phụ thuộc quan trọng

Khi nhiều nhóm đọc cùng storage hoặc catalog, một sự cố ở lớp đó có thể ảnh hưởng rộng. Tăng số nhóm compute không khắc phục được tình trạng lớp lưu trữ hoặc metadata không khả dụng.

Kế hoạch phục hồi cần bao gồm dữ liệu, metadata bảng, catalog hoặc cấu hình liên quan, quyền và các phụ thuộc nguồn. Sao lưu tệp nhưng không có cách tìm và hiểu đúng phiên bản bảng có thể không đáp ứng mục tiêu khôi phục.

### 9.3. Mỗi nhóm compute cần danh tính và quyền phù hợp

Tài khoản chạy báo cáo không tự cần quyền sửa dữ liệu nguồn. Tài khoản backfill không nên mặc định có quyền ghi mọi bảng chỉ vì nó là compute tạm.

Trong lakehouse, cần xem cả quyền qua catalog và quyền trực tiếp vào object storage. Nếu một người bị chặn ở engine truy vấn nhưng vẫn có thể đọc tệp gốc bằng đường khác, chính sách có thể chưa được thực thi đúng phạm vi.

### 9.4. Cache, đĩa tạm và log vẫn thuộc phạm vi dữ liệu

Khi compute xử lý dữ liệu hạn chế, nội dung có thể xuất hiện trong bộ nhớ, đĩa tạm, bản ghi lỗi hoặc kết quả notebook. Cần chính sách truy cập, dọn dẹp và vòng đời tương ứng.

Thu hồi quyền đọc nguồn không tự xóa mọi tệp người dùng đã xuất trước đó. Việc chia sẻ, xuất và lưu bản sao cần được khảo sát như những ranh giới riêng.

## 10. Tình huống thiết kế một nền tảng phân tích bán hàng

Các dữ kiện sau là giả định học tập:

- Dữ liệu bền vững được giữ trong một lớp dùng chung.
- Báo cáo tương tác chủ yếu được dùng từ 08:00 đến 18:00.
- Pipeline biến đổi phải công bố dữ liệu ngày trước trước 07:30.
- Mỗi tháng có một backfill lớn, có thể chạy ngoài giờ nhưng không được làm thay đổi kết quả báo cáo đang được sử dụng.
- Các nhóm đọc cùng định nghĩa bảng, nhưng có quyền khác nhau.

### 10.1. Phác thảo tài nguyên

Có thể dùng:

1. Một nhóm compute cho biến đổi định kỳ, với lịch và giới hạn tài nguyên để đáp ứng hạn 07:30.
2. Một nhóm compute báo cáo, có chính sách khởi động trước giờ sử dụng và xử lý yêu cầu ngoài giờ theo nhu cầu thực tế.
3. Một nhóm compute backfill tạm, giới hạn đồng thời và ghi vào phạm vi hoặc phiên bản được kiểm soát.
4. Storage, catalog và cơ chế quản lý bảng dùng chung, có theo dõi tải và phân quyền.

Đây là phương án cần kiểm chứng, không phải kết luận luôn cần ba cụm. Nếu một nhóm compute với quản lý tài nguyên đáp ứng tốt và đơn giản hơn, có thể bắt đầu như vậy.

### 10.2. Công bố kết quả backfill

Backfill không nên ghi đè tùy ý từng phần khi người dùng có thể đọc phiên bản chưa hoàn chỉnh. Có thể xây đầu ra thay thế, kiểm tra rồi công bố theo cơ chế của nền tảng.

Nếu sản phẩm gồm nhiều bảng phụ thuộc, cần biết khi nào cả tập bảng được xem là một phiên bản sẵn sàng. Với dữ liệu dùng chung, người đọc vẫn cần hợp đồng về phiên bản, thời gian và trạng thái công bố.

### 10.3. Các phép đo trước khi chốt thiết kế

| Phép đo | Câu hỏi cần trả lời |
|---|---|
| Thời gian cấp phát và truy vấn lạnh | Có khởi động kịp giờ sử dụng và đáp ứng yêu cầu đầu tiên không? |
| Độ trễ p95/p99 và tỷ lệ lỗi báo cáo | Tải đồng thời có đáp ứng kỳ vọng người dùng không? |
| Thời gian pipeline đầu cuối | Dữ liệu qua kiểm tra và công bố trước 07:30 không? |
| Số byte đọc và số yêu cầu storage | Tăng compute có đang làm tăng I/O không cần thiết không? |
| Chạy đồng thời báo cáo với backfill | Tranh chấp storage, catalog hoặc bảng còn ảnh hưởng thế nào? |
| Khởi động lại khi đang ghi | Có phục hồi mà không nhân đôi hoặc mất dữ liệu không? |
| Chi phí theo lần chạy và theo kỳ | Lịch, cấu hình và mức đồng thời có nằm trong giới hạn không? |
| Kiểm tra quyền | Nhóm đọc có thể vượt chính sách qua engine hay đường đọc tệp khác không? |

Không dùng thời gian của một truy vấn duy nhất làm đại diện cho toàn bộ nền tảng. Bộ đo cần phản ánh các truy vấn, quy mô, cập nhật và tình huống lỗi quan trọng.

## 11. Lộ trình áp dụng và chuyển đổi

### 11.1. Xác định lý do thay đổi

Nêu rõ hạn chế hiện tại: thiếu dung lượng nhưng dư compute, backfill ảnh hưởng báo cáo, tài nguyên nhàn rỗi hoặc khó phục hồi. Đặt chỉ số để biết kiến trúc mới có giải quyết hạn chế đó không.

### 11.2. Lập bản đồ dữ liệu và phụ thuộc

Ghi bảng, pipeline, người dùng, quyền, tệp xuất, metadata và các phụ thuộc vận hành. Phân loại dữ liệu nào là nguồn có thẩm quyền và dữ liệu nào có thể tái tạo.

### 11.3. Chọn một phạm vi nhỏ để thử

Dùng một nhóm bảng có trường hợp cập nhật, xóa hoặc lịch sử phù hợp. Kiểm tra truy vấn, tính đúng, công bố, khởi động lại và chi phí, không chỉ thử đọc một tệp.

### 11.4. Đối soát trước khi chuyển người dùng

So sánh tập khóa, grain, giá trị, ngày nghiệp vụ và những chỉ tiêu quan trọng. Kiểm tra các khác biệt về kiểu, múi giờ, làm tròn và thứ tự phiên bản.

Chạy song song có thể hỗ trợ đối chiếu nhưng cũng tạo chi phí và nhiều bản sao. Cần giới hạn thời gian, định rõ bên có thẩm quyền và cách kết thúc giai đoạn chuyển đổi.

### 11.5. Bàn giao và theo dõi sau thay đổi

Tài liệu cần cho biết nhóm compute phục vụ việc gì, khi nào chạy, ai xử lý lỗi, cách backfill và giới hạn tài nguyên. Quy trình DataOps phải giữ cấu hình, mô hình, quyền và kiểm tra phù hợp với kiến trúc đã chọn.

Khi dữ liệu và tải thay đổi, xem lại tổ chức tệp, cache, mức đồng thời và chính sách cấp phát. Phân tách tài nguyên tạo khả năng điều chỉnh; lợi ích chỉ xuất hiện khi các điều chỉnh dựa trên số đo.

## 12. Những nhầm lẫn thường gặp

### “Tách storage và compute thì compute hoàn toàn không lưu dữ liệu”

Compute vẫn có bộ nhớ, cache, shuffle và đĩa tạm. Điểm chính là dữ liệu bền vững và vòng đời xử lý không bị gắn chặt theo cùng một đơn vị cấp phát.

### “Thêm compute sẽ luôn nhanh hơn”

Tốc độ có thể bị giới hạn bởi I/O, mạng, metadata, dữ liệu lệch hoặc phần công việc không song song được. Cần đo nút thắt trước khi mở rộng.

### “Các nhóm compute riêng thì không ảnh hưởng nhau”

Chúng vẫn có thể dùng chung storage, catalog, giới hạn tài khoản và cơ chế ghi bảng. Cô lập compute là một phần của cô lập tải.

### “Lưu một bản dữ liệu thì không còn bản sao”

Vẫn có thể có cache, snapshot, đầu ra trung gian và tệp xuất. Mục tiêu giảm sao chép không thay thế quản lý vòng đời và lineage.

### “Nhiều engine đọc được tệp thì có thể cùng ghi”

Ghi bảng cần tuân thủ giao thức, tính năng, metadata và cơ chế kiểm soát xung đột tương thích. Khả năng đọc định dạng tệp không đủ để bảo đảm điều đó.

### “Có thể tắt compute bất kỳ lúc nào mà không ảnh hưởng yêu cầu phục vụ”

Cần tính thời gian cấp phát, cache lạnh, tác vụ đang chạy, checkpoint và tải ngoài giờ. Tiết kiệm giờ chạy phải được đánh giá cùng thời gian sẵn sàng và độ tin cậy.

## 13. Bài tập tự kiểm tra

Các bài sau độc lập và dùng dữ kiện giả định.

### Bài 1: Phân biệt các tài nguyên

Một tác vụ Spark đọc 2 TB từ object storage, dùng RAM và đĩa tạm để join, ghi bảng kết quả rồi dừng cụm.

Hãy phân loại nơi nào giữ dữ liệu bền vững, nơi nào phục vụ tính toán tạm thời và metadata nào cần tồn tại sau khi cụm dừng. Vì sao checkpoint hoặc kết quả không nên chỉ nằm ở đĩa tạm của cụm?

### Bài 2: Giải thích một thử nghiệm chậm

Đội ngũ tăng gấp đôi số worker nhưng thời gian truy vấn gần như không đổi. Số byte đọc từ storage tăng và nhiều tác vụ chờ I/O.

Có thể nêu những giả thuyết nào? Cần đo hoặc xem kế hoạch gì trước khi tăng worker tiếp? Không kết luận một nguyên nhân duy nhất chỉ từ những dữ kiện này.

### Bài 3: Tính chi phí có giới hạn

Một tháng giả định có 30 ngày. Compute dùng đơn giá gộp 3 đơn vị tiền/giờ, chạy 6 giờ/ngày. Storage trung bình là 8 TB-tháng với đơn giá 15 đơn vị tiền/TB-tháng.

Tính tổng hai khoản. Nếu còn phí yêu cầu storage và truyền dữ liệu chưa được cung cấp, có được gọi kết quả là tổng chi phí toàn nền tảng không?

### Bài 4: Kiểm tra lời hứa cô lập

Báo cáo và backfill dùng hai nhóm compute riêng nhưng cùng một bảng và lớp lưu trữ. Khi backfill chạy, báo cáo vẫn chậm hơn.

Hãy chỉ ra ít nhất ba tài nguyên hoặc cơ chế dùng chung cần khảo sát. Đề xuất một cách kiểm tra để phân biệt ảnh hưởng compute với ảnh hưởng storage hoặc metadata.

### Bài 5: Nhiều engine cùng dùng bảng

Hai engine đều đọc được các tệp dạng cột. Một engine cập nhật bảng bằng một tính năng mới của giao thức bảng; engine còn lại chưa được kiểm chứng với tính năng đó.

Vì sao chưa nên cho engine thứ hai tự ghi vào cùng bảng? Cần có những bằng chứng tương thích và quyền nào trước khi dùng chung?

## 14. Gợi ý tự đối chiếu

**Bài 1:** Object storage giữ đầu vào và kết quả theo thiết kế bền vững; RAM, shuffle và đĩa tạm phục vụ thực thi. Metadata cần gồm thông tin tìm bảng, schema, phiên bản/commit và trạng thái công bố; checkpoint cần được lưu bền vững nếu quy trình khôi phục phụ thuộc vào nó. Đĩa tạm có thể mất khi cụm dừng hoặc nút bị thay thế, nên không đáp ứng vòng đời dữ liệu cần giữ.

**Bài 2:** Có thể tác vụ bị giới hạn I/O hoặc mạng, tổ chức dữ liệu làm đọc quá nhiều, tăng worker làm cache kém hiệu quả hoặc có vấn đề trong kế hoạch join và phân phối. Xem số byte thực đọc, thời gian chờ, mức sử dụng CPU, số yêu cầu storage, kế hoạch thực thi, shuffle và độ lệch tác vụ. Những dữ kiện đã cho chưa đủ xác nhận duy nhất một nguyên nhân.

**Bài 3:** Compute là `3 × 6 × 30 = 540`; storage là `8 × 15 = 120`; tổng hai khoản là 660 đơn vị tiền/tháng. Chưa được gọi đó là tổng chi phí toàn nền tảng nếu còn các khoản áp dụng chưa được tính. Cũng cần xác nhận đơn giá và đơn vị có đúng phạm vi tài nguyên đang ước lượng không.

**Bài 4:** Có thể cùng dùng băng thông, giới hạn yêu cầu storage, catalog, dịch vụ metadata, cơ chế commit bảng hoặc hạ tầng mạng. Chạy bộ truy vấn đại diện khi không có backfill, khi backfill chỉ đọc và khi backfill ghi theo phạm vi kiểm thử; đồng thời đo tài nguyên từng nhóm và các thành phần chung. Các phép thử phải có phạm vi kiểm soát, tránh thay đổi dữ liệu phục vụ thật chỉ để đo.

**Bài 5:** Đọc định dạng tệp không chứng minh hiểu giao thức bảng và tính năng mới. Engine thứ hai có thể diễn giải sai metadata hoặc ghi một trạng thái không tương thích. Cần kiểm chứng phiên bản và tính năng đọc/ghi, schema, commit, kiểm soát xung đột, chính sách bảo trì và quyền trên catalog/storage trong môi trường phù hợp trước khi cấp quyền ghi dùng chung.

## 15. Ghi nhớ

Phân tách lưu trữ với tính toán giúp điều chỉnh dung lượng dữ liệu, năng lực xử lý và vòng đời tài nguyên độc lập hơn. Nó hỗ trợ warehouse và lakehouse dùng nhiều nhóm compute cho biến đổi, báo cáo và backfill mà không bắt buộc tạo một kho dữ liệu bền vững riêng cho mỗi nhóm.

Lợi ích phải được kiểm chứng cùng các phụ thuộc còn lại: storage, mạng, metadata, giao thức bảng, cache và quyền. Khi thiết kế pipeline với dbt, Spark, bộ điều phối và DataOps, cần đặt tính đúng, điều kiện công bố, khả năng phục hồi và chi phí đầu cuối bên cạnh mục tiêu mở rộng tài nguyên.