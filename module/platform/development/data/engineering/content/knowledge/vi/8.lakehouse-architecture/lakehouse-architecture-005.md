# Sử dụng time travel và khôi phục trạng thái bảng

Một mô hình vừa triển khai làm số tiền của một thanh toán tăng gấp mười lần. Trong lúc nhóm tìm lỗi, pipeline tiếp nhận vẫn ghi thêm các giao dịch hợp lệ. Kho dữ liệu có lịch sử bảng, nên có thể đọc phiên bản trước khi lỗi xảy ra. Nhưng đưa cả bảng về phiên bản cũ có thể đồng thời làm mất những giao dịch hợp lệ đến sau đó.

Time travel giúp quan sát một trạng thái lịch sử còn được hệ thống giữ. Khôi phục là một hành động thay đổi trạng thái đang phục vụ. Hai việc liên quan nhưng không thay thế nhau. Muốn phục hồi đúng, cần xác định phiên bản cần đọc, phạm vi lỗi, những thay đổi hợp lệ cần giữ và các bảng, checkpoint, báo cáo phụ thuộc.

Bài này trình bày cách dùng những năng lực đó trong lakehouse, với các tác vụ Spark, mô hình dbt, điều phối và quy trình DataOps.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt truy vấn lịch sử, đọc snapshot cố định, restore, sửa dữ liệu có chọn lọc và xây lại từ nguồn.
- Chọn phiên bản bảng theo định danh hoặc thời điểm mà không nhầm thời gian commit với thời gian nghiệp vụ.
- Đánh giá một phiên bản còn có thể đọc dựa trên cả dữ liệu, metadata, quyền và tính tương thích.
- Lập kế hoạch khôi phục bảo toàn thay đổi hợp lệ sau phiên bản tốt cuối cùng.
- Kiểm tra ảnh hưởng tới nhiều bảng, dashboard, checkpoint và consumer tăng dần.
- Thiết kế thời hạn lịch sử, bằng chứng phục hồi và các cuộc diễn tập có phạm vi rõ ràng.

## 2. Time travel trả lời câu hỏi nào?

### 2.1. Đọc trạng thái bảng tại một phiên bản

Một bảng lakehouse có thể duy trì những trạng thái đã commit, được nhận diện bằng snapshot ID, version, commit hoặc cơ chế tương đương của giao thức bảng.

Time travel cho phép reader chọn một trạng thái lịch sử còn khả dụng thay vì luôn đọc trạng thái hiện hành. Ví dụ:

```text
Bảng hiện hành: phiên bản S3
Truy vấn phân tích sự cố: đọc phiên bản S1
```

Việc đọc S1 không tự làm bảng hiện hành quay về S1. Những reader khác vẫn có thể đọc S3 theo giao diện và quyền của họ.

Tên hàm, cú pháp SQL, cách chọn timestamp và mức hỗ trợ phụ thuộc engine, connector, catalog và loại bảng. Không suy rằng mọi bảng trên object storage đều có time travel chỉ vì các tệp cũ vẫn tồn tại.

### 2.2. Snapshot không nhất thiết là một bản sao đầy đủ

Nhiều trạng thái có thể cùng tham chiếu tệp không thay đổi. Metadata của một snapshot xác định tập dữ liệu logic thuộc trạng thái đó theo giao thức.

```mermaid
flowchart TD
    S1[Phiên bản S1] --> A[Tệp A]
    S1 --> B[Tệp B]
    S2[Phiên bản S2] --> A
    S2 --> C[Tệp C thay phần B]
```

Đọc S1 cần metadata để tìm A/B và cần cả hai tệp còn khả dụng. Nếu B đã bị dọn, nhìn thấy tên S1 trong một bảng lịch sử không chứng minh có thể truy vấn đầy đủ S1.

Tương tự, giữ mọi tệp nhưng mất metadata cần thiết không tự tạo khả năng đọc đúng phiên bản. Quản lý lịch sử phải xét cả hai.

### 2.3. Lịch sử bảng khác lịch sử nghiệp vụ

Time travel đọc những gì một phiên bản bảng biểu diễn. Nếu bảng là trạng thái hiện tại của khách, phiên bản hôm qua phản ánh dữ liệu mà pipeline đã áp dụng hôm qua; nó không tự cung cấp mọi trạng thái nghiệp vụ trong ngày.

Một giao dịch xảy ra ngày 01/05 nhưng đến kho ngày 03/05 có thể chưa xuất hiện trong snapshot tạo ngày 02/05. Điều này không thay đổi ngày nghiệp vụ của giao dịch.

Cần phân biệt:

| Câu hỏi | Dữ liệu cần có |
|---|---|
| Bảng đã chứa gì sau commit S1? | Snapshot/version S1 còn đọc được |
| Khách thuộc khu vực nào lúc giao dịch? | Lịch sử hiệu lực thuộc tính và thời điểm giao dịch |
| Hệ thống thực sự biết gì khi phát dự đoán? | Thông tin khả dụng ở đường phục vụ, phiên bản đầu vào và logic khi đó |
| Báo cáo nào từng được người dùng nhìn thấy? | Phiên bản công bố, dữ liệu và cấu hình phục vụ liên quan |

Time travel có thể hỗ trợ các câu hỏi sau, nhưng không thay thế những thông tin còn thiếu. Một snapshot của một bảng riêng không tự là nhật ký đầy đủ của mọi quyết định.

## 3. Đọc lịch sử, restore và xây lại là những thao tác khác nhau

