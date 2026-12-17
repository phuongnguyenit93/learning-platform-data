# Sử dụng dữ liệu tổng hợp hoặc đã che thông tin nhạy cảm

Một bộ dữ liệu kiểm thử tốt phải giúp phát hiện lỗi pipeline và có thể được sử dụng đúng trong môi trường phát triển. Sao chép dữ liệu thật sang môi trường thử có thể mang theo thông tin không cần thiết; còn thay mọi giá trị bằng dấu sao có thể làm mất quan hệ khóa và các tình huống cần kiểm tra.

Bài học hướng dẫn lựa chọn giữa dữ liệu tự tạo, dữ liệu sinh theo mô hình và dữ liệu đã biến đổi để che thông tin. Trọng tâm là kiểm thử pipeline kho dữ liệu, lakehouse và luồng DataOps: giữ những thuộc tính cần cho phép thử, giảm thông tin không cần thiết và xác minh cả đầu vào thử lẫn kết quả.

Trong bài, **dữ liệu tổng hợp** được hiểu là **synthetic data**, tức dữ liệu được tạo ra. Nó khác với **dữ liệu gộp** — aggregate data — như bảng tổng doanh số theo tháng.

Các fixture bên dưới hoàn toàn tự tạo cho mục đích học tập, không lấy từ dữ liệu vận hành. SQL dùng PostgreSQL 16 và chưa được thực thi.

Sau bài học, bạn có thể:

- Chọn loại dữ liệu thử theo mục tiêu và giới hạn sử dụng.
- Phân biệt che hiển thị, thay định danh và giảm khả năng nhận diện.
- Giữ đúng khóa, quan hệ, phân bố cần thiết và ca lỗi có chủ đích.
- Tạo fixture có phiên bản, có expected độc lập và có thể tái hiện.
- Kiểm tra dấu vết thông tin nhạy cảm trong dữ liệu, log và artifact thử.

## 1. Bắt đầu từ điều cần kiểm chứng

Một unit test tính thành tiền thường không cần tên, email, địa chỉ hoặc giao dịch của người thật. Nó cần số lượng, đơn giá, quy tắc tiền tệ và các giá trị biên.

Một integration test đọc file có thể cần định dạng, schema, mã hóa và cấu trúc dữ liệu lồng nhau. Một phép đo hiệu năng có thể cần số dòng, độ dài chuỗi, độ lệch khóa và phân bố kích thước nhóm. Những nhu cầu đó không đồng nghĩa cần bản sao đầy đủ production.

| Mục tiêu kiểm thử | Thuộc tính cần giữ | Thông tin thường không cần |
|---|---|---|
| Công thức nghiệp vụ | Các toán hạng và expected | Danh tính khách thật |
| Phép nối fact-dimension | Quan hệ khóa, số lần xuất hiện, NULL | Mã nguồn có thể truy về khách |
| Chuyển kiểu/đọc file | Kiểu, định dạng, ký tự và cấu trúc | Nội dung tài liệu thật |
| Xử lý late data | Event time, received time, thứ tự và trạng thái | Ngày giao dịch thật nếu không cần |
| Incremental/retry | Định danh ổn định, phiên bản và chuỗi thay đổi | Định danh production |
| Hiệu năng | Quy mô, phân bố, skew, độ dài và kích thước file | Các cá nhân hoặc doanh nghiệp cụ thể |
| Tái hiện một lỗi | Cấu trúc tối thiểu gây lỗi | Toàn bộ bản ghi nguồn không liên quan |

Viết mục đích thành một câu kiểm chứng được:

> Bộ fixture kiểm tra việc đơn có email khách NULL vẫn được tổng hợp, trong khi đơn tham chiếu khách không tồn tại phải đi đường cách ly.

Câu đó giúp chọn những cột cần thiết và biết trường hợp nào không được mất khi tạo hoặc che dữ liệu.

### 1.1. Hai tiêu chí độc lập

Một bộ dữ liệu thử cần được đánh giá theo hai trục:

1. **Tính hữu ích cho phép thử:** có kích hoạt đúng hành vi, giữ đủ quan hệ và cho phép assert kết quả không?
2. **Điều kiện sử dụng dữ liệu:** có phù hợp với nguồn gốc, người truy cập, nơi lưu và phạm vi chia sẻ không?

Dữ liệu rất giống production chưa chắc đủ an toàn để đưa vào CI. Dữ liệu không có thông tin thật cũng có thể quá đơn giản để bắt lỗi.

NIST SP 800-188 nhấn mạnh việc xác định mục tiêu sử dụng và rủi ro khi giảm khả năng nhận diện; chỉ che một số trường không tự chứng minh đã đạt mục tiêu đó. [NIST SP 800-188](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-188.pdf).

## 2. Phân biệt các cách tạo dữ liệu thử

| Cách làm | Bản chất | Điểm cần chú ý |
|---|---|---|
| Fixture viết tay | Tạo một số bản ghi theo hợp đồng | Rất rõ expected; dễ thiếu phân bố và ca chưa nghĩ tới |
| Generator theo quy tắc | Tạo dữ liệu từ schema, miền và quan hệ đã định | Cần kiểm tra chính generator và tái hiện được |
| Synthetic theo mô hình thống kê | Học một số đặc tính từ dữ liệu nguồn rồi sinh mới | Không tự bảo đảm giữ mọi đặc tính hoặc không tiết lộ thông tin |
| Dữ liệu nguồn được che/thay giá trị | Biến đổi một tập bản ghi có thật | Có thể còn liên hệ với nguồn và các dấu hiệu nhận diện |
| Dữ liệu gộp | Chỉ giữ thống kê theo nhóm | Có thể đủ cho một số mục tiêu, nhưng không thử được mọi hành vi cấp dòng |

Lấy ngẫu nhiên 1% bản ghi thật không làm chúng trở thành synthetic. Đổi tên hoặc email nhưng giữ mỗi giao dịch thật với khóa liên kết ổn định cũng không phải tạo hoàn toàn một quần thể mới.

