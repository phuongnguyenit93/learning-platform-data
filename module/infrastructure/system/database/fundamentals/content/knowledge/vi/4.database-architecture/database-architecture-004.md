# Cơ sở dữ liệu tập trung và cơ sở dữ liệu phân tán: phạm vi trách nhiệm

Khi một ứng dụng chỉ có một máy chủ cơ sở dữ liệu, phần lớn thao tác đọc và ghi đi tới cùng một nơi. Nhưng nếu dữ liệu được lưu trên nhiều máy hoặc nhiều vùng địa lý, hệ thống phải trả lời thêm những câu hỏi: **bản ghi nằm ở đâu, nơi nào được phép ghi, các bản sao đồng bộ thế nào và điều gì xảy ra nếu các nút không liên lạc được với nhau?**

Đó là khác biệt trọng tâm giữa **kiến trúc cơ sở dữ liệu tập trung** và **kiến trúc cơ sở dữ liệu phân tán**. Bài học không chỉ phân biệt số lượng máy chủ mà còn làm rõ **phạm vi trách nhiệm**: nhiệm vụ nào nằm trong một hệ quản trị cơ sở dữ liệu (DBMS), nhiệm vụ nào cần phối hợp giữa các nút, và nhiệm vụ nào ứng dụng cùng đội vận hành phải chủ động xử lý.

Sau bài học, bạn có thể:

- Mô tả cách lưu, truy cập và quản lý dữ liệu trong kiến trúc tập trung và phân tán.
- Phân biệt **sao chép dữ liệu (replication)** với **phân mảnh/phân vùng dữ liệu (sharding/partitioning)**.
- Xác định phạm vi của giao dịch, tính nhất quán, phân quyền, sao lưu và xử lý sự cố trong mỗi kiến trúc.
- Giải thích những đánh đổi về độ trễ, khả năng mở rộng, tính sẵn sàng và độ phức tạp vận hành.
- Phân tích nhu cầu thực tế để chọn kiến trúc phù hợp thay vì mặc định “nhiều máy là tốt hơn”.

## 1. Bài toán xuyên suốt: dịch vụ đặt hàng ở hai khu vực

Một hệ thống bán hàng hoạt động tại Hà Nội và Thành phố Hồ Chí Minh. Mỗi ngày, khách xem sản phẩm, đặt hàng và theo dõi trạng thái giao hàng. Nhân viên hai khu vực cập nhật tồn kho; bộ phận quản lý cần xem tổng doanh thu toàn quốc.

Giả sử ban đầu mọi dịch vụ kết nối đến một cơ sở dữ liệu quan hệ ở một trung tâm dữ liệu. Khi lượng truy cập tăng, nhóm vận hành dự định mở thêm máy chủ và đặt dữ liệu gần người dùng ở từng khu vực.

Các yêu cầu quan trọng có thể khác nhau:

| Tác vụ | Yêu cầu về dữ liệu | Hệ quả kiến trúc |
|---|---|---|
| Khách xem mô tả sản phẩm | Chấp nhận trễ cập nhật trong một khoảng ngắn có kiểm soát | Có thể dùng cache hoặc bản sao đọc nếu nghiệp vụ cho phép. |
| Khách đặt món hàng cuối cùng | Không được xác nhận hai đơn cùng mua một đơn vị tồn kho | Phải phối hợp kiểm tra và cập nhật trên nguồn ghi có cơ chế đồng thời đúng. |
| Khách vừa đổi địa chỉ giao hàng | Cần nhìn thấy địa chỉ mới ở bước xác nhận tiếp theo | Cần bảo đảm mức nhất quán phù hợp cho luồng *đọc sau ghi*. |
| Quản lý xem doanh thu toàn quốc | Có thể chấp nhận báo cáo tổng hợp trễ vài phút | Có thể gom dữ liệu từ các khu vực vào kho báo cáo theo lô/luồng. |
| Trung tâm dữ liệu gặp sự cố | Hệ thống cần có phương án phục hồi đã được kiểm chứng | Phải xác định khả năng chuyển đổi, sao lưu, khôi phục và giới hạn mất dữ liệu. |

Điểm quyết định không chỉ là nơi máy chủ được đặt mà là **ai chịu trách nhiệm bảo đảm từng yêu cầu** khi dữ liệu đi qua một hay nhiều nơi.

## 2. Cơ sở dữ liệu tập trung: một điểm quản lý dữ liệu chính

### 2.1. Khái niệm và cách vận hành

Trong kiến trúc **tập trung (centralized database)**, dữ liệu được quản lý về mặt logic tại **một hệ cơ sở dữ liệu trung tâm**. Trong dạng đơn giản, một máy chủ DBMS lưu dữ liệu chính, nhận truy vấn và thực hiện giao dịch; nhiều ứng dụng hoặc người dùng có thể truy cập qua mạng.

```mermaid
flowchart TD
    A["Website Hà Nội"] --> S["API / dịch vụ ứng dụng"]
    B["Website TP. Hồ Chí Minh"] --> S
    C["Nhân viên kho"] --> S
    S --> D[("Cơ sở dữ liệu trung tâm")]
    D --> K["Sao lưu / khôi phục"]
```