| Thao tác | Tác động lên trạng thái đang phục vụ | Khi có ích | Giới hạn cần kiểm tra |
|---|---|---|---|
| Truy vấn time travel | Thường không thay đổi bảng hiện hành | Điều tra, so sánh, tái lập một đầu vào | Lịch sử, quyền và kiểu dữ liệu còn đọc được không? |
| Đọc theo snapshot cố định | Giữ một phiên bản cho công việc đã chọn | Đối soát, backfill, tập huấn luyện có phiên bản | Có đủ thời hạn giữ cho toàn bộ reader không? |
| Tạo bản sao từ lịch sử | Tạo một tài nguyên khác theo cơ chế hỗ trợ | Phân tích hoặc chuẩn bị phục hồi tách biệt | Sao chép vật lý hay tham chiếu dùng chung, vòng đời có độc lập không? |
| Restore/chuyển trạng thái | Đổi dữ liệu hiện hành theo trạng thái đã chọn | Phục hồi một phạm vi toàn bảng được phép | Những commit hợp lệ sau mốc đó sẽ bị ảnh hưởng thế nào? |
| Sửa có chọn lọc | Tạo thay đổi cho những khóa/phạm vi bị lỗi | Lỗi hẹp, còn thay đổi hợp lệ cần giữ | Đã xác định đủ mọi khóa và bảng phụ thuộc chưa? |
| Xây lại từ nguồn | Tái tạo đầu ra theo code và dữ liệu được chọn | Lịch sử bảng không còn hoặc lỗi lan rộng | Nguồn, lịch sử, code, tham chiếu và thời gian xử lý có đủ không? |

Từ restore trong mỗi nền tảng có thể có semantics khác nhau. Nó có thể tạo một commit hiện hành mới biểu diễn trạng thái cũ, thay đổi tham chiếu hoặc dùng một cơ chế riêng. Cần đọc đúng bảo đảm thay vì suy rằng lịch sử giao dịch đã bị xóa hay thời gian của hệ thống đã quay ngược.

Một bản clone cũng không tự là backup độc lập. Nếu nó dùng chung tệp hoặc phụ thuộc cùng miền dữ liệu/metadata, cần hiểu khả năng đọc sau khi tài nguyên nguồn được dọn hoặc mất.

## 4. Chọn phiên bản theo ID và theo thời điểm

### 4.1. Định danh phiên bản thường rõ hơn cho tái lập

Khi đã xác định S1 là đầu vào cần dùng, ghi định danh chính xác mà engine/giao thức cung cấp. Một nhãn tự đặt như `last_good` chỉ hữu ích khi nó được quản lý và còn trỏ đúng phiên bản đã kiểm tra.

Metadata phục vụ điều tra có thể gồm:

```text
tên và định danh bảng
snapshot/version/commit ID
thời điểm commit theo hệ thống
operation và run ID nếu được cung cấp
code_version và phạm vi nguồn liên quan
kết quả kiểm tra/công bố
```

Không tự dùng version ID làm số thứ tự nghiệp vụ nếu giao thức không bảo đảm cách diễn giải đó. Source version của một payment cũng khác với version của cả bảng.

### 4.2. Timestamp cần múi giờ và quy tắc chọn

Một yêu cầu “đọc bảng lúc 08:15” còn thiếu:

- Ngày và múi giờ nào?
- Engine chọn commit trước/gần timestamp đó theo quy tắc nào?
- Timestamp là thời gian commit, ghi metadata hay thời điểm khác?
- Nếu không có commit đúng thời điểm, phiên bản nào được chọn?
- Engine có yêu cầu metadata hoặc đường dẫn chưa bị thay đổi không?

Cách chọn theo timestamp cần được xác minh trên nền tảng. Không mặc định hai engine luôn ánh xạ cùng timestamp sang cùng snapshot nếu chúng dùng metadata/cấu hình khác nhau.

### 4.3. Truy vấn cần ghi rõ phạm vi lịch sử

Các dòng sau là **mã giả khái niệm**, không phải SQL dùng trực tiếp cho một sản phẩm:

```text
historical_rows = READ_TABLE(table_id, snapshot_id = S1)
current_rows    = READ_TABLE(table_id, snapshot_id = S3)
```

Trong triển khai, dùng cú pháp hoặc API được engine và giao thức bảng hỗ trợ. Nếu đọc theo đường dẫn tệp để bỏ qua catalog, có thể mất quyền, schema hoặc ngữ nghĩa snapshot; không coi đó là cách thay thế tương đương nếu chưa kiểm chứng.

## 5. Lịch sử có sẵn đến đâu?

### 5.1. Cần đủ dữ liệu và metadata

Một snapshot đọc được cần các thành phần liên quan còn tồn tại và có thể sử dụng, chẳng hạn metadata bảng, manifest/log/checkpoint theo giao thức và các tệp dữ liệu mà trạng thái tham chiếu.

Cần khảo sát:

- Thời hạn giữ snapshot hoặc phiên bản logic.
- Thời hạn dọn tệp không còn thuộc các phiên bản được giữ.
- Quy tắc lifecycle/versioning ở storage.
- Quyền và khóa cần để đọc dữ liệu lịch sử.
- Tính tương thích của reader với schema và tính năng bảng.
- Việc di chuyển, xóa bảng hoặc thay catalog ảnh hưởng lịch sử ra sao.