ONS lưu ý synthetic data không giữ được mọi đặc tính của dữ liệu gốc; mức phù hợp phụ thuộc cách tạo và mục đích dùng. Vì vậy không nên dùng một bộ synthetic duy nhất để kết luận mọi loại kiểm thử đều đã được bao phủ. [ONS — Synthetic data policy](https://www.ons.gov.uk/aboutus/transparencyandgovernance/datastrategy/datapolicies/syntheticdatapolicy).

### 2.1. Che hiển thị khác thay dữ liệu thực

Che hiển thị có thể làm màn hình hiện a***@... trong khi giá trị gốc vẫn ở bảng, bản sao hoặc log. Người có quyền đọc đường khác có thể vẫn lấy được dữ liệu gốc.

Che dữ liệu để cung cấp cho môi trường thử cần xác định artifact nào thật sự được chuyển: bảng xuất, file, bản sao, cache hoặc kết quả truy vấn. Không đánh giá chỉ qua ảnh chụp giao diện.

Mã hóa cũng có mục tiêu riêng: người có khóa có thể khôi phục nội dung. Nó bảo vệ một số đường truy cập nhưng không tự tạo ra một fixture không liên quan người thật.

### 2.2. Thay định danh không loại hết khả năng liên kết

Đổi customer_id thành một token giúp giảm việc nhìn trực tiếp mã gốc, nhưng lịch sử giao dịch vẫn có thể thuộc cùng một người thật. Nếu còn bảng ánh xạ hoặc có thể suy ra liên hệ, phải quản lý điều kiện sử dụng tương ứng.

Các thuộc tính không phải tên cũng có thể giúp nhận diện khi kết hợp: ngày chính xác, địa điểm chi tiết, tuyến di chuyển, số tiền hiếm hoặc chuỗi hoạt động đặc biệt. Chỉ xóa tên và số điện thoại chưa xử lý hết phần này.

“Đã che” là mô tả một thao tác, không phải bằng chứng một bộ dữ liệu đã vô danh trong mọi bối cảnh. Kết luận cần xét dữ liệu còn lại, người có thể truy cập và thông tin có thể nối từ bên ngoài.

### 2.3. Chọn mức độ gần dữ liệu thật theo nhu cầu

Một cách lựa chọn thực tế:

- Dùng fixture tự tạo nhỏ cho logic và expected chính xác.
- Dùng generator có ràng buộc cho nhiều tổ hợp và kiểm thử quy mô.
- Dùng đặc tả phân bố đã được phép sử dụng nếu cần mô phỏng skew hoặc cardinality.
- Khi cần tái hiện lỗi từ một bản ghi nguồn, cố rút thành ca synthetic tối thiểu giữ cơ chế gây lỗi.
- Nếu vẫn cần dữ liệu dẫn xuất từ nguồn thật, sử dụng quy trình được tổ chức cho phép và đánh giá phần thông tin còn lại trước khi mở rộng nơi dùng.

Đây là các lựa chọn thiết kế kiểm thử. Không cần đưa dữ liệu thật vào một công cụ sinh chỉ để tạo một bộ nhỏ mà có thể mô tả trực tiếp từ hợp đồng.

## 3. Xác định thông tin cần xử lý trên toàn luồng

### 3.1. Không chỉ khảo sát các cột có tên rõ ràng

| Nơi có thể chứa thông tin | Ví dụ |
|---|---|
| Cột định danh trực tiếp | Tên, email, số điện thoại, địa chỉ |
| Khóa nội bộ | customer_id, account_id, device_id có thể nối về nguồn |
| Thuộc tính kết hợp | Ngày chính xác, vùng nhỏ, tuổi, giao dịch hiếm |
| Nội dung tự do | Ghi chú hỗ trợ, mô tả, comment |
| Dữ liệu lồng nhau | JSON, map, array, header, metadata |
| Vị trí tài nguyên | Tên tệp, path, URL, query string |
| Trường kỹ thuật | IP, cookie, token phiên, định danh thiết bị |
| Bí mật vận hành | API key, mật khẩu, credential hoặc khóa ký |
| Thông tin kinh doanh | Giá riêng, điều khoản hợp đồng, mã đối tác |

Không sao chép credential thật vào fixture rồi chỉ thay tên người dùng. Dữ liệu thử cần giá trị giả và cấu hình môi trường thử phù hợp.

Một cột mới hoặc trường JSON mới có thể làm biến đổi cũ bỏ sót thông tin. Cần phát hiện schema drift trong quy trình tạo bộ dữ liệu thử, không mặc định danh sách cột của lần trước còn đầy đủ.

### 3.2. Chọn cột theo danh sách cần dùng

Thay vì sao chép mọi cột rồi cố xóa một số cột nhạy cảm, có thể xây projection rõ gồm các trường cần cho phép thử. Cách này giúp cột nguồn mới không tự đi vào artifact thử.

Projection vẫn cần xét nội dung của các trường đã chọn. Một payload JSON “cần cho reader” có thể chứa nhiều trường con không cần thiết; một URL có thể chứa email trong query string.

Đối với dữ liệu không cấu trúc, thường hữu ích hơn khi tạo văn bản giả có đúng đặc điểm kỹ thuật cần thử — Unicode, xuống dòng, dấu phân cách, độ dài — thay vì cố giữ nguyên một ghi chú thật.

### 3.3. Lập bảng quyết định cho từng trường

Một đặc tả biến đổi có thể gồm:

~~~text
field_path
mục đích giữ trường
có cần giá trị chính xác không
phương pháp: bỏ, thay, gộp, sinh hoặc giữ có điều kiện
ràng buộc kiểu và miền
quan hệ khóa hoặc quan hệ thời gian phải giữ
cách xử lý NULL
phạm vi token/mapping nếu có
kiểm tra hữu ích sau biến đổi
kiểm tra thông tin còn lại
~~~

Tài liệu này giúp tránh trường hợp nhóm che định danh một cách độc lập ở từng bảng và vô tình phá phép nối, hoặc che sạch NULL làm mất ca kiểm thử quan trọng.

## 4. Một fixture hoàn toàn tự tạo có expected rõ

### 4.1. Mục đích và hợp đồng

Fixture kiểm tra pipeline tạo tổng giá trị đơn paid sau khi nhận diện bản phát lại và phân loại lỗi. Nó không mô phỏng đầy đủ một hệ thống thương mại.

Quy định:

1. Mỗi event_id là một sự kiện đơn bất biến; các bản phát lại giống hệt chỉ được tính một lần.
2. customer_id phải có trong bảng khách thử.
3. Email khách là tùy chọn; email NULL không làm đơn bị loại.
4. status là paid hoặc cancelled; cancelled hợp lệ nhưng không góp vào tổng paid.
5. quantity là số nguyên dương; unit_price_minor và amount_minor bắt buộc, không âm.
6. amount_minor = quantity × unit_price_minor, không có thuế hoặc giảm giá trong ví dụ.
7. USD và EUR được tổng hợp riêng. Số tiền dùng cent.
8. Pipeline phải giữ khóa và lý do của bản ghi bị cách ly.
9. row_no là định danh lần giao, không tham gia nhận diện sự kiện nghiệp vụ.

Bộ dữ liệu không có tên, số điện thoại, địa chỉ hoặc credential thật. Các mã đều có tiền tố SYN để dễ nhận diện là fixture.

### 4.2. Khách hàng thử

| customer_id | label | email | region |
|---|---|---|---|
| SYN_C001 | SYN_PERSON_A | a@example.invalid | R1 |
| SYN_C002 | SYN_PERSON_B | NULL | R2 |
| SYN_C003 | SYN_PERSON_C | c@example.invalid | R1 |

IANA liệt kê invalid là tên miền special-use và chỉ định áp dụng cả các tên miền con. Ví dụ dùng example.invalid để tránh điền một địa chỉ thuộc hộp thư thật. [IANA — Special-Use Domain Names](https://www.iana.org/assignments/special-use-domain-names).

Tên miền thử không thay cơ chế chặn gửi ngoài môi trường thử. Nếu pipeline có gửi email hoặc gọi webhook, dùng adapter thử hoặc cấu hình ngăn side effect ngoài phạm vi test.

### 4.3. Các lần giao đơn hàng

Mọi bản ghi có event_time trong ngày 2024-01-10 UTC. NULL là SQL NULL, không phải chuỗi ký tự.

| row_no | event_id | order_id | customer_id | status | quantity | unit_price_minor | amount_minor | currency |
|---:|---|---|---|---|---:|---:|---:|---|
| 1 | SYN_E1 | SYN_O1 | SYN_C001 | paid | 2 | 1500 | 3000 | USD |
| 2 | SYN_E1 | SYN_O1 | SYN_C001 | paid | 2 | 1500 | 3000 | USD |
| 3 | SYN_E2 | SYN_O2 | SYN_C002 | paid | 1 | 2500 | 2500 | USD |
| 4 | SYN_E3 | SYN_O3 | SYN_C003 | cancelled | 1 | 900 | 900 | USD |
| 5 | SYN_E4 | SYN_O4 | SYN_C999 | paid | 1 | 1000 | 1000 | USD |
| 6 | SYN_E5 | SYN_O5 | SYN_C001 | paid | 1 | NULL | NULL | USD |
| 7 | SYN_E6 | SYN_O6 | SYN_C003 | paid | 3 | 500 | 1500 | EUR |

Các bất thường được tạo có chủ đích:

- Dòng 2 phát lại cùng sự kiện SYN_E1.
- SYN_C999 không có trong bảng khách, để thử nhánh lỗi tham chiếu.
- SYN_E5 thiếu đơn giá và số tiền.
- Email NULL của SYN_C002 là ca hợp lệ cần giữ.

Đây là fixture âm tính có chú thích, không phải một tập cần “làm sạch” trước khi test pipeline.

### 4.4. Expected độc lập

Đơn được tổng hợp là SYN_E1, SYN_E2 và SYN_E6:

| currency | paid_order_count | paid_amount_minor |
|---|---:|---:|
| EUR | 1 | 1500 |
| USD | 2 | 5500 |

~~~text
USD = 2 × 1500 + 1 × 2500 = 5500 cent
EUR = 3 × 500 = 1500 cent
~~~

Tập lỗi:

| event_id | Điều cần chứng minh |
|---|---|
| SYN_E4 | Không được dùng vì customer_reference không khớp |
| SYN_E5 | Không được dùng; lưu lỗi unit_price_required và amount_required |

SYN_E3 bị loại khỏi tổng paid theo nghiệp vụ, không bị gọi là dữ liệu sai. Một bản SYN_E1 được tính, một lần giao phát lại không làm tăng tổng.

Đối soát cấp lần giao:

~~~text
7 lần giao
= 1 bản phát lại
+ 2 sự kiện cách ly
+ 1 sự kiện cancelled hợp lệ
+ 3 sự kiện paid được tổng hợp
~~~

Hai vi phạm của SYN_E5 không làm số sự kiện cách ly thành ba. Nếu có thêm quy tắc chưa đánh giá vì thiếu toán hạng, giữ trạng thái riêng, không tính là PASS.

### 4.5. SQL dựng fixture trong phiên thử

~~~sql
CREATE TEMP TABLE synthetic_customers (
    customer_id text PRIMARY KEY,
    label text NOT NULL,
    email text,
    region text NOT NULL
);

INSERT INTO synthetic_customers VALUES
    ('SYN_C001', 'SYN_PERSON_A', 'a@example.invalid', 'R1'),
    ('SYN_C002', 'SYN_PERSON_B', NULL,                'R2'),
    ('SYN_C003', 'SYN_PERSON_C', 'c@example.invalid', 'R1');

CREATE TEMP TABLE synthetic_orders (
    row_no integer PRIMARY KEY,
    event_id text,
    order_id text,
    customer_id text,
    event_time timestamptz,
    status text,
    quantity bigint,
    unit_price_minor bigint,
    amount_minor bigint,
    currency text
);

INSERT INTO synthetic_orders VALUES
    (1, 'SYN_E1', 'SYN_O1', 'SYN_C001',
     TIMESTAMPTZ '2024-01-10 10:00:00+00',
     'paid', 2, 1500, 3000, 'USD'),
    (2, 'SYN_E1', 'SYN_O1', 'SYN_C001',
     TIMESTAMPTZ '2024-01-10 10:00:00+00',
     'paid', 2, 1500, 3000, 'USD'),
    (3, 'SYN_E2', 'SYN_O2', 'SYN_C002',
     TIMESTAMPTZ '2024-01-10 11:00:00+00',
     'paid', 1, 2500, 2500, 'USD'),
    (4, 'SYN_E3', 'SYN_O3', 'SYN_C003',
     TIMESTAMPTZ '2024-01-10 12:00:00+00',
     'cancelled', 1, 900, 900, 'USD'),
    (5, 'SYN_E4', 'SYN_O4', 'SYN_C999',
     TIMESTAMPTZ '2024-01-10 13:00:00+00',
     'paid', 1, 1000, 1000, 'USD'),
    (6, 'SYN_E5', 'SYN_O5', 'SYN_C001',
     TIMESTAMPTZ '2024-01-10 14:00:00+00',
     'paid', 1, NULL, NULL, 'USD'),
    (7, 'SYN_E6', 'SYN_O6', 'SYN_C003',
     TIMESTAMPTZ '2024-01-10 15:00:00+00',
     'paid', 3, 500, 1500, 'EUR');
~~~

Bảng ứng viên cố ý không có UNIQUE trên event_id hoặc FOREIGN KEY tới khách để các ca lỗi tồn tại được. Ràng buộc row_no chỉ phân biệt các lần giao.

Đoạn này tạo dữ liệu thử, chưa phải test của sản phẩm. Test harness cần gọi model hoặc module pipeline thật với fixture rồi so expected, không chỉ chạy một truy vấn “đúng” viết riêng trong test.

Ví dụ một oracle tham khảo cho phần hợp lệ:

~~~sql
WITH unique_payloads AS (
    SELECT DISTINCT
        event_id, order_id, customer_id, event_time,
        status, quantity, unit_price_minor,
        amount_minor, currency
    FROM synthetic_orders
),
eligible AS (
    SELECT o.*
    FROM unique_payloads AS o
    WHERE o.status = 'paid'
      AND o.event_id IS NOT NULL
      AND o.order_id IS NOT NULL
      AND o.event_time IS NOT NULL
      AND o.quantity > 0
      AND o.unit_price_minor >= 0
      AND o.amount_minor >= 0
      AND o.currency IN ('USD', 'EUR')
      AND o.amount_minor::numeric
          = o.quantity::numeric * o.unit_price_minor
      AND EXISTS (
          SELECT 1
          FROM synthetic_customers AS c
          WHERE c.customer_id = o.customer_id
      )
)
SELECT
    currency,
    COUNT(*) AS paid_order_count,
    SUM(amount_minor) AS paid_amount_minor
FROM eligible
GROUP BY currency;
~~~

Query minh họa chỉ dùng giả định phát lại giống hệt trong fixture. Nó không xử lý xung đột cùng event_id khác payload và không tự lưu bằng chứng lỗi. Các phần đó cần assertion và ca riêng trong pipeline thực tế.

## 5. Sinh dữ liệu theo quy tắc mà vẫn giữ hợp đồng

### 5.1. Sinh quan hệ, không sinh từng cột độc lập

Một thứ tự sinh hợp lý:

~~~text
1. Tạo tập khóa khách hợp lệ.
2. Tạo đơn tham chiếu vào tập khóa đó.
3. Chọn trạng thái, đồng tiền và thời điểm theo kịch bản.
4. Sinh quantity và unit_price theo miền.
5. Tính amount theo công thức hợp đồng.
6. Tạo bản phát lại hoặc phiên bản thay đổi khi kịch bản yêu cầu.
7. Chèn các ca lỗi có định danh và expected riêng.
~~~

Nếu customer_id ở hai bảng đều được sinh ngẫu nhiên độc lập, phần lớn quan hệ có thể không khớp. Nếu amount, quantity và unit_price được sinh độc lập, bộ dữ liệu “hợp lệ” có thể sai công thức ở mọi dòng.

Không cần giữ mọi quan hệ có trong production. Giữ những quan hệ cần cho phép thử và mô tả rõ những quan hệ cố ý không mô phỏng.

### 5.2. Hai nhóm dữ liệu phục vụ hai mục tiêu

**Fixture xác định cho logic:** ít dòng, có expected chính xác, gồm ca NULL, trùng, khóa không khớp, biên ngày và trạng thái bị loại. Nó cần ổn định để chẩn đoán thay đổi hành vi.

**Tập quy mô cho hiệu năng và khả năng chịu tải:** nhiều dòng, thể hiện cardinality, skew, độ dài chuỗi và phân bố kích thước nhóm. Nó có thể dùng bất biến và thống kê kỳ vọng thay vì liệt kê mọi dòng bằng tay.

Không thay fixture logic bằng một triệu bản ghi ngẫu nhiên rồi trông chờ mọi ca hiếm tự xuất hiện. Một xác suất lỗi 0,1% không bảo đảm đúng ca cần kiểm tra có mặt trong một lần sinh nhỏ.

### 5.3. Điều khiển skew và phân bố có chủ đích

Một kịch bản hiệu năng tự tạo có thể quy định:

~~~text
1000 đơn, 101 khách:
    Khách SYN_C001 có 900 đơn.
    100 khách còn lại có mỗi người 1 đơn.

Tất cả khóa tham chiếu hợp lệ.
Phân bố này được đặt để tạo skew, không suy từ dữ liệu khách thật.
~~~

Kịch bản đó giúp thử một khóa nóng trong join hoặc tổng hợp. Một generator phân đều mọi đơn cho mọi khách có thể làm pipeline chạy tốt trong test nhưng bỏ qua vấn đề skew.

Tương tự, thiết kế:

- Một số nhóm rất lớn và nhiều nhóm nhỏ.
- Chuỗi ngắn, dài, Unicode và ký tự phân cách.
- Phân bố tiền lệch phải có mức lớn được tạo riêng.
- Tệp có kích thước và số lượng khác nhau.
- Tỷ lệ NULL theo cột hoặc có điều kiện.
- Sự kiện đến không theo event time.

Nếu đặc tả phân bố được rút từ dữ liệu thật, chính các thống kê hoặc nhóm hiếm đó cũng cần được xem xét trước khi chia sẻ. Không mặc định tổng hợp theo nhóm là không thể tiết lộ thông tin.

### 5.4. Tái hiện generator

Seed giúp tái hiện một chuỗi ngẫu nhiên trong điều kiện tương ứng, nhưng không đủ nếu thuật toán, phiên bản thư viện, thứ tự sinh hoặc cấu hình đã đổi.

Lưu:

~~~text
generator_version
seed
schema_version
scenario_spec_version
số lượng và phân bố được đặt
quy tắc khóa/quan hệ
phiên bản thư viện liên quan
mốc thời gian cơ sở
expected hoặc bất biến
~~~

Có thể tách luồng ngẫu nhiên theo loại thực thể để thêm một trường không làm đổi mọi khóa phía sau. Với ca hồi quy quan trọng, lưu fixture đã chốt và expected thay vì chỉ giữ một seed.

Khi test thất bại trên dữ liệu sinh, ghi seed và kịch bản để tái hiện, rồi rút nhỏ thành ca dễ giải thích nếu phù hợp. Không đổi seed đến khi test xanh.

## 6. Khi cần dữ liệu đã che từ một nguồn có thật

Dữ liệu dẫn xuất từ nguồn thật cần được xử lý trong phạm vi sử dụng đã được tổ chức cho phép. Phần này mô tả thiết kế kỹ thuật; không coi tên một phương pháp che là kết luận pháp lý về bộ dữ liệu.

Một luồng hợp lý là tạo artifact thử trong môi trường có quyền xử lý nguồn, kiểm tra artifact rồi mới đưa sang nơi dùng thử theo chính sách. Nếu xuất dữ liệu thô sang máy phát triển rồi mới che, bản thô đã được tạo thêm ở một nơi khác.

### 6.1. Chọn phương pháp theo thuộc tính cần giữ

| Phương pháp | Thuộc tính có thể giữ | Rủi ro làm sai phép thử |
|---|---|---|
| Bỏ cột | Giữ những phần còn lại | Không còn kiểm tra parser hoặc logic dùng cột đó |
| Thay bằng hằng số | Có giá trị giả thống nhất | Mất uniqueness, cardinality, phân bố và quan hệ |
| Thay bằng giá trị giả có cấu trúc | Giữ kiểu/định dạng cần thiết | Cần kiểm tra quan hệ và va chạm |
| Token/mapping nhất quán | Giữ quan hệ bằng nhau giữa khóa | Còn khả năng liên kết, cần quản lý mapping và phạm vi |
| Gộp nhóm | Giữ đặc tính ở mức thô | Mất biên chính xác và độ lệch nhóm nhỏ |
| Dịch thời gian | Có thể giữ một số khoảng cách | Có thể đổi ngày, thứ, chu kỳ và điều kiện chốt |
| Làm nhiễu hoặc hoán vị | Có thể giữ một số phân bố | Có thể phá công thức và tương quan |

Không chọn một phương pháp cho mọi cột. Một cột khóa, một cột tiền và một đoạn văn tự do có nhu cầu rất khác nhau.

### 6.2. Ánh xạ khóa phải cùng miền quan hệ

Giả sử cần thay customer_id trên cả bảng khách và bảng đơn. Cùng một khóa nguồn trong cùng miền phải nhận cùng token ở hai nơi. Các khóa khác nhau cần được bảo toàn sự khác biệt trong phạm vi cần kiểm thử.

Một bảng ánh xạ **minh họa hoàn toàn giả**:

| Mã giả lập phía nguồn | Token trong bộ thử |
|---|---|
| SRC_DEMO_17 | SYN_C001 |
| SRC_DEMO_42 | SYN_C002 |
| SRC_DEMO_83 | SYN_C003 |

Cả hai phía đều là mã học tập, không đại diện một ánh xạ thật.

Các điều cần kiểm tra:

- Khóa cha và khóa ngoại được biến đổi bằng cùng quy tắc/mapping.
- Khóa thuộc nguồn khác không bị gộp chỉ vì có cùng chuỗi ID.
- NULL và khóa rỗng không tự thành một khách chung.
- Token không va chạm trong miền cần duy nhất.
- Độ dài, charset và kiểu cột đích chứa được token.
- Việc đổi mapping hoặc khóa kỹ thuật có phiên bản và không trộn giữa hai bảng.

Nếu mỗi bảng sinh UUID ngẫu nhiên riêng cho customer_id, chúng có thể không nối được. Nếu thay mọi customer_id bằng "MASKED", các khách khác nhau bị gộp và join có thể nhân dòng.

Đối với một test âm tính như SYN_C999 không tồn tại, biến đổi không được “sửa hộ” bằng cách tự thêm khách tương ứng. Ghi rõ quan hệ nào cố ý không hợp lệ.

### 6.3. Hash không khóa và token có khóa là hai thiết kế khác nhau

Hash trực tiếp một miền có ít giá trị có thể bị dò bằng cách tính hash của các ứng viên. Mã bưu chính, mã phân loại hoặc số trong một khoảng nhỏ không trở nên khó đoán chỉ vì đầu ra có nhiều ký tự.

Đối với định danh cần ánh xạ ổn định, một thiết kế có thể dùng HMAC với khóa được quản lý riêng:

~~~text
token = HMAC(
    key_reference_for_this_test_domain,
    encode_unambiguously(source_namespace, original_id)
)
~~~

Đây là giả mã về miền ánh xạ, không phải hướng dẫn đặt khóa trong fixture. PostgreSQL pgcrypto phân biệt digest không khóa với hmac có khóa; hmac trả bytea và có thể được mã hóa sang biểu diễn phù hợp. [PostgreSQL 16 — pgcrypto](https://www.postgresql.org/docs/16/pgcrypto.html).

Các quyết định vẫn cần rõ:

- Chuẩn hóa original_id thế nào mà không gộp mã khác nhau.
- Mã hóa tuple thế nào để tránh nối chuỗi mơ hồ.
- Dùng cùng miền ở những bảng cần join, tách miền cho thực thể không cần liên kết.
- Quản lý key/reference và phiên bản mapping ở đâu.
- Có cắt ngắn token không và kiểm tra va chạm ra sao.
- Ai có thể gọi dịch vụ tạo token hoặc truy cập bảng ánh xạ.

Không đặt khóa thật trong repository, SQL literal, tham số log hoặc artifact CI. Seed của generator synthetic không phải khóa che dữ liệu; hai loại giá trị có mục đích và cách quản lý khác nhau.

Token ổn định vẫn bộc lộ quan hệ bằng nhau và tần suất trong bộ dữ liệu. Nếu giữ cùng token qua nhiều bản xuất, khả năng liên kết qua thời gian cũng tăng. Vì vậy không gọi một bộ dữ liệu đã token hóa là “không thể nhận diện” chỉ dựa vào hàm HMAC.

### 6.4. Giữ NULL khi nó là phần của phép thử

Nếu email là tùy chọn, có thể sinh email giả cho các giá trị có mặt nhưng giữ NULL ở những ca cần thử. Nếu thay mọi email thiếu bằng một chuỗi giả hợp lệ, test không còn đi qua nhánh thiếu email.

Tương tự, không thay amount NULL thành 0 hoặc một số ngẫu nhiên để làm dữ liệu thử “đầy đủ hơn”. Có thể tạo hai tập:

- Tập hợp lệ phục vụ một mục tiêu nhất định.
- Tập ca lỗi có chú thích và expected riêng.

Nếu dẫn xuất từ nguồn thật, việc giữ mẫu NULL hiếm hoặc kết hợp thuộc tính đặc biệt cũng cần được xem xét trong đánh giá thông tin còn lại. Bảo toàn tất cả đặc điểm nguồn không phải mục tiêu mặc định.

### 6.5. Thời gian cần được biến đổi theo quan hệ

Nếu chỉ cần kiểm tra thời lượng, có thể tạo hoặc dịch các mốc cùng một độ lệch để giữ khoảng cách:

~~~text
created_at' = created_at + delta
paid_at'    = paid_at    + delta

paid_at' - created_at' = paid_at - created_at
~~~

Nhưng độ lệch phải được áp đúng phạm vi:

- Dịch từng timestamp độc lập có thể làm paid_at đứng trước created_at.
- Dịch event_time nhưng không dịch received_at có thể thay đổi độ trễ.
- Dịch riêng theo khách giữ một số quan hệ trong khách nhưng có thể đổi thứ tự giữa khách.
- Dịch ngày có thể đổi ngày trong tuần, kỳ tổng hợp, ngày nghỉ và điều kiện tại biên.
- Nếu cutoff hoặc đồng hồ tham chiếu vẫn giữ nguyên, trạng thái “đúng hạn” có thể đổi.

Đối với test biên cửa sổ, thường rõ hơn khi tự đặt một ngày cơ sở và các offset cụ thể, thay vì dùng ngày thật đã dịch mà không biết ca biên còn tồn tại không.

Đối với tuổi hoặc hiệu lực hợp đồng, cần kiểm tra lại quan hệ với ngày tham chiếu. Không chỉ xác nhận các trường còn đúng kiểu date.

### 6.6. Tiền và số lượng cần giữ công thức cần thử

Thay ngẫu nhiên từng cột quantity, unit_price và amount sẽ phá công thức. Có thể sinh quantity và unit_price mới rồi tính amount theo quy tắc; hoặc dùng một biến đổi đã được phân tích để bảo toàn quan hệ cần thiết.

Khi đổi tiền:

- Giữ đúng đơn vị nhỏ nhất và precision/scale.
- Không trộn đồng tiền.
- Phối hợp line amount, tax, discount và total nếu phép thử dùng chúng.
- Cập nhật expected độc lập theo hợp đồng mới của fixture.
- Giữ các ca sai công thức có chủ đích trong tập âm tính riêng.

Nếu chỉ muốn tái hiện lỗi định dạng, có thể giữ dạng chuỗi và tạo con số giả cùng cấu trúc. Không cần giữ một số tiền hiếm có thật chỉ để thử parser.

### 6.7. Văn bản tự do và metadata

Một biểu thức chính quy tìm email không phát hiện mọi thông tin trong ghi chú, ảnh, file đính kèm hoặc JSON tùy ý. Đoạn văn có thể chứa tên, số điện thoại viết cách quãng, thông tin khách hoặc nội dung kinh doanh.

Đối với kiểm thử kỹ thuật, có thể thay bằng template tự tạo:

~~~text
SYN_NOTE_A: Chuỗi Unicode dùng để thử mã hóa.
SYN_NOTE_B: Dòng thứ nhất
Dòng thứ hai có dấu phân cách: a,b;c.
~~~

Nếu cần độ dài hoặc cấu trúc đặc biệt, sinh đúng thuộc tính đó. Không giữ nguyên văn bản nguồn chỉ vì các cột định danh bên ngoài đã được che.

Kiểm tra cả tên file, path và metadata. Một file có payload đã che nhưng tên chứa email hoặc mã tài khoản nguồn vẫn mang thông tin ra ngoài.

## 7. Dữ liệu synthetic theo mô hình: hữu ích nhưng cần kiểm chứng

### 7.1. Không mặc định “sinh mới” là không có rủi ro

Một generator học từ dữ liệu thật có thể giữ lại đặc điểm hiếm hoặc tạo đầu ra quá gần dữ liệu nguồn. Tập synthetic không tự mang bảo đảm không tiết lộ chỉ vì các dòng được sinh bởi mô hình.

NIST SP 800-188 lưu ý dữ liệu synthetic cũng cần xét rủi ro tiết lộ; mức giống và phương pháp tạo ảnh hưởng những gì có thể suy ra. [NIST — Synthetic data](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-188.pdf).

Đầu vào huấn luyện, model, tham số thống kê và log sinh cũng là các artifact cần quản lý. Không chỉ kiểm tra file đầu ra cuối.

### 7.2. Chỉ bảo toàn những đặc tính cần dùng

Một model có thể giữ tốt phân bố đơn biến nhưng làm sai quan hệ giữa cột. Ví dụ quantity và amount từng cột trông hợp lý nhưng amount không còn phù hợp với quantity × unit_price.

Với kiểm thử pipeline, đánh giá các thuộc tính liên quan:

| Thuộc tính | Cách xem xét |
|---|---|
| Schema và kiểu | Đọc bằng reader mục tiêu, assert kiểu |
| Miền và ràng buộc | Tỷ lệ hợp lệ, lỗi có chú thích |
| Quan hệ khóa | Độ phủ FK, cardinality, join multiplicity |
| Phân bố | Nhóm, phân vị và skew cần mô phỏng |
| Quan hệ nhiều trường | Công thức, điều kiện và tương quan cần thiết |
| Chuỗi thời gian | Thứ tự, khoảng cách, mùa vụ, late data |
| Ca hiếm | Tạo riêng những trường hợp test bắt buộc |
| Expected nghiệp vụ | Có oracle đủ rõ cho mục tiêu test không |

Một bộ synthetic “giống chung” chưa chắc phù hợp cho unit test, vì expected có thể khó giải thích. Nó cũng chưa chắc phù hợp cho hiệu năng nếu độ dài chuỗi, cardinality hoặc nén dữ liệu khác quá xa.

ONS yêu cầu xem mức phù hợp theo mục đích và kiểm tra vấn đề tiết lộ khi chia sẻ dữ liệu synthetic rộng hơn. Đây là lý do cần ghi rõ bộ dữ liệu được phép dùng cho loại test nào, thay vì một nhãn “synthetic an toàn” chung. [ONS — Synthetic data policy](https://www.ons.gov.uk/aboutus/transparencyandgovernance/datastrategy/datapolicies/syntheticdatapolicy).

### 7.3. Đánh giá thông tin còn lại theo bối cảnh

Các hoạt động đánh giá có thể xem:

- Có bản ghi hoặc chuỗi đặc trưng trùng nguồn ngoài ý định không.
- Có định danh, đoạn văn hoặc bí mật còn sót không.
- Có tổ hợp hiếm đủ để liên kết với thông tin khác không.
- Người nhận còn có quyền hoặc dữ liệu nào để nối về nguồn.
- Việc phát hành nhiều phiên bản có làm tăng khả năng liên kết không.

Không lấy kết quả scanner “không tìm thấy email” làm bằng chứng tổng thể. So trùng chính xác chỉ là một kiểm tra; không trùng từng dòng cũng không chứng minh không thể suy ra thông tin.

Nếu cần một bảo đảm riêng tư chính thức cho mô hình hoặc một mức chia sẻ rộng, phải dùng phương pháp và đánh giá phù hợp với yêu cầu đó. Tự thêm nhiễu không tạo ra bảo đảm chỉ vì đầu ra thay đổi.

Trong nhiều bài kiểm thử logic, lựa chọn đơn giản hơn là sinh trực tiếp từ quy tắc nghiệp vụ, không học từ bản ghi người thật.

## 8. Kiểm tra bộ dữ liệu thử trước khi dùng

Generator hoặc chương trình che cũng là code có thể sai. Cần kiểm tra bộ dữ liệu được tạo ra trước khi dùng kết quả test sản phẩm để ra quyết định.

### 8.1. Kiểm tra tính hữu ích theo đặc tả fixture

Với fixture ở mục 4, không yêu cầu mọi khóa ngoại đều khớp, vì SYN_C999 là lỗi cố ý. Thay vào đó, khẳng định:

~~~text
Có đúng ba khách hợp lệ.
Khách SYN_C002 có email NULL.
Có bảy lần giao và sáu event_id phân biệt.
Chỉ SYN_E1 được phát lại giống hệt.
Chỉ SYN_E4 có customer_id không khớp theo kịch bản.
SYN_E5 có đúng các giá trị thiếu đã nêu.
Các công thức tiền còn lại đúng.
Expected aggregate là hai dòng EUR/USD đã định.
~~~

Một bước “sửa tất cả FK” hoặc “điền hết NULL” chạy trước test sẽ phá fixture âm tính. Tách lỗi được chủ ý tạo khỏi lỗi của generator.

Đối với bộ dữ liệu dẫn xuất, có thể kiểm tra các bất biến của phép biến đổi:

- Những FK hợp lệ cần giữ vẫn hợp lệ.
- Số thực thể phân biệt không bị giảm do token va chạm.
- Cardinality join cần thử không bị đổi ngoài ý định.
- Khoảng thời gian cần giữ không bị thay.
- Giá trị bắt buộc và ca thiếu có cách xử lý đã định.
- Những trường bị bỏ không còn xuất hiện trong artifact.

Không so mọi giá trị masked với giá trị gốc nếu phép biến đổi được thiết kế để thay chúng. So các thuộc tính mà phép thử và đặc tả biến đổi cần giữ.

### 8.2. Kiểm tra thông tin còn sót

Một lớp kiểm tra artifact có thể gồm:

| Kiểm tra | Điều có thể phát hiện | Giới hạn |
|---|---|---|
| Allowlist schema | Cột hoặc trường ngoài dự kiến | Không hiểu hết nội dung từng giá trị |
| Mẫu định dạng | Email, token hoặc chuỗi có hình thức cần xem xét | Có false positive/false negative |
| Bí mật và credential | Một số khóa hoặc cấu hình bị đưa nhầm vào | Không chứng minh mọi bí mật đã được tìm |
| Tên file/path/metadata | Thông tin ngoài payload | Cần bao phủ đúng artifact |
| So nguồn trong vùng được phép | Trùng lặp hoặc giá trị chưa biến đổi | Không phát hiện mọi suy luận gián tiếp |
| Xem xét trường tự do/hiếm | Những trường hợp khó tự động hóa | Cần mục tiêu và phạm vi phù hợp |

Không log nguyên giá trị nghi ngờ ra hệ CI chung khi scanner tìm thấy nó. Có thể báo đường trường, loại phát hiện và vị trí bằng chứng có quyền hạn phù hợp.

Với bộ fixture hoàn toàn tự tạo, vẫn cần kiểm tra không có đoạn copy/paste từ issue thật, credential trong cấu hình hoặc dữ liệu cũ còn nằm ở file phụ.

### 8.3. Expected phải đi cùng phiên bản dữ liệu

Một artifact có thể kèm manifest như sau:

~~~yaml
fixture_id: orders_customers_minimal
fixture_version: 1
origin: synthetic_from_rules
contract_version: 1
purpose:
  - unit_logic
  - small_integration
data_label: SYNTHETIC_TEST_DATA
customer_rows: 3
order_delivery_rows: 7
distinct_event_ids: 6
intentional_cases:
  - optional_email_null
  - exact_event_replay
  - missing_customer_reference
  - missing_unit_price_and_amount
expected_paid:
  EUR:
    count: 1
    amount_minor: 1500
  USD:
    count: 2
    amount_minor: 5500
not_intended_for:
  - production_volume_performance_claims
  - statistical_population_inference
~~~

Đây là nội dung minh họa cho manifest của một bộ thử, không phải yêu cầu tạo thêm file trong bài.

Không ghi khóa che, bảng ánh xạ về nguồn hoặc định danh người thật vào manifest được phân phối rộng. Lineage nguồn dẫn xuất có thể cần lưu ở catalog hoặc hồ sơ có quyền riêng, thay vì nằm trong mọi bản sao fixture.

Nếu đổi số liệu, schema hoặc ca cố ý, tăng phiên bản tương ứng và kiểm tra lại expected. Checksum giúp phát hiện artifact thay đổi, nhưng không chứng minh artifact không chứa thông tin nhạy cảm.

## 9. Đưa dữ liệu thử vào CI và môi trường tích hợp

### 9.1. Một luồng quản lý có thể tái hiện

~~~mermaid
flowchart LR
    A["Mục tiêu test và đặc tả dữ liệu"] --> B["Sinh fixture hoặc biến đổi nguồn trong phạm vi cho phép"]
    B --> C["Kiểm tra hợp đồng và ca cố ý"]
    C --> D["Kiểm tra thông tin còn lại và artifact"]
    D --> E["Đóng phiên bản, expected và giới hạn dùng"]
    E --> F["Nạp vào namespace thử"]
    F --> G["Chạy test sản phẩm và lưu diff phù hợp"]
    G --> H["Dọn dữ liệu theo phạm vi và thời hạn"]
~~~

Với fixture sinh từ quy tắc không cần dữ liệu nguồn thật, bước B có thể rất đơn giản. Với dữ liệu dẫn xuất, ranh giới xử lý và xuất artifact cần được thiết kế rõ.

### 9.2. Repository không phải nơi chứa mọi dữ liệu thử

Fixture nhỏ, hoàn toàn tự tạo có thể được quản lý cùng code nếu phù hợp dự án. Dữ liệu dẫn xuất hoặc model có chứa thông tin từ nguồn thật có thể cần kho artifact có kiểm soát truy cập và thời hạn riêng.

Xóa một file ở commit hiện tại không bảo đảm nội dung đã biến mất khỏi lịch sử repository, bản sao máy phát triển hoặc artifact build. Vì vậy cần quyết định nơi lưu trước khi đưa dữ liệu vào.

Một issue tái hiện lỗi cũng có thể trở thành nguồn rò thông tin nếu đính kèm cả payload thật. Thay bằng fixture tối thiểu tự tạo khi có thể, chỉ giữ cấu trúc gây lỗi.

### 9.3. Cô lập namespace và side effect

Mỗi run tích hợp nên có namespace riêng cho bảng, path và output. Điều đó tránh test đọc dữ liệu còn sót hoặc ghi đè dữ liệu của run khác.

Đối với chức năng liên lạc hoặc gọi dịch vụ:

- Dùng endpoint hoặc adapter thử.
- Tránh để fixture chứa URL, email hoặc định danh production.
- Không dựa vào chuỗi "test" trong tên làm cơ chế ngăn tác động.
- Kiểm tra kết quả có đi đúng đích thử và không đi ra đường khác.

Dữ liệu tự tạo vẫn có thể kích hoạt gửi tin, thanh toán thử sai môi trường hoặc gọi webhook nếu cấu hình sai. Bảo vệ side effect là trách nhiệm của môi trường và đường thực thi, bên cạnh lựa chọn dữ liệu.

### 9.4. Log, bảng lỗi và artifact diff cũng thuộc phạm vi

Một pipeline có thể đưa payload vào:

- Log exception của parser.
- Bảng cách ly.
- Kết quả data test.
- File diff actual/expected.
- Báo cáo HTML hoặc notebook.
- Ảnh chụp màn hình.
- Trace, sample hoặc cache.

Nếu input là dữ liệu dẫn xuất còn hạn chế sử dụng, các bản sao đó cũng cần được xử lý tương ứng. Che bảng đầu vào nhưng log lại bản gốc trước bước che không giải quyết luồng dữ liệu.

Thông báo test thường chỉ cần khóa synthetic, cột khác biệt, mã quy tắc và số liệu cần chẩn đoán. Khi cần bằng chứng chi tiết hơn, lưu ở vị trí được phân quyền phù hợp với nguồn gốc dữ liệu.

### 9.5. Quyền và thời hạn của bộ dữ liệu

Hồ sơ bộ thử nên cho biết:

~~~text
owner
nguồn gốc và phương pháp tạo
phiên bản đặc tả/generator
mục đích và nhóm test được hỗ trợ
người hoặc môi trường được dùng
vị trí lưu artifact và bằng chứng
giới hạn chia sẻ
thời hạn giữ hoặc ngày xem xét lại
cách dọn các bản sao theo thiết kế
~~~

Mỗi tổ chức có thể có quy trình khác nhau. Điều cần tránh là một bản sao “tạm dùng để debug” tồn tại lâu dài mà không còn ai biết nguồn gốc hoặc giới hạn của nó.

Nếu phát hiện artifact thử chứa thông tin không nên có, cần xử lý cả đường tạo và các bản sao đã phân phối theo quy trình của tổ chức. Chỉ che thêm ở bước hiển thị cuối không loại được bản thô đã tạo trước đó.

## 10. Chọn bộ dữ liệu theo mức kiểm thử

| Loại test | Dữ liệu nên ưu tiên thiết kế | Điều cần giữ |
|---|---|---|
| Unit | Fixture nhỏ tự tạo | Expected chính xác, nhánh và biên |
| Integration | Fixture tự tạo qua format và reader/writer thật | Schema, precision, timezone, quan hệ và side effect |
| End to end | Kịch bản tự tạo có manifest và chuỗi trạng thái | Hành trình, công bố, cách ly, retry |
| Regression | Ca tối thiểu tái hiện lỗi | Cơ chế gây lỗi và expected |
| Property-based | Generator có ràng buộc | Thuộc tính, seed, khả năng rút nhỏ |
| Hiệu năng | Tập quy mô theo đặc tả | Volume, skew, cardinality, độ dài và phân vùng |
| Kiểm chứng phân tích thống kê | Dữ liệu có chất lượng phù hợp mục tiêu | Tính đại diện và giới hạn suy luận riêng |

Một bộ fixture ba khách, bảy lần giao có thể tốt cho unit/integration nhỏ nhưng không chứng minh hiệu năng hoặc tính đại diện của production. Ngược lại, bộ rất lớn giống thống kê chưa chắc có đúng biên NULL, trùng hoặc quá hạn cần cho hồi quy.

Giữ nhiều bộ có mục đích rõ thường dễ đánh giá hơn cố tạo một bộ “giống thật” dùng cho mọi nhu cầu.

## 11. Bài tập tự kiểm tra

Các câu độc lập; không cộng dồn thay đổi giữa câu.

### Câu 1 — Chọn đúng loại dữ liệu

Bạn cần kiểm tra:

1. Công thức quantity × unit_price.
2. Reader giữ đúng decimal scale và timestamp.
3. Một khóa nóng gây skew trong join.
4. Một lỗi parser xảy ra khi có Unicode, xuống dòng và dấu phẩy.
5. Một model thống kê cần đánh giá trên phân bố của một quần thể thật.

Với mỗi mục, nêu bộ dữ liệu có thể dùng, thuộc tính phải giữ và điều chưa được chứng minh nếu chỉ dùng fixture nhỏ tự tạo.

### Câu 2 — Tính expected của fixture

Dùng dữ liệu ở mục 4:

1. Có bao nhiêu lần giao và bao nhiêu event_id phân biệt?
2. Những event_id nào được tổng hợp?
3. Tính count và amount theo currency.
4. Vì sao email NULL của SYN_C002 không làm SYN_E2 bị loại?
5. Vì sao số vi phạm quy tắc không nhất thiết bằng số sự kiện cách ly?

### Câu 3 — Che khóa làm hỏng quan hệ

Một phép biến đổi đặt mọi customer_id ở cả hai bảng thành "MASKED".

1. Điều gì xảy ra với số khách phân biệt?
2. Phép nối có thể bị nhân dòng thế nào?
3. Vì sao thay bằng UUID ngẫu nhiên độc lập ở từng bảng cũng chưa đúng?
4. Một ánh xạ nhất quán phải giữ thuộc tính gì?
5. Có được tự tạo khách cho mã không tồn tại nhằm làm mọi FK khớp không?

### Câu 4 — Dịch thời gian

Một bản ghi có:

~~~text
event_time  = 2024-01-10 10:04 UTC
received_at = 2024-01-10 10:12 UTC
~~~

1. Độ trễ là bao lâu?
2. Nếu dịch cả hai mốc thêm cùng 14 ngày, độ trễ có đổi không?
3. Nếu chỉ dịch event_time thêm 14 ngày, expected về late data có còn giữ không?
4. Ngoài khoảng trễ, cần kiểm tra những quan hệ thời gian nào?

### Câu 5 — Hash và thông tin còn lại

Một nhóm hash không khóa số điện thoại, giữ nguyên ngày giao dịch, địa điểm chi tiết và ghi chú. Họ gọi đầu ra là “vô danh hoàn toàn”.

Hãy chỉ ra:

- Vì sao hash một miền có thể đoán không đủ để chứng minh an toàn.
- Các đường thông tin còn lại.
- HMAC hoặc token có khóa cải thiện khía cạnh nào và không chứng minh điều gì.
- Vì sao cần xem log, file path và bảng lỗi, không chỉ bảng chính.

### Câu 6 — Generator có seed nhưng test vẫn khó tái hiện

Một test dùng seed = 42. Sau khi nâng phiên bản generator và thêm một trường, các khóa và giá trị khác thay đổi, test thất bại.

1. Vì sao cùng seed chưa đủ?
2. Cần lưu những phiên bản và cấu hình nào?
3. Nên làm gì khi một ca ngẫu nhiên phát hiện lỗi sản phẩm?
4. Có nên đổi seed đến khi test xanh không?

### Câu 7 — Synthetic không giữ công thức

Một mô hình sinh quantity, unit_price và amount có phân bố riêng từng cột gần nguồn, nhưng sinh ba cột độc lập.

1. Điều gì có thể sai trong từng dòng?
2. Vì sao histogram từng cột chưa chứng minh hữu ích cho kiểm tra công thức?
3. Có thể thiết kế generator theo quy tắc thế nào?
4. Khi nào cần giữ ca sai công thức riêng?

## 12. Gợi ý tự đối chiếu

### Câu 1

Công thức tiền có thể dùng fixture viết tay với quantity > 1, 0, NULL và giá trị biên theo hợp đồng. Không cần thông tin khách thật.

Reader cần tệp có định dạng thật, schema và giá trị được tự tạo để thể hiện precision/scale, offset, NULL và lỗi parse. Một bảng đã có kiểu không chứng minh reader đúng.

Skew cần đặc tả số khóa và số bản ghi theo khóa, ví dụ một khóa có 90% đơn trong kịch bản. Fixture nhỏ phân đều không chứng minh hành vi ở tải đó.

Lỗi parser có thể tái hiện bằng văn bản giả có Unicode, dấu phân cách và xuống dòng. Không cần sao chép nội dung ghi chú của người thật nếu cấu trúc đó đủ gây lỗi.

Đánh giá thống kê cần kiểm tra mức phù hợp với quần thể và mục tiêu; fixture tự tạo không phải bằng chứng tính đại diện. Đây là yêu cầu khác với kiểm tra logic pipeline chạy đúng.

### Câu 2

Có bảy lần giao và sáu event_id phân biệt. SYN_E1, SYN_E2 và SYN_E6 được tổng hợp.

~~~text
USD: count=2, amount=3000+2500=5500
EUR: count=1, amount=1500
~~~

Email là tùy chọn và không thuộc điều kiện đủ của đơn, nên SYN_E2 vẫn hợp lệ. Nếu INNER JOIN hoặc điều kiện lọc email làm nó biến mất, fixture bắt được lỗi đó.

SYN_E4 và SYN_E5 là hai sự kiện cách ly. SYN_E5 có hai trường bắt buộc thiếu, nên có thể có hai vi phạm riêng trên cùng một sự kiện. Phép cộng số lỗi quy tắc không bằng số bản ghi phân biệt.

### Câu 3

Mọi khóa bị gộp thành một giá trị. Nếu bảng khách còn ba dòng cùng "MASKED" và bảng đơn nối vào chúng, mỗi đơn có thể khớp ba dòng, làm nhân kết quả. Nếu cố UNIQUE sau biến đổi, phép nạp có thể lỗi hoặc làm mất khách.

UUID độc lập ở hai bảng không giữ ánh xạ nên FK có thể không khớp. Cần cùng mã nguồn trong cùng miền nhận cùng token ở các bảng liên quan, mã khác không bị gộp ngoài ý định, và kiểm tra va chạm cùng kiểu/độ dài.

Không sửa hộ ca FK không khớp nếu nó được tạo để thử đường cách ly. Với dữ liệu dẫn xuất, việc tạo thêm thực thể cũng là thay đổi nghiệp vụ cần có căn cứ, không chỉ là thao tác che.

### Câu 4

Độ trễ là tám phút. Dịch cả hai mốc cùng 14 ngày giữ khoảng trễ tám phút.

Chỉ dịch event_time làm quan hệ giữa hai mốc thay đổi; sự kiện có thể trông như tới trước lúc phát sinh. Expected late data cũ không còn được bảo toàn.

Cần xem cửa sổ, cutoff, đồng hồ đánh giá, thứ/ngày, lịch nghiệp vụ, thứ tự giữa thực thể và quan hệ với thời điểm khác. Dịch timestamp không tự bảo toàn mọi hành vi theo lịch.

### Câu 5

Hash không khóa có thể bị dò từ các ứng viên có thể đoán; độ dài output không chứng minh độ khó suy ra đầu vào.

Ngày giao dịch, địa điểm chi tiết, số tiền hoặc chuỗi hành vi có thể giúp liên kết. Ghi chú còn có thể chứa trực tiếp thông tin nhận diện hoặc bí mật.

HMAC dùng khóa tạo thêm yêu cầu về quyền tính token; mapping được quản lý cũng có thể giữ quan hệ cần cho test. Nhưng token ổn định vẫn bộc lộ equality/tần suất và không xóa thông tin còn lại, nên chưa đủ căn cứ gọi toàn bộ dữ liệu vô danh.

Log và bảng lỗi có thể chứa payload trước che; file path có thể chứa mã hoặc email. Phải xét artifact thực sự được phân phối, không chỉ view đã che.

### Câu 6

Seed chỉ là một đầu vào của quá trình sinh. Thuật toán, thư viện, thứ tự gọi và cấu hình khác có thể tạo chuỗi kết quả khác.

Lưu generator/schema/scenario version, seed, số lượng, phân bố, mốc thời gian và các dependency ảnh hưởng kết quả. Fixture hồi quy quan trọng có thể được đóng phiên bản cùng expected.

Khi phát hiện lỗi, giữ thông tin tái hiện và rút thành fixture nhỏ có expected rõ nếu có thể. Không đổi seed để bỏ qua lỗi chưa giải thích; việc đó làm mất bằng chứng về hành vi sản phẩm.

### Câu 7

amount có thể khác quantity × unit_price dù từng cột riêng trông hợp lý. Histogram đơn biến không chứng minh quan hệ nhiều trường được giữ.

Với hợp đồng tính tiền, sinh quantity và unit_price theo miền rồi tính amount từ chúng. Sau đó kiểm tra bất biến và expected phù hợp. Nếu cần thử lỗi công thức, tạo các ca âm tính riêng có định danh và lý do, thay vì để sai ngẫu nhiên không được chú thích.

Đối với dữ liệu dẫn xuất từ mô hình, cần đánh giá các thuộc tính thật sự phục vụ phép thử. Không suy từ việc “giống phân bố” rằng bộ dữ liệu thay thế được mọi mục đích.

## 13. Tài liệu tham khảo

- [NIST SP 800-188 — De-Identifying Government Datasets](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-188.pdf): mục tiêu, kỹ thuật và đánh giá rủi ro giảm khả năng nhận diện.
- [ONS — Synthetic data policy](https://www.ons.gov.uk/aboutus/transparencyandgovernance/datastrategy/datapolicies/syntheticdatapolicy): tính phù hợp theo mục đích và giới hạn dữ liệu synthetic.
- [PostgreSQL 16 — pgcrypto](https://www.postgresql.org/docs/16/pgcrypto.html): digest và HMAC.
- [IANA — Special-Use Domain Names](https://www.iana.org/assignments/special-use-domain-names): các tên miền dùng đặc biệt.