**Tập trung không có nghĩa mọi người dùng và ứng dụng nằm trên cùng một máy.** Một DBMS có thể phục vụ hàng nghìn kết nối từ các máy khác nhau nhưng vẫn dùng một nguồn dữ liệu chính và một phạm vi điều phối giao dịch tương đối thống nhất.

Cũng cần tách **kiến trúc dữ liệu** khỏi **triển khai hạ tầng**: một hệ cơ sở dữ liệu tập trung có thể được triển khai cùng cơ chế dự phòng, máy chờ thay thế và lưu trữ có khả năng chịu lỗi. Vì vậy, câu nói “tập trung chắc chắn chỉ có một máy và không thể dự phòng” là quá đơn giản. Tuy nhiên, nếu toàn bộ khả năng ghi vẫn phụ thuộc vào một địa điểm hoặc một cụm không có đường phục hồi độc lập, sự cố chung tại đó có thể ảnh hưởng toàn hệ thống.

### 2.2. Phạm vi trách nhiệm trong mô hình tập trung

Khi tất cả dữ liệu liên quan cùng được một DBMS điều phối, nhiều quy tắc có thể được kiểm soát trực tiếp trong **một phạm vi giao dịch**:

- **Lược đồ và ràng buộc:** bảng, khóa chính, khóa ngoại, `UNIQUE`, `CHECK`, quy tắc toàn vẹn.
- **Điều phối thao tác đồng thời:** cơ chế khóa hoặc đa phiên bản (MVCC), tùy hệ quản trị và mức cô lập.
- **Giao dịch:** phối hợp nhiều thay đổi trong cùng DBMS để `COMMIT` hoặc `ROLLBACK`.
- **Truy vấn:** lập kế hoạch `JOIN`, lọc, sắp xếp, tổng hợp và sử dụng chỉ mục.
- **Vận hành:** cấp quyền kỹ thuật, quản lý kết nối, đo tải, sao lưu và khôi phục nguồn dữ liệu chính.

Ví dụ, nếu bảng `orders`, `order_items` và `products` đều nằm trong cùng một cơ sở dữ liệu hỗ trợ giao dịch, ứng dụng có thể thực hiện **trừ tồn kho và tạo đơn trong một giao dịch**. Tuy nhiên, việc gọi API thanh toán ngoài hay gửi email không tự động trở thành một phần của giao dịch DBMS. Phạm vi giao dịch cần được xác định theo đúng những hệ thống tham gia, không phải chỉ dựa vào việc ứng dụng có một nút `Đặt hàng`.

### 2.3. Điểm mạnh và hạn chế

**Điểm mạnh thường gặp:**

- Dễ hình dung nơi dữ liệu chính được lưu và cập nhật.
- Thuận tiện hơn khi thực thi giao dịch nhiều bảng, ràng buộc khóa ngoại và truy vấn kết hợp trên dữ liệu cùng một DBMS.
- Ít phải giải quyết bài toán định tuyến dữ liệu giữa các nút và đồng bộ nhiều bản sao.
- Kiểm soát vận hành có thể đơn giản hơn ở quy mô nhỏ và vừa.

**Hạn chế cần tính toán:**

- Khả năng xử lý của nút/cụm trung tâm vẫn có giới hạn; tăng CPU, RAM hay dung lượng lưu trữ không thể mở rộng vô hạn.
- Người dùng ở xa trung tâm có thể chịu độ trễ mạng lớn hơn.
- Sự cố tại vị trí trung tâm có thể làm gián đoạn truy cập rộng nếu không có phương án dự phòng và phục hồi đáp ứng yêu cầu.
- Việc bảo trì, nâng cấp và phục hồi phải được lên kế hoạch để giảm tác động đến nhiều dịch vụ phụ thuộc.

Kiến trúc tập trung là lựa chọn hợp lý khi dữ liệu liên hệ chặt, giao dịch cần nhất quán cao, quy mô trong khả năng hệ thống và nhóm có thể vận hành ổn định.

## 3. Cơ sở dữ liệu phân tán: nhiều nút cùng quản lý một hệ dữ liệu

### 3.1. Khái niệm và cấu trúc

**Cơ sở dữ liệu phân tán (distributed database)** là một hệ dữ liệu có các phần hoặc các bản sao được lưu trên **nhiều nút** và được tổ chức để ứng dụng có thể truy cập chúng như một hệ thống có quan hệ với nhau. Các nút có thể nằm trong cùng trung tâm dữ liệu, nhiều vùng sẵn sàng hoặc nhiều khu vực địa lý.

```mermaid
flowchart TD
    APP["Dịch vụ đặt hàng / API"] --> G["Lớp định tuyến / điều phối dữ liệu"]
    G --> H["Nút/cụm Hà Nội"]
    G --> M["Nút/cụm TP. Hồ Chí Minh"]
    H <-->|"đồng bộ hoặc phối hợp"| M
    H --> BH["Sao lưu khu vực Hà Nội"]
    M --> BM["Sao lưu khu vực TP. Hồ Chí Minh"]
```

Sơ đồ là **minh họa kiến trúc**, không khẳng định tất cả DBMS phân tán đều có một bộ định tuyến trung tâm hay hai nút trao đổi trực tiếp với nhau. Một số hệ tự quản lý vị trí dữ liệu và chuyển truy vấn tới nút phù hợp; hệ khác yêu cầu ứng dụng chọn điểm kết nối hoặc khóa phân mảnh.