Một dịch vụ giữ version object không tự tái tạo được lịch sử bảng hợp lệ. Ngược lại, lịch sử bảng còn tên snapshot không bảo vệ tệp nếu một rule storage xóa ngoài giao thức.

### 5.2. Time travel không thay backup

Snapshot cùng dựa trên một tập tệp/cơ sở hạ tầng có thể hỗ trợ sửa lỗi logic nhanh, nhưng không bao phủ mọi tình huống mất tài khoản, xóa có quyền, hỏng metadata hoặc mất một miền phụ thuộc.

Backup và phục hồi cần mục tiêu riêng, phạm vi dữ liệu/metadata/quyền, mức độc lập và bằng chứng diễn tập. Không chỉ kiểm tra “đọc được phiên bản hôm qua” rồi kết luận mọi sự cố lưu trữ đã được bảo vệ.

### 5.3. Lịch sử cũng thuộc vòng đời dữ liệu

Dữ liệu bị xóa khỏi hiện hành có thể còn trong phiên bản cũ. Nếu có yêu cầu xử lý vòng đời cụ thể, cần xác định mức truy cập và mức xóa phải đạt trong phạm vi áp dụng.

Không giữ lịch sử vô hạn chỉ vì cần time travel. Đồng thời, không giảm retention dưới thời gian cần cho reader, đối soát hoặc phục hồi mà chưa giải quyết mâu thuẫn. Quyết định phải gắn với mục đích và chủ sở hữu.

### 5.4. Dữ liệu chuyển tầng có thể còn nhưng chưa đọc kịp

Tệp lịch sử có thể nằm ở lớp lưu cần bước phục hồi hoặc có đặc tính truy cập khác. Khả năng “vẫn tồn tại” chưa đủ để đạt hạn khôi phục sản phẩm.

Tính cả thời gian lấy dữ liệu, cấp compute, đọc, tái biến đổi, kiểm tra và công bố. Chi phí truy xuất, request, truyền dữ liệu và lưu bản phục hồi tạm, nếu áp dụng, cũng cần được tính.

## 6. Tình huống xuyên suốt: sửa tiền sai mà giữ giao dịch mới

Đây là dữ liệu học tập giả định. Mọi thời điểm commit dùng **UTC**, tiền là **VND nguyên**, chỉ có nguồn SHOP_A. Mỗi payment hiện hành có đúng một khóa; bộ chuẩn không có hoàn, phí hoặc tỷ giá.

Tất cả payment thuộc ngày nghiệp vụ **2026-05-01**. Timestamps sau là thời điểm commit của bảng, không phải paid_at.

### 6.1. Các phiên bản

| Phiên bản | Commit UTC ngày 02/05/2026 | Thay đổi | Tổng hiện hành, VND |
|---|---|---|---:|
| S0 | 08:00 | P1 = 100000, P2 = 200000 | 300000 |
| S1 | 08:10 | Thêm P3 = 50000 | 350000 |
| S2 | 08:20 | Phép biến đổi lỗi ghi P1 thành 1000000 | 1250000 |
| S3 | 08:30 | Thêm P4 hợp lệ = 70000 | 1320000 |

Nguồn có thẩm quyền xác nhận tiền P1 vẫn phải là 100000; số 1000000 là lỗi biến đổi trong kho. P4 được xác nhận hợp lệ. Snapshot tốt cuối cùng trước lỗi là S1, nhưng S1 chưa có P4.

Lúc 08:35, đối soát phát hiện lỗi. Bảng đang ở S3.

### 6.2. Dùng time travel để điều tra

Đọc S1 cho thấy ba payment, tổng 350000. Đọc S2 cho thấy cùng ba khóa nhưng P1 tăng 900000. Đọc S3 cho thấy P4 mới, hợp lệ, tăng thêm 70000.

So theo khóa giúp tách:

```text
Lỗi cần sửa: P1 tăng sai 900000
Thay đổi hợp lệ sau mốc tốt: P4 thêm 70000
Không đổi: P2 và P3
```

Tổng chênh S3 so với S1 là 970000, gồm lỗi 900000 và giao dịch hợp lệ 70000. Không được coi toàn bộ chênh lệch 970000 là lỗi cần loại.

### 6.3. Restore toàn bảng về S1 sẽ có tác động gì?

Nếu cơ chế restore được hỗ trợ tạo trạng thái hiện hành giống S1, bảng trở lại ba payment tổng 350000. P1 được sửa, nhưng P4 không còn trong trạng thái hiện hành đó.

Không có nghĩa P4 bị mất ở mọi nơi nếu nguồn/raw còn giữ; có nghĩa đường phục vụ vừa bỏ một giao dịch hợp lệ mà cần đưa lại theo kế hoạch. Không tuyên bố đã phục hồi đủ chỉ vì tổng quay về 350000.

Có thể chọn restore rồi áp dụng lại các thay đổi hợp lệ nếu đó là phương án phù hợp. Khi đó phải có danh sách phạm vi cần replay, phiên bản logic đúng, cơ chế chống trùng và điều kiện công bố.

### 6.4. Sửa có chọn lọc hoặc dựng phiên bản thay thế

Trong bộ bài, có thể tạo đầu ra sửa P1 về 100000 đồng thời giữ P2/P3/P4. Sau kiểm tra, trạng thái mục tiêu là:

| Payment | Tiền, VND |
|---|---:|
| P1 | 100000 |
| P2 | 200000 |
| P3 | 50000 |
| P4 | 70000 |
| Tổng | 420000 |

Có bốn payment. Chênh so với S3 là **-900000**, không phải -970000. Chênh so với S1 là +70000 do P4 hợp lệ.

Nguồn P1 đã xác nhận là căn cứ sửa; snapshot S1 là bằng chứng lịch sử hỗ trợ. Không sửa theo giá trị cũ chỉ vì nó cũ hơn, nếu dữ kiện nguồn cho thấy thực tế đã thay đổi hợp lệ.

### 6.5. Phương án nào được chọn?

Với lỗi hẹp, khóa và nguồn rõ, sửa chọn lọc có thể giữ thay đổi hợp lệ và giảm phạm vi ảnh hưởng. Với lỗi lan rộng không xác định đủ khóa, dựng lại từ snapshot tốt hoặc nguồn có thể dễ kiểm chứng hơn.

Quyết định cần xét tính đầy đủ bằng chứng, khả năng ghi, mức đồng thời, thời gian và đầu ra phụ thuộc. Không có quy tắc rằng restore toàn bảng luôn nhanh hơn hoặc sửa từng dòng luôn an toàn hơn.

## 7. Lập kế hoạch khôi phục trước thao tác ghi

### 7.1. Xác định phạm vi sự cố

Ghi rõ:

```text
Bảng và sản phẩm bị ảnh hưởng
Phiên bản tốt, phiên bản lỗi đầu tiên, phiên bản hiện hành
Khoảng thời gian triển khai/code lỗi
Khóa, partition hoặc predicate có thể bị ảnh hưởng
Các commit hợp lệ sau mốc tốt
Nguồn có thẩm quyền và dữ liệu có thể replay
Các consumer/bảng/cache đã nhận dữ liệu lỗi
```

Nếu lỗi biến đổi có thể ảnh hưởng nhiều bảng, không dừng điều tra ở bảng đầu tiên phát hiện. Lineage, run metadata và phạm vi code triển khai giúp xác định các đầu ra khác.

### 7.2. Chọn cách kiểm soát writer

Trong khi khôi phục, writer mới có thể làm phiên bản hiện hành thay đổi. Có thể cần tạm dừng một số tác vụ, cô lập phạm vi, dựng bảng thay thế hoặc dùng transaction/kiểm soát đồng thời được hỗ trợ.

Không mặc định phải dừng toàn bộ nền tảng. Cũng không sửa từ S3 rồi ghi đè cả bảng khi S4/S5 hợp lệ đã xuất hiện trong lúc chuẩn bị.

Trước commit/công bố, cần xác minh điều kiện đầu vào và phạm vi mới vẫn được bảo vệ. Nếu snapshot hiện hành thay đổi, đánh giá lại hoặc rebase theo cơ chế được hỗ trợ; không bỏ qua kiểm tra vì mục tiêu “khôi phục nhanh”.

### 7.3. Tạo đầu ra chuẩn bị khi cần

Có thể đọc lịch sử vào một tài nguyên thử/chuẩn bị, áp dụng các thay đổi hợp lệ và kiểm tra trước khi chuyển đường phục vụ.

Phải biết tài nguyên đó là sao chép độc lập hay tham chiếu dùng chung, ai được đọc và vòng đời thế nào. Không tạo bản sao dữ liệu hạn chế trong môi trường mở chỉ để tiện điều tra.

Nếu cách phục hồi ghi trực tiếp vào bảng đang phục vụ, cần bảo đảm transaction và điều kiện công bố phù hợp với hậu quả của lỗi. Một kiểm tra chỉ chạy sau khi người dùng đã đọc dữ liệu sửa dở có thể chưa đủ.

### 7.4. Định nghĩa kết quả cần đạt

Trong tình huống bài:

```text
Tập khóa hiện hành: P1, P2, P3, P4
Một dòng hiện hành mỗi payment
P1 đúng 100000 theo nguồn
P2/P3/P4 giữ giá trị hợp lệ
Tổng 420000 VND, đúng ngày nghiệp vụ
Bảng tổng hợp và báo cáo dùng đúng phiên bản đã sửa
Không tái áp dụng code lỗi hoặc nhân dữ liệu khi retry
```

Các điều kiện này cụ thể hơn “restore thành công” và giúp lựa chọn phương án có thể kiểm chứng.

## 8. Đối chiếu phiên bản trước, sau và nguồn

### 8.1. Kiểm tra khóa trước khi ghép

Trước khi full join S1/S3 hoặc nguồn/đầu ra sửa, kiểm tra grain và khóa duy nhất. Hai tập có khóa trùng có thể làm chính truy vấn đối chiếu bị fanout.

Với mỗi khóa, phân loại:

- Chỉ có ở phiên bản cũ.
- Chỉ có ở phiên bản mới.
- Cùng khóa, cùng giá trị cần so.
- Cùng khóa, khác giá trị hoặc thuộc tính quan trọng.

Không dùng `SUM(DISTINCT amount)` để xử lý bản sao. Hai payment khác nhau cùng số tiền vẫn là hai giao dịch hợp lệ.

### 8.2. So tổng cùng các lát cắt

Tổng S1/S3 giúp phát hiện khác biệt, nhưng không phân biệt đúng sai. So theo payment, ngày nghiệp vụ, trạng thái và nguồn để hiểu nguyên nhân.

Sau sửa, đối chiếu tập khóa, giá trị từng payment và tổng 420000 với nguồn đúng mốc. Các sai lệch bù nhau có thể giữ tổng khớp; cần giữ số khóa sai và chênh lệch tuyệt đối phù hợp khi kiểm tra.