Một số cách dữ liệu được phân bố:

- **Sao chép (replication):** duy trì nhiều bản sao của cùng một phần dữ liệu; có thể để tăng khả năng đọc, dự phòng hoặc phục hồi. Cần cơ chế quyết định nơi ghi và đồng bộ các bản sao.
- **Phân mảnh ngang (horizontal sharding):** chia các bản ghi thành những nhóm khác nhau, ví dụ đơn hàng của nhóm khách A trên shard 1 và nhóm khách B trên shard 2. Mỗi shard giữ một tập con dữ liệu.
- **Kết hợp phân mảnh và sao chép:** mỗi shard có nhiều bản sao để tăng khả năng chịu lỗi. Đây là cấu trúc thường gặp trong hệ thống có quy mô lớn, nhưng yêu cầu định tuyến và điều phối phức tạp hơn.

Không nên hiểu rằng **phân tán = luôn chia mỗi bảng thành nhiều phần**. Một hệ có thể sao chép đầy đủ dữ liệu tới nhiều nút; một hệ khác chỉ phân mảnh những tập dữ liệu lớn. Các lựa chọn này giải quyết những mục tiêu khác nhau và có đánh đổi riêng.

### 3.2. Sao chép không đồng nghĩa mở rộng năng lực ghi

Xem mô hình có **một nút nhận ghi chính (leader/primary)** và hai **bản sao theo sau (followers/replicas)**:

```mermaid
flowchart LR
    W["Lệnh ghi"] --> P[("Primary")]
    P -->|"replication"| R1[("Replica 1")]
    P -->|"replication"| R2[("Replica 2")]
    Q["Yêu cầu đọc"] --> R1
```

Các bản sao có thể nhận truy vấn đọc, giảm tải cho nút chính trong những tình huống phù hợp. Nhưng nếu tất cả lệnh ghi vẫn phải qua `Primary`, **năng lực ghi không tự động tăng theo số bản sao**. Nếu sao chép **bất đồng bộ (asynchronous)**, bản sao có thể chậm hơn nguồn ghi; một truy vấn đọc ngay sau khi ghi có thể tạm thời trả kết quả cũ. Nếu có cơ chế sao chép đồng bộ hoặc xác nhận theo số nút, điều kiện ghi thành công và độ trễ có thể thay đổi; cần kiểm tra đặc tính cụ thể của DBMS.

Sao chép cũng không phải là sao lưu độc lập: thao tác xóa nhầm hoặc cập nhật sai có thể nhanh chóng lan sang các bản sao. **Backup vẫn cần thiết**, cùng với kế hoạch khôi phục đã diễn tập.

### 3.3. Phân mảnh giúp chia dữ liệu và tải, nhưng tăng chi phí phối hợp

Giả sử khóa phân mảnh được chọn là `customer_id`. Một cách phân chia minh họa là:

```text
Shard A: customer_id 1 ... 499999
         customers, orders, order_items của nhóm A

Shard B: customer_id 500000 ... 999999
         customers, orders, order_items của nhóm B
```

Trong triển khai thực tế, người thiết kế có thể dùng băm (hash), khoảng giá trị (range), danh sách vùng hoặc một chiến lược khác; bảng nào được đặt chung và mức tự động điều phối tùy công nghệ. Ví dụ trên giả định dữ liệu đơn hàng có thể **được đặt gần dữ liệu khách hàng** để phần lớn giao dịch một khách xử lý trong cùng shard.

Khi truy vấn đơn của khách `customer_id = 120`, bộ định tuyến chỉ cần tìm shard A. Ngược lại, báo cáo **tổng doanh thu của tất cả khách** có thể phải đọc nhiều shard rồi tổng hợp kết quả. Nếu các khách hàng có lượng truy cập rất không đều, một shard có thể bị quá tải dù các shard khác còn rảnh; đây là bài toán **lệch tải (hot shard/hot key)**.

Việc chọn **khóa phân mảnh** ảnh hưởng mạnh tới hiệu năng và phạm vi giao dịch. Khóa phù hợp với một loại truy vấn chưa chắc phù hợp với mọi truy vấn. Đổi khóa phân mảnh sau khi có nhiều dữ liệu có thể yêu cầu chuyển dữ liệu và cập nhật cách định tuyến; cần chuẩn bị chiến lược di chuyển an toàn.

## 4. “Phạm vi trách nhiệm” thay đổi như thế nào?

Trong kiến trúc tập trung, nhiều quyết định có thể được đưa về một DBMS. Trong kiến trúc phân tán, một số trách nhiệm phải **mở rộng từ phạm vi một nút sang nhiều nút**. Mức độ tự động hóa phụ thuộc vào sản phẩm: có hệ DBMS tích hợp sẵn các cơ chế này, có kiến trúc cần lớp ứng dụng hoặc nền tảng dữ liệu đảm nhiệm một phần.