Với VND nguyên của bộ bài, không dùng sai số làm tròn tùy ý. Với chỉ tiêu có decimal/float, ngưỡng phải dựa trên hợp đồng và kiểu dữ liệu, không đặt để làm phép so vượt qua.

### 8.3. Kiểm tra ngày và lịch sử dimension

Một restore có thể đưa fact về khóa dimension cũ trong khi dimension hiện hành đã thay đổi. Khóa tồn tại chưa chứng minh đúng hiệu lực tại ngày nghiệp vụ.

Nếu dựng lại bằng một bản tham chiếu hiện tại, kết quả phân loại lịch sử có thể khác bản đã từng công bố. Cần chọn đúng phiên bản/quy tắc cho mục tiêu phục hồi và kiểm tra quan hệ theo thời gian.

### 8.4. Giữ bằng chứng thay đổi dự kiến

Lưu snapshot ID đầu vào, phiên bản code sửa, nguồn tham chiếu, phạm vi và kết quả kiểm tra. Ghi phần thay đổi dự kiến là P1 -900000, phần phải giữ là P4 +70000 so với S1.

Bằng chứng cần đủ để người khác hiểu quyết định mà không phải suy lại từ một tổng tiền. Không cần chép toàn payload nhạy cảm vào log phục hồi.

## 9. Bảng phụ thuộc và báo cáo không tự quay lại

### 9.1. Restore fact không restore mọi đầu ra

Một sản phẩm có thể gồm:

```text
payment_current
→ payment_daily
→ dashboard và cache
→ tệp xuất hoặc consumer khác
```

Đổi `payment_current` không tự bảo đảm `payment_daily` đã được tính lại hoặc dashboard đã bỏ cache lỗi. Một tệp đã xuất cũng không tự được thay thế bằng thao tác restore bảng.

Cần liệt kê các đầu ra đã tiêu thụ phiên bản lỗi và quyết định xây lại, sửa, phát hành phiên bản mới hoặc xử lý theo hợp đồng chia sẻ.

### 9.2. Tính nhất quán một bảng khác tính nhất quán sản phẩm

Mỗi bảng có thể có snapshot hợp lệ riêng nhưng chúng thuộc các phạm vi đầu vào khác nhau. Đối soát cần chọn những snapshot tương thích hoặc một manifest sản phẩm được quản lý.

Có thể tạo một phiên bản công bố gồm:

```text
product_version
snapshot của fact
snapshot/phiên bản của tổng hợp và dimension cần thiết
source_cutoff và code_version
validation_status
published_at và lý do điều chỉnh
```

Consumer phải truy cập tập phiên bản đó hoặc một giao diện thực thi cùng hợp đồng. Chỉ ghi manifest mà dashboard vẫn đọc latest của từng bảng độc lập chưa tạo nhất quán.

### 9.3. Phục hồi không hoàn tác hiệu ứng bên ngoài

Nếu dữ liệu lỗi đã tạo thông báo, đơn xuất hoặc quyết định nghiệp vụ, restore bảng không tự thu hồi hiệu ứng đó. Cần biết consumer nào đã nhận và cách sửa/bù/đính chính được quy trình nghiệp vụ cho phép.

Không tự phát một hành động bù chỉ vì đã sửa số liệu. Phạm vi và quyền thực hiện các hành động bên ngoài cần được xác định cùng chủ sở hữu liên quan.

## 10. Checkpoint và consumer tăng dần sau khôi phục

### 10.1. Trạng thái tiến độ không tự quay theo bảng

Pipeline có thể đã lưu checkpoint rằng nó xử lý đến vị trí nguồn X. Bảng đích được đưa về S1 nhưng checkpoint vẫn ở X; lần chạy sau chỉ đọc dữ liệu sau X và không tự đưa P4 trở lại.

Ngược lại, đặt checkpoint quá xa về trước có thể đọc lại dữ liệu đã có và tạo trùng nếu đường ghi không an toàn. Cần phối hợp trạng thái nguồn, bảng đích và cách replay.

Đừng xóa checkpoint như một bước chung để “bắt đầu lại”. Hành vi khởi động và trạng thái cần cho window, deduplication hoặc join phụ thuộc công cụ/cấu hình.

### 10.2. Restore có thể được consumer xem là thay đổi mới

Một restore hoặc commit sửa có thể tạo những thay đổi mà consumer tăng dần quan sát theo cơ chế đang dùng. Cần kiểm tra engine biểu diễn chúng là thêm/xóa/cập nhật hay loại thao tác nào.

Không mặc định bảng trở về nội dung cũ thì consumer sẽ tự không làm gì, hoặc ngược lại tự hiểu đó là rollback. Có thể cần pause, chọn mốc đọc lại, rebuild đầu ra hoặc cơ chế bù theo hợp đồng.

### 10.3. Bảo vệ tính lặp an toàn

Mỗi payment/sự kiện cần danh tính ổn định; source version cần được áp theo quy tắc. Chạy lại cùng phạm vi sau phục hồi phải giữ bốn payment và tổng 420000 trong bộ chuẩn.

Metadata operation/run hỗ trợ xác minh hiệu ứng, nhưng chỉ có idempotency khi đường ghi hoặc đối soát thực sự dùng nó. Một ID chỉ in trong log không ngăn append hai lần.

## 11. Schema, giao thức bảng và khả năng đọc lịch sử

### 11.1. Lịch sử dữ liệu có thể đi cùng lịch sử schema