| Phạm vi | Tập trung | Phân tán | Câu hỏi phải giải quyết thêm khi phân tán |
|---|---|---|---|
| **Vị trí dữ liệu** | Dữ liệu chính nằm trong một hệ trung tâm. | Dữ liệu có thể thuộc nhiều shard hoặc có nhiều bản sao. | Bản ghi thuộc nút nào, metadata định tuyến cập nhật ra sao? |
| **Đọc** | Truy vấn thường xử lý trong cùng một DBMS. | Có thể đọc tại nút gần nhất, bản sao hoặc nhiều shard. | Dữ liệu đọc mới đến đâu, truy vấn nhiều shard được hợp nhất thế nào? |
| **Ghi** | DBMS điều phối ghi trên dữ liệu do nó quản lý. | Phải xác định nơi có quyền ghi và cách các bản sao nhận thay đổi. | Tránh ghi xung đột, ghi trùng hoặc mất cập nhật bằng cơ chế nào? |
| **Giao dịch** | Giao dịch nhiều bảng thường nằm trong một DBMS. | Một giao dịch có thể chạm nhiều shard hoặc dịch vụ. | Có hỗ trợ giao dịch phân tán không, chi phí và giới hạn ra sao? |
| **Tính nhất quán** | Dựa trên quy tắc giao dịch và cô lập của hệ trung tâm. | Còn phải xét thời điểm đồng bộ và thứ tự quan sát giữa các bản sao. | Sau khi ghi, người đọc khác thấy giá trị nào và khi nào? |
| **Sự cố** | Chủ yếu giám sát nút/cụm trung tâm và hạ tầng phụ thuộc. | Có thể hỏng riêng từng nút, mất liên kết, mất quorum hoặc lệch dữ liệu. | Khi nào chuyển vai trò, khi nào tạm ngừng ghi, phục hồi thế nào? |
| **Bảo mật** | Quản lý quyền và bí mật kết nối tới hệ trung tâm. | Quyền, danh tính và truyền thông cần được bảo vệ xuyên nút và vùng. | Có nút hoặc bản sao nào chứa dữ liệu vượt phạm vi được phép? |
| **Sao lưu/khôi phục** | Khôi phục nguồn dữ liệu trung tâm theo điểm đã chọn. | Khôi phục dữ liệu của nhiều nút/shard và metadata phù hợp. | Làm sao tạo và phục hồi trạng thái đủ nhất quán trên toàn hệ? |

### 4.1. Phân biệt trách nhiệm của DBMS, ứng dụng và đội vận hành

| Thành phần | Ví dụ trách nhiệm |
|---|---|
| **DBMS hoặc nền tảng phân tán** | Lưu bản ghi, duy trì chỉ mục/ràng buộc được hỗ trợ, ghi nhật ký, đồng bộ/định tuyến theo chức năng sản phẩm, cung cấp ngữ nghĩa giao dịch và mức nhất quán có tài liệu rõ ràng. |
| **Ứng dụng** | Xác thực người dùng, kiểm tra quyền theo nghiệp vụ, chọn thao tác cần nhất quán, xử lý timeout/thử lại/idempotency, bảo vệ luồng đặt hàng, diễn giải kết quả thành công hoặc không xác định. |
| **Đội thiết kế và vận hành dữ liệu** | Chọn mô hình và khóa phân mảnh, cấu hình replication, giám sát độ trễ và tải, quản lý quyền hạ tầng, thử chuyển đổi sự cố, sao lưu và khôi phục; đặt mục tiêu RTO/RPO. |
| **Chủ nghiệp vụ** | Quyết định thao tác nào được chấp nhận trễ, mức rủi ro mất dữ liệu có thể chấp nhận và ý nghĩa của “đơn hàng thành công”. |

**Không có đường ranh cố định cho mọi DBMS.** Một DBMS phân tán có thể tự thực hiện giao dịch xuyên shard; một hệ sharding tự xây có thể buộc ứng dụng điều phối nhiều lệnh và xử lý lỗi. Vì vậy cần xem tài liệu, kiểm thử lỗi thực tế và ghi rõ cam kết mà từng lớp cung cấp.

## 5. Giao dịch và tính nhất quán: phần dễ phát sinh sai lệch nhất

### 5.1. Giao dịch trong một nút và giao dịch qua nhiều nút

Trong cơ sở dữ liệu quan hệ hỗ trợ ACID, một giao dịch đơn lẻ có thể giữ các thay đổi liên quan cùng thành công hoặc cùng hoàn tác trong phạm vi DBMS điều phối. Ví dụ đơn hàng và cập nhật tồn kho nằm cùng một shard:

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND warehouse_id = :warehouse_id
  AND available >= :quantity;

-- Ứng dụng kiểm tra số dòng cập nhật:
-- 0 dòng: ROLLBACK và báo không đủ hàng.
-- 1 dòng: ghi đơn hàng, dòng đơn hàng rồi COMMIT.

-- INSERT INTO orders (...);
-- INSERT INTO order_items (...);

COMMIT;
```

Đây là **mã SQL minh họa** để mô tả phạm vi một giao dịch; dấu `:parameter` và nhánh kiểm tra do ứng dụng/driver thực hiện. Ứng dụng phải bảo đảm `quantity > 0`, dùng tham số đúng cách và thực hiện `ROLLBACK` khi gặp lỗi. Điều kiện trừ tồn kho cần được DBMS xử lý với ngữ nghĩa đồng thời phù hợp, không dựa vào số lượng đã đọc từ cache trước đó.

Nếu `inventory` đặt ở shard A còn `orders` ở shard B, **hai lệnh `COMMIT` độc lập không tự tạo thành một giao dịch nguyên tử**. Có thể xảy ra việc trừ kho thành công nhưng tạo đơn thất bại. Đây là một sự thay đổi đáng kể về *phạm vi trách nhiệm*: hệ thống phải thiết kế cách phối hợp hoặc chấp nhận và xử lý trạng thái trung gian.

### 5.2. Một số cơ chế phối hợp thường gặp

- **Giao dịch phân tán do DBMS hỗ trợ:** một số hệ cung cấp transaction xuyên nhiều shard hoặc nút. Công nghệ có thể dùng điều phối, giao thức xác nhận nhiều giai đoạn và các thuật toán đồng thuận để duy trì trạng thái cần thiết; chi phí mạng, khả năng chờ và các giới hạn lỗi cần được đánh giá cụ thể.
- **Two-phase commit (2PC):** điều phối viên yêu cầu các thành phần chuẩn bị, sau đó xác nhận `COMMIT` hoặc yêu cầu hoàn tác. 2PC có thể giúp phối hợp cam kết nguyên tử khi các thành phần và cơ chế ghi bền vững hỗ trợ, nhưng **không tự bảo đảm hệ thống luôn sẵn sàng**; lỗi hoặc mất liên lạc có thể khiến thành phần phải chờ quyết định. 2PC cũng không đồng nghĩa với thuật toán đồng thuận.
- **Saga hoặc các bước bù trừ:** chia quy trình thành nhiều giao dịch cục bộ, có các thao tác bù khi bước sau thất bại, ví dụ hoàn lại số lượng đã giữ. Đây là **nhất quán ở cấp quy trình**, không tương đương rollback nguyên tử của một giao dịch ACID; có thể tồn tại trạng thái trung gian và thao tác bù cũng có thể thất bại.
- **Thiết kế theo phạm vi dữ liệu:** sắp xếp dữ liệu thường xuyên phải cập nhật cùng nhau vào cùng shard hoặc cùng ranh giới giao dịch, từ đó giảm số giao dịch phân tán. Cách này hiệu quả nếu phù hợp truy vấn và phân bố tải thực tế.

Trong nhiều hệ thống, **giảm nhu cầu giao dịch xuyên nút bằng thiết kế dữ liệu** thường đơn giản hơn việc phối hợp mọi thao tác từ xa. Tuy vậy, không thể gom tất cả dữ liệu vào một shard nếu điều đó phá vỡ yêu cầu tải và phân vùng.

### 5.3. Tính nhất quán của bản sao và mức cô lập giao dịch là hai khái niệm khác nhau

Hai câu hỏi dễ bị trộn lẫn:

1. **Consistency giữa các bản sao:** sau khi một nút ghi, các nút khác quan sát giá trị mới khi nào? Có thể có cơ chế đọc/ghi mạnh (ví dụ cam kết theo thứ tự toàn cục đối với thao tác được hỗ trợ) hoặc sao chép bất đồng bộ dẫn đến **nhất quán cuối cùng (eventual consistency)** nếu hệ thống tiếp tục hoạt động và các bản cập nhật được truyền thành công.
2. **Isolation giữa các giao dịch:** khi hai giao dịch chạy cùng lúc, một giao dịch được phép nhìn thấy hoặc ảnh hưởng đến các thay đổi của giao dịch kia thế nào? Các mức cô lập như `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE` có định nghĩa và chi tiết triển khai cần xem theo DBMS.

Một bản sao đọc có thể trễ dù giao dịch trên nút chính đã `COMMIT`. Ngược lại, giao dịch chạy với mức cô lập cao không tự động khiến mọi bản sao xa lập tức cập nhật.

Ví dụ luồng **đọc sau ghi (read-your-writes)**: khách đổi địa chỉ giao hàng rồi mở lại màn hình xác nhận. Nếu ứng dụng chuyển truy vấn đọc tới replica đang trễ, màn hình có thể hiện địa chỉ cũ. Giải pháp tùy DBMS gồm đọc lại từ nguồn ghi, dùng cơ chế phiên/token thể hiện phiên bản đã ghi, hoặc chờ replica đạt đến mốc cần thiết. Trách nhiệm thuộc về **cả cơ chế DBMS lẫn cách ứng dụng chọn nguồn đọc**.

### 5.4. CAP: hiểu đúng tình huống mất liên lạc

Trong bối cảnh hệ thống phân tán có **phân hoạch mạng (network partition)**, định lý CAP chỉ ra rằng một hệ thống không thể đồng thời bảo đảm cả:

- **Consistency (C) theo ngữ nghĩa của CAP:** các thao tác quan sát được như thực hiện trên một bản sao duy nhất theo thứ tự phù hợp, thường được mô tả là *linearizability*.
- **Availability (A) theo ngữ nghĩa của CAP:** mọi yêu cầu tới nút còn hoạt động đều nhận được phản hồi hợp lệ, không phải chờ vô hạn.
- **Partition tolerance (P):** hệ thống tiếp tục đối mặt với thực tế liên lạc giữa một số nhóm nút có thể bị gián đoạn.

Khi liên kết giữa các nút bị đứt, một hệ ưu tiên ngăn ghi không nhất quán có thể **từ chối hoặc trì hoãn** một số yêu cầu; hệ ưu tiên phục vụ tiếp có thể cho phép thao tác ở nhiều phía rồi **hòa giải xung đột** sau khi kết nối trở lại. Sự đánh đổi phụ thuộc thao tác, cấu hình, quorum và thiết kế thực tế; không nên gắn nhãn đơn giản rằng một DBMS “luôn CP” hoặc “luôn AP” trong mọi trạng thái.

Đặc biệt, chữ **C trong CAP không phải chữ “Consistency” của ACID**. CAP cũng không thay thế việc đánh giá **độ trễ**, mức cô lập, chi phí mạng hay nguy cơ mất dữ liệu. Hãy hỏi cụ thể “trong sự cố mạng, thao tác đặt hàng sẽ được chấp nhận, từ chối hay phải chờ?” thay vì chỉ hỏi hệ thống “thuộc nhóm CAP nào”.

## 6. Phân tán làm thay đổi cách xử lý sự cố và vận hành

### 6.1. Các sự cố cần phân biệt

| Sự cố | Ảnh hưởng có thể có | Trách nhiệm xử lý |
|---|---|---|
| Một replica đọc bị ngắt | Một số truy vấn đọc thất bại hoặc chuyển sang nút khác. | Cơ chế định tuyến/DBMS và ứng dụng cần biết thời gian chờ, thử lại phù hợp. |
| Nút ghi chính gặp sự cố | Ghi có thể dừng trong lúc xác định nút có quyền ghi mới. | Hệ thống bầu chọn/chuyển vai trò và quy trình vận hành phải ngăn nhiều nút cùng ghi trái quy tắc. |
| Mạng giữa hai khu vực gián đoạn | Các nút có thể còn sống nhưng không liên lạc được. | Chính sách nhất quán, quorum và khả năng phục vụ quyết định thao tác nào được tiếp tục. |
| Một shard bị quá tải | Truy vấn đến nhóm khóa đó chậm dù shard khác còn tài nguyên. | Thiết kế phân mảnh, theo dõi phân bố tải, cân bằng lại dữ liệu hoặc xử lý *hot key*. |
| Có lệnh cập nhật/xóa sai nghiệp vụ | Lỗi có thể được sao chép đến nhiều nút. | Backup độc lập, kiểm soát quyền, nhật ký kiểm toán và quy trình khôi phục. |
| Định tuyến sai vị trí dữ liệu | Đọc không ra kết quả hoặc ghi vào nơi không có thẩm quyền. | Metadata phân mảnh, cơ chế cập nhật định tuyến và kiểm tra ứng dụng. |

**Máy chủ chưa tắt không đồng nghĩa dịch vụ còn hoạt động đúng.** Nút có thể chạy nhưng bị cô lập mạng, không còn giữ vai trò ghi, bị trễ bản sao hoặc không đủ điều kiện để xác nhận giao dịch. Giám sát cần phản ánh **trạng thái nghiệp vụ thực tế** cùng tình trạng kỹ thuật của các nút.

### 6.2. Phải chuẩn bị sao lưu và khôi phục ở cấp toàn hệ

Đội vận hành cần thống nhất với chủ nghiệp vụ:

- **RPO (Recovery Point Objective):** chấp nhận mất dữ liệu tối đa tương đương bao nhiêu thời gian sau sự cố?
- **RTO (Recovery Time Objective):** mục tiêu khôi phục dịch vụ trong bao lâu?
- **Phạm vi khôi phục:** một shard, một bản sao, một khu vực hay toàn bộ dữ liệu cùng metadata định tuyến?
- **Độ nhất quán sau khôi phục:** dữ liệu đơn hàng, dòng đơn hàng, thanh toán và các sự kiện liên quan có còn khớp không?

Nếu sao lưu mỗi shard tại những thời điểm khác nhau, việc ghép các bản sao lưu có thể tạo ra **trạng thái không tương thích giữa các shard** nếu tồn tại giao dịch hoặc tham chiếu liên quan. Một số DBMS cung cấp snapshot nhất quán và phục hồi tới thời điểm xác định; công cụ và giới hạn phải được kiểm tra theo sản phẩm. **Diễn tập khôi phục** mới cho thấy quy trình có đạt RTO/RPO như mong muốn hay không.

### 6.3. Phân quyền, dữ liệu nhạy cảm và ranh giới khu vực

Khi dữ liệu đi qua nhiều khu vực, cần xác định bản sao nào được phép chứa những trường nào. Chẳng hạn, nhân viên kho chỉ nên truy cập thông tin giao hàng phục vụ công việc; ứng dụng báo cáo không cần mặc định có quyền sửa địa chỉ khách hàng. Ngoài phân quyền SQL hoặc quyền của DBMS, ứng dụng vẫn phải kiểm tra người dùng có quyền với từng đơn hàng cụ thể.

Sao chép dữ liệu cũng làm tăng số nơi chứa dữ liệu nhạy cảm. Các yêu cầu về bảo vệ dữ liệu, vị trí lưu trữ và thời hạn lưu giữ phải được đánh giá theo bối cảnh tổ chức và quy định áp dụng. Không nên cho rằng “đặt máy chủ ở khu vực khác” chỉ là quyết định tối ưu tốc độ.

## 7. Chọn kiến trúc dựa trên nhu cầu, không dựa trên số máy

### 7.1. Bảng so sánh định hướng

| Tiêu chí | Tập trung | Phân tán |
|---|---|---|
| **Độ phức tạp ban đầu** | Thường thấp hơn, dễ theo dõi một nguồn dữ liệu chính. | Cao hơn do định tuyến, đồng bộ, vai trò nút và xử lý lỗi mạng. |
| **Giao dịch trên dữ liệu liên quan** | Thuận lợi nếu mọi dữ liệu thuộc cùng phạm vi giao dịch DBMS. | Tùy cách phân dữ liệu và khả năng giao dịch xuyên nút của hệ. |
| **Mở rộng năng lực đọc** | Có thể tối ưu truy vấn, nâng cấp tài nguyên hoặc thêm bản sao đọc. | Có thể mở rộng bằng replica, cache và phân bố truy vấn nếu hệ hỗ trợ. |
| **Mở rộng năng lực ghi** | Thường bị giới hạn bởi khả năng của nguồn ghi hoặc cụm trung tâm. | Có thể phân chia tải ghi theo shard; chi phí phối hợp và mất cân bằng tải là rủi ro. |
| **Độ trễ theo vùng** | Người dùng xa máy chủ có thể mất nhiều thời gian mạng hơn. | Có thể đưa dữ liệu gần người dùng, nhưng ghi/đọc đồng bộ xuyên vùng làm tăng độ trễ. |
| **Khả năng chịu lỗi** | Cần thiết kế dự phòng và khôi phục rõ ràng; một điểm trung tâm có thể là điểm lỗi chung. | Có thể chịu lỗi từng nút hoặc vùng nếu cấu hình đúng; phân hoạch mạng tạo thêm quyết định về nhất quán và tính sẵn sàng. |
| **Quản lý dữ liệu** | Thuận tiện kiểm soát tập trung và sao lưu một hệ chính. | Cần theo dõi trạng thái nhiều shard, bản sao và cơ chế khôi phục nhất quán. |

Không có kết luận phổ quát rằng kiến trúc phân tán an toàn hơn, nhanh hơn hay rẻ hơn. Nhiều máy chủ giúp tăng một số dạng khả năng chịu lỗi, nhưng còn xuất hiện **độ trễ phối hợp**, **rủi ro cấu hình sai** và **chi phí vận hành**. Việc bố trí nhiều nút trong cùng một vùng lỗi cũng không bảo vệ được trước sự cố ảnh hưởng toàn vùng.

### 7.2. Quy trình lựa chọn thực tế

1. **Mô tả quy tắc nghiệp vụ:** thao tác nào bắt buộc đúng ngay, thao tác nào chấp nhận đồng bộ trễ? Ví dụ không bán vượt kho nhưng báo cáo có thể trễ vài phút.
2. **Đo tải hiện tại và dự kiến:** số giao dịch/giây, tỷ lệ đọc/ghi, dung lượng, tốc độ tăng trưởng, truy vấn thường gặp và độ trễ theo vùng.
3. **Xác định ranh giới giao dịch:** đối tượng nào thường phải cập nhật cùng nhau? Có thể giữ chúng trong một phạm vi ghi nhất quán không?
4. **Làm rõ mục tiêu vận hành:** RTO, RPO, quyền truy cập, khu vực lưu trữ, ngân sách, kỹ năng đội ngũ và chi phí quản lý sự cố.
5. **Chọn giải pháp đơn giản đáp ứng mục tiêu:** trước khi phân mảnh, cân nhắc chỉ mục, tối ưu SQL, connection pooling, cache phù hợp, nâng cấp tài nguyên và bản sao đọc nếu đúng yêu cầu.
6. **Kiểm thử các tình huống lỗi:** mất kết nối, replica trễ, ghi lặp, failover, khôi phục snapshot và truy vấn xuyên shard; đo cả tính đúng đắn lẫn độ trễ.

### 7.3. Ví dụ ba phương án cho hệ thống bán hàng

**Phương án A — Một DBMS trung tâm có sao lưu và dự phòng.** Phù hợp khi tải còn trong giới hạn, phần lớn giao dịch liên quan dữ liệu chung và yêu cầu đọc/ghi đủ nhanh ở cả hai khu vực. Cần đo độ trễ liên vùng và kiểm tra kế hoạch phục hồi trung tâm.

**Phương án B — Nguồn ghi trung tâm cùng các bản sao đọc.** Có thể phù hợp khi lượng đọc tăng mạnh; đọc danh mục sản phẩm hoặc báo cáo trên replica có thể giảm tải. Ứng dụng cần chọn nguồn đọc đúng với yêu cầu độ mới của dữ liệu, đặc biệt sau khi cập nhật.

**Phương án C — Dữ liệu đặt hàng được phân mảnh theo nhóm khách hoặc vùng, có bản sao dự phòng.** Có thể phù hợp khi quy mô ghi và độ trễ buộc phải chia tải. Phải xử lý khách chuyển vùng, báo cáo toàn quốc, tồn kho dùng chung và giao dịch liên shard. Nên ưu tiên ranh giới phân mảnh giúp phần lớn đơn hàng được xử lý cục bộ.

Đây là **các phương án kiến trúc để đánh giá**, không phải lộ trình bắt buộc “A → B → C” cho mọi doanh nghiệp. Lựa chọn thực tế phải căn cứ vào số liệu và các ràng buộc kinh doanh.

## 8. Bài tập tình huống và tự kiểm tra

**Tình huống 1 — Đọc dữ liệu cũ sau cập nhật.** Khách vừa sửa địa chỉ giao hàng, API trả thành công, nhưng trang xác nhận vẫn hiện địa chỉ cũ vì đọc từ replica. Lỗi có chắc do giao dịch ghi thất bại?

**Gợi ý:** không. Replica có thể đang trễ. Cần đối chiếu kết quả ghi trên nguồn có thẩm quyền và yêu cầu *read-your-writes*. Ứng dụng có thể định tuyến đọc về nút ghi hoặc chờ bản sao đạt phiên bản đã ghi, tùy DBMS.

**Tình huống 2 — Ghi qua hai shard.** Đơn hàng nằm ở shard A, bản ghi tồn kho nằm ở shard B. Ứng dụng thực hiện `COMMIT` trên A rồi `COMMIT` trên B. Nếu B thất bại, liệu một `ROLLBACK` trên A sau đó sẽ chắc chắn xóa mọi thay đổi đã `COMMIT`?

**Gợi ý:** không. `COMMIT` đã hoàn tất trên A không tự bị hoàn tác bởi rollback của giao dịch khác. Cần giao dịch phân tán được hỗ trợ hoặc thiết kế quy trình bù trừ và xử lý trạng thái trung gian một cách có kiểm soát.

**Tình huống 3 — Mạng chia cắt.** Hai khu vực không liên lạc được. Nút ở cả hai khu vực vẫn chạy. Có thể để cả hai tự nhận mọi lệnh ghi lên cùng một bản ghi mà không có rủi ro xung đột không?

**Gợi ý:** không. Cần quy định nơi có quyền ghi, quorum hoặc cơ chế giải quyết xung đột theo tính năng hệ thống. Nếu ưu tiên tính nhất quán mạnh, một số yêu cầu có thể bị từ chối hoặc chờ cho đến khi đủ điều kiện xác nhận.

**Tình huống 4 — Chọn khóa phân mảnh.** Một nền tảng có vài khách hàng doanh nghiệp chiếm phần lớn số giao dịch. Nếu chia shard theo `customer_id`, có rủi ro gì?

**Gợi ý:** khách hàng lớn có thể tạo *hot shard*; dữ liệu và tải không phân bố đều. Cần đo tải theo khóa, cân nhắc khả năng chia nhỏ miền dữ liệu của khách hàng lớn hoặc chọn cách phân mảnh khác, đồng thời đánh giá ảnh hưởng tới giao dịch.

**Tình huống 5 — Sao chép và sao lưu.** Hệ thống có ba bản sao, nhưng một lệnh xóa sai đã được đồng bộ tới cả ba. Vì sao không thể coi ba bản sao là ba bản backup độc lập?

**Gợi ý:** replication thường truyền cả thao tác hợp lệ về mặt kỹ thuật nhưng sai nghiệp vụ. Cần backup độc lập, chính sách lưu giữ phiên bản, quyền phù hợp và kiểm chứng khả năng phục hồi về thời điểm trước khi xóa.

**Tình huống 6 — Định nghĩa phạm vi trách nhiệm.** Một nhóm cho rằng “DBMS phân tán sẽ tự giải quyết mọi lỗi thử lại”. Sau timeout của lệnh tạo đơn, ứng dụng không biết giao dịch đã thành công hay chưa. Có thể gửi lại yêu cầu tạo đơn như một thao tác mới mà không kiểm tra gì không?

**Gợi ý:** không. Timeout có thể để lại kết quả **không xác định từ góc nhìn ứng dụng**. Cần dùng mã yêu cầu duy nhất, ràng buộc chống trùng, truy vấn trạng thái hoặc cơ chế idempotency; kiểm tra khả năng DBMS cung cấp trước khi chọn chiến lược thử lại.

## Tổng kết

Ở **cơ sở dữ liệu tập trung**, một hệ DBMS trung tâm thường có thể điều phối các bảng, truy vấn và giao dịch trong phạm vi thống nhất. Ở **cơ sở dữ liệu phân tán**, dữ liệu và trách nhiệm xử lý được chia ra nhiều nút: phải định tuyến bản ghi, sao chép hoặc phân mảnh dữ liệu, phối hợp giao dịch, xác định mức nhất quán, quản lý sự cố mạng và khôi phục hệ thống.

Chuyển từ tập trung sang phân tán là **thay đổi phạm vi bảo đảm của hệ thống**, không chỉ thêm máy chủ. Hãy xác định trước **nguồn dữ liệu nào có thẩm quyền, thao tác nào cần đúng ngay, giao dịch đi qua những nút nào, ứng dụng xử lý kết quả không chắc chắn thế nào và ai chịu trách nhiệm vận hành khi xảy ra sự cố**. Những câu hỏi đó nối kiến trúc cơ sở dữ liệu với các kiến thức nền về mô hình quan hệ/phi quan hệ, khóa và ràng buộc toàn vẹn, SQL, giao dịch, truy cập đồng thời, chỉ mục và quản lý dữ liệu lâu dài.