Một snapshot cũ có thể dùng schema khác hiện tại. Cần biết engine chọn schema nào khi time travel, cách ánh xạ cột và khả năng đọc kiểu cũ.

Thử những thay đổi liên quan thực tế như thêm/bỏ/đổi tên cột, thay kiểu hoặc đổi cách mã hóa. Không mặc định một truy vấn `SELECT *` trên snapshot cũ có cùng cột và cùng ý nghĩa với hiện hành.

Để tái lập chỉ tiêu, giữ danh sách cột và logic cần thiết theo hợp đồng, cùng phiên bản thư viện/adapter có ảnh hưởng.

### 11.2. Restore dữ liệu không tự hạ giao thức

Một bảng được bật tính năng mới có thể yêu cầu reader/writer tương thích. Đưa nội dung về một snapshot cũ chưa chắc làm cấu hình hoặc giao thức bảng quay lại mức trước đó.

Cần kiểm tra khả năng rollback loại thay đổi đó trên nền tảng thật. Không dùng restore dữ liệu như phương án chắc chắn cho mọi nâng cấp schema, catalog hoặc protocol.

### 11.3. Tham chiếu ngoài bảng phải có phiên bản

Code, tỷ giá, phân loại sản phẩm, định nghĩa ngày và thư viện có thể thay đổi độc lập với snapshot dữ liệu. Đọc đúng snapshot đầu vào nhưng dùng quy tắc mới có thể tạo kết quả khác một cách hợp lệ hoặc ngoài ý muốn.

Nếu cần tái lập, ghi cả các phiên bản liên quan hoặc lưu đầu ra đã công bố đủ theo mục đích. Time travel một bảng không đóng băng toàn bộ môi trường thực thi.

## 12. Mục tiêu phục hồi và thời hạn lịch sử

### 12.1. Làm rõ RPO và RTO theo sản phẩm

**RPO** thường diễn tả mức mất dữ liệu có thể chấp nhận theo mốc phục hồi, thường bằng thời gian trong một phạm vi được xác định. **RTO** là mục tiêu thời gian đưa dịch vụ/đầu ra trở lại điều kiện hoạt động đã thống nhất sau sự cố.

Phải nêu điểm bắt đầu đo, phạm vi dữ liệu và thế nào là hoạt động được chấp nhận. Một bảng truy vấn được nhưng còn sai số tiền có thể chưa đáp ứng điều kiện phục hồi của sản phẩm báo cáo.

Trong tình huống, “quay về S1” không đáp ứng yêu cầu giữ đủ P4 nếu RPO/điều kiện nghiệp vụ không cho mất giao dịch đó. Có thể cần restore rồi replay hoặc sửa chọn lọc để đạt mục tiêu.

### 12.2. Ngân sách thời gian phải bao gồm kiểm tra và công bố

Một kế hoạch minh họa đặt hạn phục hồi 60 phút từ lúc dữ liệu lỗi bắt đầu được phục vụ lúc 08:20:

| Phần công việc | Ngân sách giả định |
|---|---:|
| Phát hiện | 15 phút |
| Xác định phạm vi và quyết định phương án | 10 phút |
| Chuẩn bị/ghi đầu ra sửa | 15 phút |
| Đối soát và kiểm tra phụ thuộc | 10 phút |
| Công bố và kiểm tra người dùng | 5 phút |
| Tổng kế hoạch | 55 phút |

Còn 5 phút so với mục tiêu, nhưng đây là kế hoạch học tập, không phải bằng chứng đã đạt. Phải đo trong diễn tập/tình huống thực tế, tính cả thời gian lấy dữ liệu từ lớp lưu nếu có.

Không cộng các phân vị p95 của từng bước rồi coi tổng đó là p95 chính xác của toàn chuỗi. Đo đầu cuối và dùng số đo thành phần để tìm nút thắt.

### 12.3. Retention cần đủ cho phát hiện muộn

Nếu lỗi chỉ được phát hiện sau 10 ngày mà lịch sử đọc được chỉ giữ 7 ngày, mốc tốt có thể không còn. Cần nguồn/raw/backup hoặc phương án dựng lại khác.

Thời hạn lịch sử phải xét độ trễ phát hiện, thời gian điều tra, thời lượng reader và nhu cầu tái lập. Đồng thời phải phù hợp chính sách vòng đời dữ liệu và chi phí. Mâu thuẫn cần được chủ sở hữu giải quyết, không kéo dài hoặc rút ngắn ngầm trong tác vụ.

## 13. Phối hợp Spark, dbt, điều phối và DataOps

### 13.1. Spark đọc/ghi theo giao thức hỗ trợ

Dùng khả năng chọn snapshot, restore hoặc sửa mà engine/connector/loại bảng thực tế hỗ trợ. Một API đọc tệp trực tiếp chưa chắc hiểu cùng metadata và lịch sử như reader bảng.

Với tác vụ sửa, kiểm tra cardinality, kiểu số, thời gian và phạm vi ghi. Nếu hiện hành thay đổi trong lúc tác vụ đang tính, phải bảo vệ read/write/predicate bằng cơ chế phù hợp hoặc thiết kế lại lịch chạy.

### 13.2. dbt cần phục hồi cả logic lẫn dữ liệu

Trên nền tảng hỗ trợ, dbt có thể tổ chức fact/tổng hợp, kiểm tra và tài liệu. Một lần chạy nhiều mô hình không tự là một transaction nhiều bảng.

Rollback code lỗi giúp ngăn lỗi mới, nhưng không tự sửa dữ liệu đã ghi. Mô hình incremental có thể không đọc lại P1 nếu chỉ chọn thay đổi nguồn mới; cần xác định phạm vi sửa/backfill và chiến lược ghi đích.

Full refresh có thể là phương án trong phạm vi phù hợp, nhưng phải xét lịch sử còn giữ, quyền, chi phí và người dùng đang đọc. Không coi full refresh luôn tái tạo được mọi dữ liệu nếu nguồn đã hết lịch sử hoặc tham chiếu đổi.

### 13.3. Điều phối theo phạm vi phục hồi

Runbook cần biết tác vụ nào dừng, tác vụ nào tiếp tục, bảng/snapshot nào là đầu vào và checkpoint nào được giữ hoặc điều chỉnh. Các job cũ không được chạy code lỗi trở lại chỉ vì lịch tự động chưa được cập nhật.

Đưa kiểm tra và công bố vào đường phục hồi. Nếu tổng hợp lỗi sau fact đã sửa, giữ trạng thái sản phẩm phù hợp, không tự xem toàn chuỗi đã hoàn tất.

### 13.4. DataOps quản lý bằng chứng và học từ sự cố

Lưu phiên bản code, cấu hình, snapshot, nguồn, quyết định phục hồi và kết quả. Sau sửa, thêm ca có khả năng phát hiện nguyên nhân thật, ví dụ kiểm tra P1 không bị nhân hệ số và giữ P4 khi phục hồi.

Không cần chạy lại mọi benchmark lớn cho mọi sửa nhỏ. Chọn kiểm tra theo ảnh hưởng: khóa/giá trị, kỳ, bảng phụ thuộc, retry, quyền hoặc hiệu năng khi chúng liên quan.

## 14. Runbook khôi phục tham khảo

1. Xác nhận sự cố và phạm vi người dùng/đầu ra bị ảnh hưởng.
2. Ghi phiên bản hiện hành, mốc tốt và các commit liên quan; bảo vệ bằng chứng cần giữ.
3. Kiểm soát writer/lịch triển khai có thể tiếp tục tạo lỗi hoặc gây xung đột.
4. Đối soát lịch sử với nguồn, phân biệt thay đổi lỗi và thay đổi hợp lệ.
5. Chọn restore toàn bảng, sửa chọn lọc hoặc dựng lại; ghi tác động dự kiến.
6. Kiểm tra snapshot/dữ liệu/metadata/quyền còn đủ để thực hiện phương án.
7. Tạo và kiểm tra đầu ra trong phạm vi có kiểm soát.
8. Cập nhật các tổng hợp/consumer/checkpoint theo kế hoạch phù hợp.
9. Công bố phiên bản đủ điều kiện và xác minh đường người dùng thực sự truy cập.
10. Theo dõi lần chạy tiếp theo, đối soát lại và lưu kết quả cùng giới hạn còn lại.

Đây là trình tự khái niệm. Chi tiết thao tác phải theo khả năng nền tảng và quyền của tổ chức. Không thực hiện lệnh restore/xóa trên bảng phục vụ chỉ từ một tên snapshot được đoán.

## 15. Bộ tình huống nghiệm thu

| Ca độc lập | Điều cần chứng minh |
|---|---|
| Đọc cùng snapshot hai lần | Tập dữ liệu tái lập trong thời hạn và khả năng được cam kết |
| Timestamp sát commit | Chọn phiên bản đúng quy tắc/múi giờ của engine |
| Commit lỗi rồi có commit hợp lệ | Phương án giữ đủ thay đổi hợp lệ cần thiết |
| Tệp lịch sử đã bị dọn | Phát hiện không đủ khả năng, không báo restore thành công giả |
| Fact đã sửa, tổng hợp chưa sửa | Công bố không trộn phiên bản ngoài hợp đồng |
| Checkpoint ở sau dữ liệu khôi phục | Replay/đối soát đưa đủ dữ liệu trở lại mà không nhân |
| Consumer tăng dần nhận restore | Hành vi thêm/xóa/cập nhật được hiểu và đầu ra đúng |
| Schema/protocol đổi | Đọc/khôi phục theo phạm vi tương thích được xác minh |
| Backfill sau xử lý vòng đời | Không đưa dữ liệu bị loại theo quyết định còn hiệu lực trở lại |
| Quyền lịch sử khác quyền hiện hành | Đọc/ghi/khôi phục chỉ theo phạm vi được phép |
| Khôi phục từ lớp lưu cần chờ | Thời gian đầu cuối và chi phí được đo |

Dùng dữ liệu tổng hợp và tài nguyên kiểm thử có phạm vi rõ. Các thử nghiệm hữu hạn kiểm chứng tích hợp đã thử, không thay thế bảo đảm chính thức của engine/giao thức và không chứng minh mọi lịch lỗi đều được bao phủ.

## 16. Bài tập tự kiểm tra

### Bài 1: Chọn mốc dữ liệu

Sự kiện có event_time ngày 01/05 nhưng chỉ vào bảng ở commit ngày 03/05. Bạn đọc snapshot ngày 02/05 để trả lời “bảng lúc đó có gì”.

Có nên chờ thấy sự kiện không? Nếu muốn báo cáo lịch sử nghiệp vụ đầy đủ sau khi nhận dữ liệu muộn, cần dùng thêm điều kiện và mô hình nào? Vì sao hai câu hỏi khác nhau?

### Bài 2: Tính tác động restore

Dùng S1/S2/S3 của bài. Restore nội dung toàn bảng về S1 cho tổng và số payment bao nhiêu? Kết quả đúng khi giữ P4 và sửa P1 là bao nhiêu?

Chênh S3 so với S1 gồm những phần nào? Vì sao không sửa theo toàn bộ chênh lệch 970000?

### Bài 3: Snapshot còn tên nhưng thiếu tệp

Lịch sử metadata vẫn liệt kê S1, nhưng một tệp S1 tham chiếu đã bị rule storage xóa. Người vận hành kết luận time travel chắc chắn phục hồi được vì còn snapshot ID.

Kết luận thiếu bằng chứng gì? Cần xác định những đường phục hồi và kiểm tra nào thay thế? Vì sao snapshot không tự là backup độc lập?

### Bài 4: Checkpoint không quay theo bảng

Pipeline đã đọc tới nguồn X và ghi P4. Bảng được đưa về S1 không có P4, checkpoint vẫn là X. Lần sau chỉ đọc sau X.

P4 có tự trở lại không? Cần biết đầu vào replay, khóa, source version và trạng thái nào để phục hồi an toàn? Vì sao không xóa checkpoint tùy ý?

### Bài 5: Báo cáo và tác động ngoài bảng

Fact đã sửa đúng tổng 420000, nhưng dashboard cache còn 1320000 và một tệp xuất vẫn chứa dữ liệu lỗi.

Có đủ điều kiện nói sản phẩm đã phục hồi chưa? Cần xử lý những ranh giới nào và ai xác định cách sửa/đính chính bên nhận?

### Bài 6: Time travel và schema

Một bảng đã được bật tính năng giao thức mới. Người thiết kế cho rằng restore dữ liệu về snapshot trước nâng cấp chắc chắn cho engine cũ đọc/ghi lại như trước.

Vì sao chưa đủ cơ sở? Cần kiểm tra khả năng nào của reader/writer, metadata và thao tác rollback thực tế?

## 17. Gợi ý tự đối chiếu

**Bài 1:** Không, nếu snapshot 02/05 chưa chứa commit tiếp nhận đó. Câu hỏi đọc lịch sử bảng khác với lịch sử nghiệp vụ đã đầy đủ sau này. Cần dữ liệu muộn được áp dụng, event_time/ngày nghiệp vụ và lịch sử thuộc tính đúng hiệu lực khi dựng báo cáo. Nếu tái hiện điều đã biết lúc đó, còn cần mốc khả dụng phù hợp.

**Bài 2:** Nội dung S1 có ba payment, tổng 350000. Kết quả mục tiêu có bốn payment, tổng 420000. Chênh 970000 gồm lỗi P1 +900000 và P4 hợp lệ +70000. Loại toàn bộ chênh sẽ mất P4; cần sửa -900000 so với S3 hoặc restore rồi replay đúng phần hợp lệ.

**Bài 3:** Cần dữ liệu và metadata còn khả dụng, quyền/khóa và reader tương thích. Snapshot ID không tạo lại tệp đã mất. Xem raw/nguồn/backup hoặc bản sao có thể dùng, cùng code/tham chiếu đủ để dựng lại và kiểm tra. Các snapshot có thể dùng chung một miền tệp nên không bảo vệ độc lập trước xóa ngoài giao thức.

**Bài 4:** Không tự trở lại từ luồng chỉ đọc sau X. Cần phạm vi nguồn/raw chứa P4, trạng thái commit đích, khóa ổn định, quy tắc phiên bản và cách ghi lặp an toàn. Điều chỉnh checkpoint hoặc rebuild phải theo cơ chế công cụ; xóa tùy ý có thể đọc lại quá nhiều, mất trạng thái hoặc nhân dữ liệu.

**Bài 5:** Chưa đủ cho sản phẩm có dashboard/tệp xuất trong phạm vi phục hồi. Cần làm mới hoặc công bố phiên bản dashboard đúng, kiểm tra người dùng thấy đúng, xác định tệp đã nhận và cách thay thế/đính chính được hợp đồng cho phép. Restore fact không tự thu hồi mọi hiệu ứng bên ngoài; chủ sở hữu nghiệp vụ và bên nhận quyết định hành động phù hợp trong phạm vi được phép.

**Bài 6:** Restore dữ liệu không tự hạ protocol/configuration hoặc hoàn tác mọi schema/catalog change. Cần xác minh khả năng đọc/ghi tính năng mới, cách engine chọn schema lịch sử và thao tác rollback có được hỗ trợ với loại bảng/phiên bản đó không. Chỉ sau bằng chứng tương thích mới đưa engine cũ trở lại đường ghi/đọc đã xác định.

## 18. Ghi nhớ

Time travel đọc một trạng thái lịch sử còn được giữ; khôi phục thay đổi trạng thái hiện hành hoặc xây một phiên bản thay thế. Mốc tốt cuối cùng là căn cứ quan trọng, nhưng có thể chưa chứa những thay đổi hợp lệ cần bảo toàn.

Hãy đối chiếu theo khóa với nguồn, chọn phương án có phạm vi rõ, kiểm tra dữ liệu/metadata/quyền và phục hồi cả đầu ra phụ thuộc. Quản lý checkpoint, lịch sử, vòng đời, công bố và bằng chứng cùng Spark, dbt, điều phối và DataOps để lakehouse có thể phục hồi đúng thay vì chỉ quay về một tổng tiền quen thuộc.