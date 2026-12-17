# Khai báo mô tả model, cột và tài liệu nghiệp vụ

Một bảng có tên `fct_orders` và cột `amount` vẫn có thể bị sử dụng sai dù SQL đã chạy và các kiểm tra khóa đều đạt. Người đọc chưa biết một hàng là một đơn hay một phiên bản, amount là giá hàng hay số đã thu, ngày nào dùng để nhóm và đơn đã hủy còn xuất hiện hay không.

Tài liệu trong dbt cần biến các câu hỏi đó thành những định nghĩa có thể tìm, đọc và đối chiếu với dữ liệu. Property YAML gắn mô tả vào model, source và cột; docs block giúp giữ nội dung dài dùng chung; tài liệu nghiệp vụ nối schema kỹ thuật với cách tính và sử dụng metric.

Bài học xây dựng tài liệu cho một fact tài chính đơn hàng và một mart theo ngày. YAML, Markdown, SQL, lệnh và các giá trị expected đều là ví dụ học tập, chưa được tạo hoặc thực thi trong một dự án dbt thật. Khi thực hành, cần dùng cú pháp và cơ chế tạo/xem tài liệu phù hợp phiên bản, adapter và môi trường đang chạy.

## 1. Tài liệu cần giúp người dùng ra quyết định gì?

### 1.1. Một mô tả hữu ích trả lời cách dùng dữ liệu

So sánh hai cách mô tả:

```text
Mơ hồ:
    Bảng đơn hàng. Amount là số tiền. Date là ngày.

Có thể sử dụng:
    Một hàng là trạng thái hiện tại của một đơn checkout trong snapshot đã chốt.
    Giữ cả COMPLETED, OPEN và CANCELLED.
    Net amount là giá trị hàng sau discount, chưa gồm các khoản ngoài fixture.
    Nhóm theo ngày tạo UTC khi dùng mart minh họa; đây không phải ngày capture.
```

Mô tả thứ hai chưa thay các kiểm tra, nhưng giúp người dùng biết nên đếm, join và lọc theo grain nào. Nó cũng tạo các phát biểu đủ cụ thể để viết test hoặc hỏi lại chủ dữ liệu khi implementation khác định nghĩa.

Tài liệu không cần nhắc lại toàn bộ SQL. Nó cần làm rõ phần ý nghĩa mà tên cột và câu query không tự chứng minh: phạm vi nguồn, thẩm quyền của trạng thái, đơn vị, ngoại lệ, thời gian và mức hoàn tất.

### 1.2. Người dùng khác nhau đọc các lớp khác nhau

| Người đọc | Điều họ cần biết |
|---|---|
| Người phân tích | Grain, metric, điều kiện lọc, ngày nhóm và ví dụ dùng đúng |
| Người phát triển model | Khóa, phụ thuộc, null, cardinality và lý do biến đổi |
| Chủ nghiệp vụ | Định nghĩa measure, phạm vi ngoại lệ và thay đổi lịch sử |
| Người vận hành | Input coverage, độ mới, kiểm tra, người phụ trách và cách điều tra |
| Consumer ngoài dbt | Giao diện công bố, schema, quyền đọc và chính sách thay đổi |

Một catalog kỹ thuật có mọi tên cột nhưng không giải thích metric vẫn chưa đủ cho người phân tích. Một trang mô tả kinh doanh không nối được với model/cột thật cũng dễ bị quên khi code đổi.

Giữ phần ngắn, sát tài nguyên trong property YAML; dùng docs block hoặc tài liệu nghiệp vụ liên kết khi cần trình bày nhiều công thức, giả định và ví dụ. Tách độ dài theo nhu cầu đọc, không tạo nhiều bản định nghĩa mâu thuẫn cho cùng measure.

### 1.3. Mô tả không tự tạo một bảo đảm kỹ thuật

Một description nói “order ID duy nhất” không tự tạo data test hoặc primary key. Một description nói “dữ liệu cập nhật mỗi giờ” không tự đặt lịch hoặc chứng minh bản hiện tại đã mới.

Phân biệt:

```text
Tài liệu:
    ý nghĩa, trách nhiệm và hành vi được cam kết.

Kiểm chứng:
    bằng chứng rằng một số điều kiện được đánh giá trên dữ liệu/cấu hình cụ thể.

Cưỡng chế:
    cơ chế tại dbt hoặc nền tảng ngăn một số thao tác/schema/dữ liệu không hợp lệ.

Vận hành:
    lịch chạy, quyền, xử lý lỗi và ranh giới công bố thực sự được thực hiện.
```

Các phần hỗ trợ nhau. Không hứa “không thể trùng” chỉ vì một đoạn Markdown ghi vậy, hoặc xóa thông tin về giới hạn chỉ để catalog trông hoàn chỉnh.

## 2. Những nội dung cần có ở cấp model

### 2.1. Grain và khóa là phần mở đầu

Một description model nên mở bằng “Một hàng đại diện cho…”. Nếu không xác định được câu đó, cần làm rõ mô hình trước khi viết các mô tả cột.

Sau grain là key đầy đủ và phạm vi duy nhất. Order ID chỉ duy nhất trong từng nguồn thì phải nói cặp source/order là key, không ghi order ID duy nhất toàn nền tảng.

Cũng cần phân biệt current state, lịch sử nhiều phiên bản và snapshot công bố. Cùng một order xuất hiện nhiều hàng có thể đúng ở bảng lịch sử nhưng sai ở fact hiện tại.

### 2.2. Tập thực thể và điều kiện loại

Model giữ mọi order hay chỉ những order đã hoàn tất? Có giữ đơn chưa có payment không? Những hàng sai schema được giữ với cờ, chuyển ngoại lệ hay chặn cả lần công bố?

Một model bỏ CANCELLED mà không nói rõ có thể khiến báo cáo không phát hiện đơn đã hủy nhưng còn captured amount. Một model chỉ giữ các hàng khớp dimension cần công bố mức phủ; người dùng không thể suy từ tên fact rằng toàn nguồn đã được bảo toàn.

Nêu cả giới hạn dữ liệu theo hợp đồng thực tế. Không tự bịa một lịch cập nhật, SLA hoặc chính sách xóa chưa được chủ sở hữu xác nhận.

### 2.3. Thời gian và khả năng sửa lịch sử

Ngày tạo đơn, ngày thay đổi trạng thái, ngày thu tiền và ngày tải là các trục khác nhau. Chọn một trục để nhóm metric phải được mô tả bằng timezone/lịch và quy tắc biên nếu có.

Một metric current-state theo ngày tạo có thể thay các ngày cũ khi trạng thái đơn được sửa hôm nay. Một metric sự kiện bất biến có hành vi khác. Người dùng cần biết liệu kết quả là sơ bộ, hoàn tất theo một chính sách hay đã đối soát theo mốc nguồn nào.

Nếu muốn xem báo cáo từng được công bố ở một thời điểm, cần publication history hoặc cơ chế tái lập phù hợp. Description hiện tại không tự lưu lịch sử dữ liệu hoặc ý nghĩa của các phiên bản đã qua.

### 2.4. Nguồn gốc và thẩm quyền

Nêu source/model chính và cách tạo measure ở mức đủ để hiểu. `ref()` và `source()` giúp biểu diễn phụ thuộc, nhưng không tự giải thích ý nghĩa các phép lọc hoặc thời gian.

Một source declaration không tự tạo ingestion hoặc xác nhận nguồn đã đủ. Tài liệu có thể ghi điều kiện “sau khi input snapshot được xác nhận đầy đủ”, rồi liên kết tới metadata/cơ chế thật khi dự án triển khai.

Định danh owner, kênh hỗ trợ và tài liệu quy trình nên được xác nhận từ tổ chức. Trong ví dụ không có đội/người thật được cung cấp, nên bài chỉ nêu nơi cần điền chứ không tự gán trách nhiệm cho một người.

## 3. Những nội dung cần có ở cấp cột

| Nhóm cột | Cần giải thích |
|---|---|
| Khóa | Danh tính, namespace, tính ổn định và nơi được phép join |
| Mã/trạng thái | Miền giá trị, nguồn mapping và các giá trị chưa biết |
| Số đo | Công thức, đơn vị, dấu, tập dữ liệu đóng góp và độ chính xác |
| Ngày/thời gian | Sự kiện nào tạo mốc, timezone/đơn vị và vai trò trong metric |
| Cột nullable | Null có nghĩa chưa có, không áp dụng hay lỗi chưa giải quyết? |
| Metadata | Chỉ dùng truy vết hay có vai trò chọn bản có thẩm quyền? |
| Cờ chất lượng | Điều kiện tạo cờ, giới hạn và cách consumer dùng nó |

### 3.1. Measure cần grain đi cùng công thức

“Captured amount = tổng payment CAPTURED theo order” cụ thể hơn “số tiền đã thu”. Nó nói rõ tập trạng thái, cấp tổng hợp và tránh để người dùng cộng mọi payment FAILED hoặc mọi ảnh trạng thái lặp.

Nếu một order-level amount được join xuống nhiều line, nó sẽ lặp theo line. Tài liệu nên cảnh báo cách dùng sai có liên quan trực tiếp: aggregate theo order hoặc đưa các nhánh về cùng grain trước khi join. Không ghi một câu chung chung “tránh duplicate” mà không chỉ ra measure nào có thể bị nhân.

Một tên như revenue đòi hỏi định nghĩa nghiệp vụ riêng. Không tự gọi giá hàng hoặc captured amount là doanh thu kế toán nếu nguồn chưa cung cấp các điều kiện cần thiết.

### 3.2. Null và 0 không nên có cùng description

Customer ID null có thể là chưa được gán trong nguồn. Captured amount 0 có thể là không có capture được xác nhận trong snapshot đầy đủ. Hai ý nghĩa khác nhau cần tài liệu tương ứng.

Nếu payment source chưa đủ, không thấy một payment chưa chứng minh captured bằng 0. Mô tả cần nói rõ precondition dữ liệu mà cách biểu diễn 0 dựa vào.

Không mô tả mọi null là “không có dữ liệu” rồi bỏ khả năng đó là không áp dụng hoặc đang bị lỗi parse. Nếu cùng một cột có nhiều trạng thái thiếu, cân nhắc một cờ quality để consumer phân biệt và tài liệu hóa cờ đó.

## 4. Bộ dữ liệu minh họa

Nguồn checkout cung cấp snapshot S11, đã xác nhận đầy đủ và nhất quán cho bốn đơn hiện tại. Staging/intermediate đã đưa dữ liệu về một hàng mỗi `(source_system, order_id)`; bài không chứa log nhiều phiên bản hoặc lần giao lặp.

Mọi ngày tạo dùng UTC năm 2026. Gross, discount, net và captured dùng cùng một đơn vị số tiền học tập, không chỉ định loại tiền. Không có thuế, phí vận chuyển, hoàn tiền hoặc nhiều đơn vị tiền trong fixture.

| Order | Customer | Ngày tạo UTC | Status | Gross | Discount | Net | Captured |
|---|---|---|---|---:|---:|---:|---:|
| O401 | C1 | 2026-05-01 | COMPLETED | 150 | 10 | 140 | 140 |
| O402 | C2 | 2026-05-01 | CANCELLED | 90 | 0 | 90 | 90 |
| O403 | C1 | 2026-05-02 | OPEN | 60 | 5 | 55 | 40 |
| O404 | Chưa gán | 2026-05-02 | OPEN | 30 | 0 | 30 | 0 |

Net bằng gross trừ discount. Captured là tổng amount của payment record có trạng thái CAPTURED trong snapshot, sau các bước danh tính/state đúng hợp đồng nguồn. Nó không bao gồm FAILED và không bị đặt lại thành 0 chỉ vì order CANCELLED.

O404 có customer_id null theo hợp đồng nguồn cho phép chưa gán khách. Không có capture của O404 trong S11 đầy đủ, nên captured amount bằng 0 có căn cứ trong fixture.

### 4.1. Hai model cần được tài liệu hóa

```text
fct_order_financials:
    một hàng cho mỗi source/order hiện tại;
    giữ mọi status trong fixture;
    bổ sung unpaid_net_amount = max(net - captured, 0).

mart_completed_orders_by_created_day:
    một hàng mỗi ngày tạo UTC có order hiện tại COMPLETED;
    đếm order và cộng net/captured của tập đó;
    không phải metric giao dịch theo ngày capture.
```

Status COMPLETED là mã trạng thái do nguồn cung cấp. Bài không suy một quy tắc toàn cầu rằng mọi order COMPLETED của mọi hệ phải có cùng quy trình thanh toán. Các test hoặc quyết định nghiệp vụ bổ sung cần được xác nhận riêng.

### 4.2. Đề tự thực hành

Trước khi xem property YAML và đáp án, hãy viết:

1. Description model trong ba đến năm câu có grain, key, tập status và giới hạn measure.
2. Description cho customer_id, ngày tạo, net, captured và unpaid_net_amount.
3. Một ví dụ metric đúng cùng một ví dụ sai về ngày nhóm hoặc grain join.
4. Những điều description không tự cưỡng chế và bằng chứng nào cần để xác nhận chúng.

Không sửa CANCELLED/90 thành captured0 để khiến các metric dễ mô tả hơn. Tài liệu phải giải thích dữ kiện đã cho thay vì đổi dữ kiện cho khớp một tên cột mơ hồ.
## 5. Khai báo mô tả trong property YAML

### 5.1. Tên tài nguyên phải khớp model được khai báo

Một cấu trúc ví dụ:

```text
models/
    staging/
        checkout/
            _checkout__sources.yml
    marts/
        orders/
            fct_order_financials.sql
            mart_completed_orders_by_created_day.sql
            _orders__models.yml
            orders_business_docs.md
```

Các đường dẫn là minh họa tổ chức dự án, không phải file đã tạo trong bài. YAML đặt cạnh model giúp review code và ý nghĩa cùng nhau. Có thể dùng tên/vị trí property khác trong các đường dẫn được dự án phân tích; tiền tố `_` không tạo một loại tài nguyên đặc biệt.

`name` dưới `models` phải là tên tài nguyên model đúng. Nó không phải một tên relation vật lý tùy ý, không dùng đường dẫn SQL và không tự đổi tên file/model. Nếu model có alias hoặc schema tùy chỉnh, mô tả vẫn cần gắn với đúng tài nguyên đã được dbt resolve.

### 5.2. Ví dụ mô tả model và cột

Giả sử fact công bố đúng các cột dưới đây. `amount_unit` là chuỗi `training_amount_unit` trong fixture và `input_snapshot_id` là S11; hệ thật phải lấy metadata tương ứng từ nguồn/control đã được xác nhận, không hard-code mọi run thành S11.

Ví dụ `_orders__models.yml`:

```yaml
version: 2

models:
  - name: fct_order_financials
    description: >-
      Một hàng là trạng thái hiện tại của một đơn checkout trong snapshot đầu vào đã chốt.
      Khóa đầy đủ là source_system và order_id. Model giữ COMPLETED, OPEN và CANCELLED,
      kể cả đơn chưa có capture. Giá trị net là gross trừ discount trong cùng amount_unit.
      Đây không phải bảng giao dịch thanh toán hoặc báo cáo doanh thu kế toán.
    columns:
      - name: source_system
        description: >-
          Namespace của nguồn cung cấp đơn hàng; bằng checkout trong fixture.
          Là một phần của khóa và điều kiện join khi ID có thể lặp giữa các nguồn.
      - name: order_id
        description: >-
          Danh tính ổn định của đơn trong source_system.
          Một order xuất hiện tối đa một hàng trong snapshot fact hiện tại,
          không phải một hàng cho mỗi lần thay đổi hoặc mỗi dòng hàng.
      - name: customer_id
        description: >-
          Khóa khách hàng do nguồn gán cho đơn, trong namespace phù hợp của nguồn.
          Null biểu thị chưa được gán trong contract fixture; không thay bằng một khách hàng đoán được.
      - name: order_created_date
        description: >-
          Ngày tạo đơn theo UTC, suy từ mốc nghiệp vụ do nguồn cung cấp.
          Dùng để nhóm mart minh họa; không phải ngày tải, ngày đổi trạng thái hoặc ngày capture.
      - name: order_status
        description: >-
          Trạng thái hiện tại của đơn theo nguồn đã chuẩn hóa.
          Miền của fixture là COMPLETED, OPEN và CANCELLED.
          CANCELLED vẫn có thể có captured_amount khác 0 và không bị xóa khỏi fact.
      - name: gross_order_amount
        description: >-
          Giá trị hàng của đơn trước discount, trong amount_unit.
          Fixture không gồm thuế, phí vận chuyển hoặc các khoản khác ngoài dữ kiện đã cho.
      - name: discount_amount
        description: >-
          Phần giảm giá được nguồn xác nhận cho cùng đơn, cùng đơn vị với gross.
          Bằng 0 nghĩa không có discount trong snapshot đầy đủ;
          không dùng 0 để che một giá trị nguồn chưa biết hoặc lỗi parse.
      - name: net_order_amount
        description: >-
          Giá trị sau discount của một đơn, bằng gross_order_amount trừ discount_amount.
          Không tự là tiền thực thu; có thể lớn hơn captured_amount khi chưa thu đủ.
      - name: captured_amount
        description: >-
          Tổng amount của các payment record CAPTURED đã xác nhận cho một đơn trong snapshot.
          FAILED không đóng góp. Không có capture trong S11 đầy đủ được biểu diễn bằng 0;
          CANCELLED không tự làm giá trị đã capture trở thành 0.
      - name: unpaid_net_amount
        description: >-
          Phần dương của net_order_amount trừ captured_amount, tính theo từng đơn.
          Trả 0 khi captured lớn hơn hoặc bằng net; không biểu diễn phần captured vượt.
          Đây là đại lượng số học của fixture, chưa bao gồm một mô hình công nợ hoặc hoàn tiền.
      - name: amount_unit
        description: >-
          Đơn vị chung cho các cột amount; bằng training_amount_unit trong bài học.
          Chỉ cộng các giá trị cùng đơn vị. Fixture không chỉ định loại tiền thật.
      - name: input_snapshot_id
        description: >-
          Tham chiếu phạm vi đầu vào đã được chốt, bằng S11 trong fixture.
          Không tự là timestamp cập nhật, chứng nhận chất lượng hoặc lịch sử mọi lần công bố.

  - name: mart_completed_orders_by_created_day
    description: >-
      Một hàng mỗi order_created_date UTC có đơn hiện tại COMPLETED trong phạm vi đã xử lý.
      Count và amount chỉ tính tập trạng thái đó từ fct_order_financials.
      Kết quả ngày cũ có thể đổi khi state đơn được sửa trong snapshot mới.
      Không diễn giải ngày này thành ngày capture hoặc doanh thu giao dịch.
    columns:
      - name: order_created_date
        description: Ngày tạo UTC của các đơn được nhóm, không phải ngày thực thi model.
      - name: completed_order_count
        description: Số đơn hiện tại COMPLETED trong ngày tạo và phạm vi input đã công bố.
      - name: completed_net_amount
        description: Tổng net_order_amount của các đơn hiện tại COMPLETED trong nhóm ngày.
      - name: completed_captured_amount
        description: >-
          Tổng captured_amount của cùng tập đơn COMPLETED trong nhóm ngày tạo.
          Không phải tổng mọi capture được thực hiện vào ngày đó.
```

YAML này mô tả ý định của các tài nguyên đã có SQL. Nó không tự tạo fact/mart, không tự thêm những cột được nêu vào SELECT và không đổi schema database để khớp description.

### 5.3. Tên cột phải khớp đầu ra thực tế

Một property cho `net_amount` không tự mô tả `net_order_amount` nếu model chỉ có tên thứ hai. Cột đổi tên mà YAML chưa đổi có thể làm catalog thiếu mô tả cho cột mới hoặc để metadata không còn khớp thực tế, tùy cách công cụ hiển thị/xác nhận.

Không dùng SELECT * ở một giao diện cần schema ổn định mà không đánh giá cột mới có thể chảy vào. Một cột mới từ intermediate chưa tự có định nghĩa đã được review trong model public.

Mô tả có thể tồn tại dù field chưa được dùng đúng trong SQL. Phải đối chiếu property, compiled/output schema và dữ liệu; không lấy YAML viết đẹp làm bằng chứng implementation khớp.

### 5.4. YAML block scalar giúp giữ văn bản dễ đọc

`>-` thường dùng để viết một đoạn dài trên nhiều dòng nguồn nhưng hiển thị như một đoạn văn. `|-` giữ các dòng xuống hàng, phù hợp khi cần checklist hoặc cấu trúc có dòng rõ. Chọn theo cách nội dung cần được đọc, không chỉ độ ngắn file.

Chuỗi ngắn có ký tự YAML đặc biệt như `:` hoặc `#` nên được quote đúng hoặc đặt trong block scalar. Nếu dùng một dòng như `description: Key: source/order` không được bảo vệ phù hợp, parser có thể hiểu khác dự định.

Dấu nháy của YAML và biểu thức Jinja là hai lớp. Dạng sau giữ lời gọi doc như một chuỗi property:

```yaml
description: "{{ doc('order_financials_overview') }}"
```

Không đặt key `description` trùng hai lần trong cùng mapping để giữ cả hai bản. Nó có thể bị parser từ chối hoặc chỉ còn một giá trị theo môi trường, không tạo hai đoạn tài liệu có thứ tự đáng tin cậy.

### 5.5. Metadata quản trị không nên giấu trong văn xuôi duy nhất

Những thuộc tính như owner, miền dữ liệu, mức nhạy cảm hoặc liên kết runbook có thể có một cơ chế metadata/group của dự án. Dùng cấu trúc được phiên bản/nền tảng hỗ trợ khi cần tìm kiếm hoặc tự động hóa theo các thuộc tính đó.

Trong description có thể giải thích trách nhiệm và nơi liên hệ, nhưng không tự điền tên người hoặc URL chưa được xác nhận. Một mục chưa có chủ sở hữu cần được theo dõi để bổ sung, không làm như đã có người chịu trách nhiệm bằng một giá trị giả.

Không trộn credential hoặc connection string có bí mật vào metadata tài liệu. Catalog và artifact có thể được nhiều người đọc hơn code chạy có quyền vào nguồn.

## 6. Docs block: tái sử dụng phần định nghĩa dài

### 6.1. Một Markdown file có thể chứa các block được gọi bằng doc

Ví dụ `models/marts/orders/orders_business_docs.md`:

```markdown
{% docs order_financials_overview %}

Một hàng là trạng thái hiện tại của một đơn checkout trong phạm vi đầu vào đã chốt.
Khóa là cặp `source_system`, `order_id`. Model giữ cả COMPLETED, OPEN và CANCELLED.

Các measure đều theo `amount_unit` và đã ở grain order. Khi join với line hoặc payment
chi tiết, chúng có thể lặp theo hàng con; không cộng trực tiếp measure order sau một join
làm đổi grain mà chưa có quy tắc tổng hợp phù hợp.

Gross trừ discount thành net. Captured là dữ kiện payment của snapshot, không tự trở
thành 0 khi order bị hủy. Unpaid net là phần dương của net trừ captured, không phải
mô hình kế toán đầy đủ hoặc chỉ số theo ngày capture.

{% enddocs %}

{% docs checkout_captured_concept %}

Captured chỉ nhận đóng góp từ payment record có trạng thái CAPTURED theo contract nguồn.
Các record FAILED không đóng góp. Nguồn payment cần được xác nhận đủ phạm vi trước khi
không thấy capture được diễn giải là amount 0.

Trạng thái order và trạng thái payment là hai dữ kiện khác nhau. Một order CANCELLED
có thể còn captured amount cần được phân tích bằng một quy trình nghiệp vụ khác.

{% enddocs %}

{% docs checkout_amount_unit %}

Các phép cộng hoặc so sánh amount cần cùng đơn vị theo contract.
Fixture dùng training_amount_unit; nó không chỉ định một loại tiền thật.
Nếu mô hình thực có nhiều đơn vị, thêm đơn vị vào grain hoặc dùng một quy tắc
chuyển đổi có nguồn gốc và phiên bản rõ trước khi tổng hợp.

{% enddocs %}
```

Tên docs block là định danh nội dung được gọi, không phải tên file Markdown. Đặt tên không nhập nhằng và quản lý nơi định nghĩa để tránh nhiều block cùng tên trong phạm vi dự án/package được sử dụng.

Markdown ngoài docs block không tự trở thành description của một model chỉ vì file nằm cạnh SQL. Muốn gắn nội dung vào model/cột, cần property gọi block tương ứng hoặc một cơ chế hiển thị được dự án hỗ trợ.

### 6.2. Tham chiếu block từ property

Có thể thay description inline của model bằng block overview:

```yaml
models:
  - name: fct_order_financials
    description: "{{ doc('order_financials_overview') }}"
    columns:
      - name: captured_amount
        description: >-
          Tổng amount CAPTURED theo một source/order trong snapshot fact.
          {{ doc('checkout_captured_concept') }}
      - name: amount_unit
        description: "{{ doc('checkout_amount_unit') }}"
```

Đây là ví dụ thay thế/tích hợp vào property file đầy đủ, không phải thêm một khai báo model trùng lặp bên cạnh bản ở mục 5. Khi thực hành, giữ một cấu trúc property có thẩm quyền cho tài nguyên.

Ở mart, nếu dùng cùng captured concept thì phải thêm ngữ cảnh aggregate:

```yaml
models:
  - name: mart_completed_orders_by_created_day
    columns:
      - name: completed_captured_amount
        description: >-
          Tổng captured_amount của các order hiện tại COMPLETED trong nhóm ngày tạo UTC.
          {{ doc('checkout_captured_concept') }}
```

Phần khái niệm chung có thể dùng lại; grain và điều kiện chọn của từng cột vẫn phải được viết rõ. Không sao chép nguyên description “theo một order” sang cột tổng ngày rồi gọi là tài liệu nhất quán.

### 6.3. Docs block giảm lặp, không phải nơi che mọi semantics

Một block generic “đây là amount” ít giá trị dù được dùng ở hai mươi cột. Phần dùng chung nên thật sự cùng khái niệm, như trạng thái payment đóng góp hoặc chính sách đơn vị, còn công thức và grain tại mỗi consumer phải được giữ nhìn thấy.

Đổi block dùng chung có thể đổi tài liệu của nhiều model mà SQL không đổi. Điều đó có thể là sửa mô tả lỗi hoặc một thay contract; cần review tác động thay vì coi Markdown không ảnh hưởng người dùng.

Nếu một block được gọi mà tên không tồn tại, dự án có thể báo lỗi khi xử lý/generate tương ứng. Một block không được gọi thì có thể không xuất hiện ở nơi người dùng cần đọc, dù bản thân Markdown đúng cú pháp.

### 6.4. Không dùng tài liệu để chạy logic thay model

`doc()` tham chiếu nội dung mô tả. Nó không tạo quan hệ dữ liệu như ref, không nạp một bảng và không kiểm công thức net.

Tài liệu có thể chứa SQL mẫu cho người đọc, nhưng query mẫu không tự được thực thi như test. Nếu muốn cưỡng chế một bất biến, tạo kiểm tra hoặc contract/constraint có phạm vi hỗ trợ rõ, rồi liên kết bằng chứng với mô tả.

Không nhúng một thủ tục có tác động vào macro được gọi từ tài liệu mà người review nghĩ chỉ render text. Cần hiểu code dự án/dependency và quyền của công việc tạo tài liệu, như với các bước biên dịch khác.

## 7. Mô tả source để hiểu ranh giới dữ liệu đầu vào

Một property source minh họa:

```yaml
version: 2

sources:
  - name: checkout
    schema: raw_checkout_lab
    description: >-
      Dữ liệu checkout do đường thu thập cung cấp cho môi trường thử.
      Source declaration đặt tên và metadata, không tự thực hiện ingestion.
    tables:
      - name: orders_current
        description: >-
          Một hàng trạng thái hiện tại của mỗi order theo source contract.
          S11 là input snapshot được dùng trong fixture, không phải mọi lần đọc
          relation này đều mặc định đã cố định ở S11.
        columns:
          - name: order_id
            description: Khóa đơn trong namespace checkout của nguồn.
          - name: status
            description: Trạng thái hiện tại do nguồn cung cấp trước bước chuẩn hóa.
```

Tên schema là ví dụ, không có nghĩa nguồn thật đang tồn tại ở đó. Khi triển khai, source/database/schema/identifier phải được resolve đúng môi trường và có quyền đọc phù hợp.

Source description cần phân biệt current-state với change log và raw delivery. Nếu nguồn bị overwrite, không hứa có thể lấy lại mọi trạng thái quá khứ chỉ nhờ nó được khai báo trong dbt.

Nếu tài liệu có nói độ mới hoặc phạm vi đầy đủ, liên kết tới cơ chế đo/metadata thực khi được cung cấp. Không dùng một description “cập nhật hàng giờ” thay kiểm tiến độ nguồn hoặc watermark của từng stage.
## 8. Viết tài liệu nghiệp vụ cho metric

### 8.1. Một trang metric cần nói rõ tập được tính

Có thể viết phần nghiệp vụ như sau, rồi gắn bằng docs block hoặc một trang được catalog/liên kết hỗ trợ:

```markdown
{% docs completed_orders_metric %}

## Đơn hoàn tất theo ngày tạo UTC

Metric mô tả trạng thái hiện tại của các đơn có order_status = COMPLETED
trong input coverage của bản fact được công bố.

- Một đơn được nhận diện bằng source_system và order_id.
- Nhóm ngày là order_created_date theo UTC.
- completed_order_count là số đơn trong tập được chọn.
- completed_net_amount là tổng net_order_amount của cùng tập đó.
- completed_captured_amount là tổng captured_amount gắn với các đơn đó.

Ngày nhóm không phải ngày khoản capture xảy ra. Một order bị đổi trạng thái trong
snapshot mới có thể làm metric của ngày tạo cũ thay đổi.

Model giữ các đơn OPEN và CANCELLED ở fact để phục vụ các nhu cầu khác, nhưng metric
này không tính chúng. Các amount chỉ được cộng trong cùng amount_unit.

Fixture không có thuế, phí, hoàn tiền hoặc đầy đủ quy tắc ghi nhận kế toán.
Tên metric không được diễn giải thành doanh thu thực thu nếu chưa có một định nghĩa
và nguồn dữ liệu riêng đủ để xác nhận điều đó.

{% enddocs %}
```

Heading bên trong docs block là nội dung hiển thị, không thay tên định danh block. Có thể gọi block trong description mart hoặc gắn liên kết được môi trường cho phép; không tự suy từ tên file rằng người đọc sẽ thấy nó trên trang model.

Trang metric nên có chủ sở hữu, lịch làm mới, trạng thái hoàn tất và các liên kết điều tra khi tổ chức cung cấp dữ kiện. Fixture chỉ có S11 và không có SLA thực, nên không điền một lời hứa cập nhật mỗi giờ như thể đã được cấu hình.

### 8.2. Ví dụ truy vấn giúp kiểm cách sử dụng

Query minh họa tạo metric:

```sql
SELECT
    order_created_date,
    COUNT(*) AS completed_order_count,
    SUM(net_order_amount) AS completed_net_amount,
    SUM(captured_amount) AS completed_captured_amount
FROM {{ ref('fct_order_financials') }}
WHERE order_status = 'COMPLETED'
GROUP BY order_created_date
```

Tài liệu cần nói ref là cú pháp dbt, không phải SQL được một công cụ BI bất kỳ tự xử lý. Consumer ngoài dbt phải dùng relation/view được nền tảng công bố đúng quyền và tên môi trường.

Query bắt đầu từ fact đã có grain một order. Nếu trước SUM người dùng join trực tiếp với nhiều line, measure order có thể lặp. Một ví dụ dùng đúng nên giữ grain hoặc tổng hợp phía chi tiết về grain phù hợp trước join.

Với contract chỉ phát nhóm có đóng góp, không có hàng ngày 02-05 trong mart COMPLETED của S11. Nếu dashboard cần một hàng 0 mỗi ngày, phải có calendar/group spine và chính sách dữ liệu rỗng được thiết kế; không thêm vào description một hàng mà SQL không tạo.

### 8.3. Tự đối chiếu số liệu và ngữ nghĩa

Fact S11 có:

| Nhóm | Count order | Gross | Discount | Net | Captured | Unpaid net |
|---|---:|---:|---:|---:|---:|---:|
| COMPLETED | 1 | 150 | 10 | 140 | 140 | 0 |
| CANCELLED | 1 | 90 | 0 | 90 | 90 | 0 |
| OPEN | 2 | 90 | 5 | 85 | 40 | 45 |
| Toàn fact | 4 | 330 | 15 | 315 | 270 | 45 |

Order O403 có unpaid net `55 - 40 = 15`; O404 có `30 - 0 = 30`. Tổng unpaid net là 45.

Mart COMPLETED theo ngày tạo chỉ có:

| Ngày UTC | Completed order count | Completed net amount | Completed captured amount |
|---|---:|---:|---:|
| 2026-05-01 | 1 | 140 | 140 |

Số captured 270 toàn fact khác 140 của mart vì tập order khác nhau. Phần 90 của CANCELLED và 40 của OPEN không nằm trong metric COMPLETED, nhưng vẫn có ý nghĩa trong fact và không bị xóa để làm hai tổng bằng nhau.

Các con số là expected suy từ dữ kiện, không phải kết quả job đã chạy. Tài liệu thực hành nên ghi actual và input snapshot quan sát được khi thực hiện kiểm chứng.

### 8.4. Ghi giới hạn của ví dụ thay vì bịa dữ liệu cần để trả lời

Bảng có ngày tạo đơn nhưng không có capture timestamp, nên không đủ để tính tiền capture theo ngày thanh toán. Bảng có captured nhưng không có refund, nên không tự cho tiền thu ròng sau hoàn.

Một trang tài liệu tốt có thể nói “không thể trả lời câu hỏi này từ model hiện tại” và chỉ ra nguồn/measure còn cần. Không dùng ngày tạo thay ngày capture hoặc lấy captured trừ một số đoán được chỉ để trả ra một báo cáo.

Khi phát sinh nhu cầu mới, có thể mở rộng hoặc tạo model khác với grain và thời gian phù hợp. Cập nhật docs, tests và consumer cùng thay đổi đó, không chỉ thêm một đoạn giải thích ở wiki mà không có dữ liệu hỗ trợ.

## 9. Tạo và xem tài liệu của dự án

### 9.1. Tạo tài liệu trong môi trường đã cấu hình

Ví dụ với quy trình tài liệu dbt Core tương ứng trong môi trường thử:

```shell
dbt docs generate --target dev
```

Đây là lệnh để người thực hành dùng sau khi dự án, adapter, profile và quyền đã hợp lệ, không phải thao tác đã chạy trong bài. Việc tạo tài liệu có thể xử lý/biên dịch dự án và truy vấn metadata catalog của nền tảng theo chế độ/cấu hình sử dụng.

Không giả định nó là một thao tác chỉ đọc Markdown cục bộ không có kết nối. Code Jinja/macro của dự án và dependency cần được hiểu, credential/target cần đúng phạm vi như các công việc dự án khác.

Đồng thời, docs generate không thay run/build để materialize các model hay thực thi mọi data test. Relation chưa được tạo, source chưa có hoặc quyền metadata thiếu có thể làm catalog thiếu thông tin hoặc bước tạo tài liệu không hoàn tất theo ý định.

### 9.2. Xem bộ tài liệu đã sinh

Một cách xem cục bộ khi môi trường cung cấp cơ chế đó:

```shell
dbt docs serve --port 8080
```

Cổng chỉ là giá trị ví dụ cần còn khả dụng. Bước serve hiển thị các artifact tài liệu đã được tạo ở vị trí được cấu hình; nó không tự làm mới toàn bộ catalog, nguồn hoặc output model mỗi khi người dùng mở trang.

Trong một nền tảng được quản lý, tài liệu có thể được công bố qua giao diện/cơ chế khác. Cần xác định nơi người dùng thật sự đọc và bản artifact nào đang được hiển thị, thay vì giữ hai bộ docs khác nhau mà cả hai đều được gọi là mới nhất.

### 9.3. Metadata dự án và catalog có nguồn gốc khác nhau

Ở một quy trình thông dụng, các artifact như manifest mô tả tài nguyên, phụ thuộc và thông tin dự án; catalog bổ sung metadata relation/cột mà công việc tạo docs thu được từ nền tảng. Giao diện tài liệu kết hợp các dữ kiện đó theo cơ chế của môi trường.

Description trong YAML là ý định do dự án khai báo. Metadata cột thực tế là điều quan sát được ở target tại lúc thu thập. Hai bên có thể khác khi chưa chạy model mới hoặc khi relation bị sửa bên ngoài dbt.

Không ghép artifact của code mới với catalog cũ mà không ghi rõ, rồi coi schema và mô tả đã được kiểm chứng cùng một lần. Lưu run/invocation, code revision, target và reference artifact nếu cần review/audit.

Artifact tài liệu không tự chứa mọi hàng source/fact, không tự là snapshot dữ liệu hoàn chỉnh và không tự chứng minh test nghiệp vụ đã chạy pass.

### 9.4. Kiểm tra nội dung đã render

Sau khi tạo tài liệu trong môi trường thật, nên xem:

```text
Description model có xuất hiện đúng tài nguyên không?
Các cột công khai có đúng tên và mô tả không?
Docs block có được resolve, xuống dòng/bảng/code có dễ đọc không?
Source/ref và lineage có đúng nhánh dữ liệu mong muốn không?
Schema/catalog có tương ứng target và code đang review không?
Các liên kết thực sự dùng được và không chứa thông tin bí mật không?
```

Một file YAML parse được không đảm bảo người đọc thấy đoạn văn dễ hiểu. Một block rất dài lặp trên nhiều cột có thể làm trang khó sử dụng dù đúng kỹ thuật; tách khái niệm chung với ngữ cảnh cấp cột thường dễ đọc hơn.

Các bước trên là tiêu chí kiểm chứng được đề xuất. Bài không tạo site, mở trình duyệt hoặc báo giao diện docs của một dự án thật đã được xem.

## 10. persist_docs: đưa mô tả tới metadata của nền tảng

### 10.1. Catalog dbt và comment ở database khác nhau

Người dùng có thể xem relation bằng SQL client hoặc catalog nền tảng mà không mở tài liệu dbt. Khi adapter/nền tảng hỗ trợ, `persist_docs` có thể đưa mô tả relation/cột tới metadata của đích.

Cấu hình minh họa theo project giả định `commerce_analytics`:

```yaml
models:
  commerce_analytics:
    marts:
      +persist_docs:
        relation: true
        columns: true
```

Cần ghép vào dbt_project.yml đúng namespace và thư mục đang dùng, không tạo thêm một block models trùng rồi làm mất cấu hình cũ. Xác nhận adapter/materialization có hỗ trợ, quyền thay metadata và tên relation/cột hiệu lực.

Mô tả được persist khi tài nguyên đi qua vòng đời thực thi tương ứng được cấu hình. Chỉ chạy docs serve không tự cập nhật comment ở database. Ngược lại, comment database đổi bởi công cụ khác không tự sửa file YAML có thẩm quyền của dự án.

### 10.2. Giới hạn định dạng và quyền

Nơi lưu comment có thể có giới hạn độ dài/định dạng khác giao diện docs. Markdown nhiều heading hoặc bảng dài không nhất thiết hiển thị giống nhau ở SQL client. Nếu cần, giữ mô tả cột ngắn ở tài nguyên và một định nghĩa chi tiết được liên kết trong tài liệu phù hợp.

Persist docs không tự tạo GRANT/ACL, không giảm độ nhạy cảm của relation và không biến private model thành một hàng rào quyền SQL. Nó chỉ là một đường công bố metadata trong phạm vi nền tảng hỗ trợ.

Tên cột có quoted/case-sensitive identifier cần khớp thực tế để comment gắn đúng. Không coi comment tồn tại trên một cột gần giống là tài liệu đã được nối đúng với model đang dùng.

### 10.3. Có một nguồn chỉnh sửa có thẩm quyền

Nếu đội dùng property YAML/docs block làm nguồn mô tả, các thay đổi comment trực tiếp trên database cần được quản lý để không bị mất hoặc tạo mâu thuẫn ở lần chạy sau.

Không bắt mọi metadata vận hành biến động từng phút nằm trong description tĩnh. Độ mới hiện tại, snapshot đang phục vụ và trạng thái chất lượng nên tới từ hệ theo dõi có reference/định nghĩa rõ, rồi được liên kết hoặc hiển thị theo cơ chế phù hợp.

Description có thể nói cách đo và nơi xem actual. Không hard-code “dữ liệu đã mới tới hôm nay” vào Markdown rồi để nó trở thành sai ngay sau lần tài liệu được tạo.

## 11. Tài liệu hóa chất lượng và mức phục vụ

### 11.1. Liên kết cam kết với bằng chứng

Với fixture, những điều có thể kiểm chứng gồm key source/order không null/không trùng, `net = gross - discount`, các miền giá trị theo hợp đồng, tập order được giữ và metric COMPLETED khớp tập fact đã chọn.

Tài liệu nên mô tả các điều kiện quan trọng và nơi xem kết quả kiểm tra khi môi trường có thông tin đó. Không viết “bảng đã sạch” chỉ vì trong project có một file test chưa được chọn/chạy.

Test fail, warn, error và skipped không có cùng ý nghĩa. Nếu một quality gate chặn công bố, mô tả hành vi đó cùng trạng thái/độ mới bản đang phục vụ; đừng để người dùng chỉ thấy một catalog đẹp mà không biết snapshot mới chưa phát hành.

### 11.2. Mô tả freshness khác lời hứa completeness

Một timestamp mới nhất trong nguồn có thể cho biết đã có dữ liệu mới nhận, chưa chứng minh nguồn gửi đủ mọi order hoặc capture trước mốc đó. Một run thành công cũng chưa chứng minh mart mà consumer đọc đã được chuyển sang bản mới.

Tách tài liệu cho:

```text
Nhịp dự kiến:
    khi nào workflow được lên lịch, nếu đã có cam kết thật.

Input coverage:
    snapshot hoặc biên nguồn mà một bản kết quả đại diện.

Publication:
    bản nào đã được phép phục vụ và lúc nào.

Chính sách sửa:
    late data hoặc bản sửa state có thể thay các ngày quá khứ ra sao.
```

Trong bài chỉ biết S11, không có lịch hay SLA thật. Không lấy ngày dữ liệu 2026-05-01/02 làm thời điểm job đã chạy hoặc lấy thời gian người học đọc bài làm publication time.

### 11.3. Công bố giới hạn mà người dùng cần biết

Có thể nêu rõ model hiện không có refund/capture timestamp nên không trả lời được những metric cần chúng. Đây là thông tin giúp chọn đúng model, không phải một cảnh báo chung về mọi rủi ro có thể tưởng tượng.

Nếu lịch sử source bị hạn chế hoặc một thuộc tính chỉ có từ một schema version, ghi phạm vi đó. Không đánh dấu giá trị chưa biết như 0 để description có thể tuyên bố coverage đầy đủ.

Một bảng sơ bộ trên phần dữ liệu hợp lệ cần tên/trạng thái và denominator rõ. Không dùng cùng description với bảng được cam kết đầy đủ nếu cách xử lý hàng lỗi khác nhau.

## 12. Giữ mô tả đi cùng thay đổi model

### 12.1. Review code, schema và ý nghĩa trong cùng thay đổi

Đổi net formula, đổi ngày nhóm hoặc thêm bộ lọc trạng thái cần xem description, docs block, query mẫu, expected và consumer. Một diff chỉ đổi SQL có thể để tài liệu mô tả behavior cũ dù output schema vẫn hợp lệ.

Ngược lại, đổi description từ gross sang net không tự sửa implementation. Đừng dùng sửa văn bản để hợp thức hóa một output sai thay vì xác định contract đúng và làm code/kiểm chứng khớp với nó.

Nếu chỉ sửa lỗi chính tả hoặc giải thích rõ hơn cùng contract, không cần tạo ra một thay đổi semantics giả. Ghi đúng phạm vi thay đổi để reviewer biết có cần backfill hoặc điều chỉnh consumer hay không.

### 12.2. Giao diện version cần tài liệu version tương ứng

Khi model có nhiều version public, mỗi version cần schema và định nghĩa measure thực sự của nó. V1 dùng order_amount mang nghĩa gross và v2 dùng net không nên cùng trỏ vào một block nói “amount là tổng tiền” mà không thể phân biệt.

Một block chung chỉ nên chứa khái niệm thật sự giữ nguyên. Các mô tả đổi về tên, công thức, grain hoặc phạm vi giữ trạng thái cần được gắn đúng version.

Ref không pin có thể theo latest được khai báo, còn query BI hard-code relation có vòng đời khác. Tài liệu chuyển version cần nói consumer nào được chuyển và giao diện vật lý nào đang được phục vụ; thay latest không tự sửa mọi query ngoài dbt.

### 12.3. Đừng để nhiều nơi cùng định nghĩa một metric khác nhau

Có thể có YAML, docs block, semantic layer, wiki và dashboard tooltip cùng mô tả metric. Xác định nơi sở hữu định nghĩa và cơ chế đồng bộ/liên kết để tránh một nơi nói theo ngày tạo, nơi khác nói theo ngày thu.

Không cần sao chép nguyên toàn bộ trang nghiệp vụ vào mọi description cột. Dùng mô tả cục bộ đủ hiểu và liên kết/block khái niệm chung có thẩm quyền.

Khi không có công cụ tự đồng bộ, đưa các nơi consumer quan trọng dùng vào checklist review của thay đổi semantics. Một dòng doc trong repository không tự sửa tooltip đã được sao chép trước đó.

### 12.4. Phạm vi lineage có giới hạn

Ref/source thể hiện phụ thuộc kỹ thuật được dự án khai báo. Chúng không tự liệt kê mọi bảng export, query SQL ngoài dự án hoặc người dùng đã copy kết quả.

Tài liệu consumer và inventory truy cập nếu có giúp đánh giá thay đổi. Không tuyên bố không có ai dùng model chỉ vì chưa thấy node downstream trong DAG.

Khi dừng một model, cập nhật tài liệu, lịch làm mới, relation/view public và chính sách quyền theo quy trình. Một bảng cũ còn tồn tại nhưng stale có thể tiếp tục được query như thể vẫn được hỗ trợ nếu vòng đời không được ghi rõ.
## 13. Review tài liệu bằng câu hỏi của người dùng

Một lần review có thể đi từ các câu hỏi thực tế thay vì chỉ kiểm mọi cột đã có một câu mô tả:

| Câu hỏi | Bằng chứng trong ví dụ |
|---|---|
| Tôi đếm gì khi COUNT(*) trên fact? | Một source/order hiện tại; bốn order trong S11 |
| ID có duy nhất xuyên nguồn không? | Key đầy đủ gồm source_system và order_id |
| Vì sao CANCELLED vẫn có captured90? | Order status không tự đảo một capture đã ghi; chưa có dữ kiện refund |
| Null customer và captured0 có giống nhau không? | Chưa gán khách khác không có capture trong snapshot đầy đủ |
| SUM(net) có phải doanh thu thực thu không? | Không được suy từ fixture; metric phải theo contract cụ thể |
| Ngày mart là ngày nào? | Ngày tạo order UTC, không phải ngày capture hoặc ngày chạy |
| Tài liệu nói unique thì có bị cưỡng chế không? | Cần data test/constraint thực; description chỉ nêu hợp đồng |
| Catalog có phải lịch sử mọi kết quả không? | Cần snapshot/publication history riêng để tái hiện dữ liệu cũ |

Nếu không tìm được câu trả lời hoặc các nơi trả lời khác nhau, tài liệu chưa đủ để dùng model an toàn theo mục đích đó. Sửa định nghĩa hoặc liên kết dữ kiện còn thiếu, không chỉ thêm nhiều từ vào description.

### 13.1. Kiểm tra tên, công thức và ví dụ cùng một nghĩa

Trong S11, gross tổng330, discount15, net315, captured270 và unpaid45. Metric COMPLETED chỉ có net140/captured140 của ngày tạo 01-05. Một ví dụ vô tình dùng captured270 rồi gọi là completed amount đã trái phần mô tả dù câu SQL không lỗi.

Một kiểm tra có ý nghĩa là yêu cầu người đọc tính một ví dụ từ dữ kiện và so với contract, thay vì chỉ nhận xét văn bản có đủ thuật ngữ. Expected nhỏ giúp phát hiện sự nhập nhằng giữa gross/net/captured và giữa toàn fact với một subset metric.

Không cần tự động hóa mọi câu description thành test. Ưu tiên các bất biến có tác động và có thể đánh giá đúng trên input cụ thể; phần tài liệu còn giúp giải thích những giới hạn mà SQL không thể tự quyết định.

### 13.2. Kiểm tra nội dung và quyền của bộ tài liệu công bố

Tên schema, source path hoặc owner metadata có thể là thông tin nội bộ. Tài liệu cần phù hợp người đọc được cho phép, đặc biệt khi dùng một site hoặc artifact có thể chia sẻ rộng hơn kho mã nguồn.

Không đưa ví dụ chứa credential thật, dữ liệu cá nhân không cần thiết hoặc payload sản xuất chỉ để mô tả cột dễ hình dung. Dùng fixture giả định như bài hoặc dữ liệu thử đã được phép sử dụng.

Cơ chế serve/publication không tự quyết định ai được đọc. Kiểm quyền truy cập và nơi lưu artifact theo ranh giới thông tin của môi trường, cùng cách dọn bản cũ khi cần.

Các mục review và kiểm chứng ở bài là tiêu chí cho người thực hành, không phải báo cáo rằng một site dbt thật đã được tạo hoặc một vòng kiểm tra nội dung đã chạy.

## 14. Bài tập củng cố

Dùng đúng S11 và hai model đã định nghĩa. Không tự bổ sung capture timestamp, refund hoặc SLA chưa có trong dữ kiện.

### Bài 1: Grain trước description cột

Hãy viết hai câu mở đầu cho description fact, nêu grain, key đầy đủ và tập status. Vì sao một câu “bảng đơn hàng chuẩn” không đủ giúp người dùng biết COUNT(*) hoặc SUM sau join có ý nghĩa gì?

### Bài 2: Công thức và đơn vị

Tính gross/net/captured/unpaid toàn fact và metric COMPLETED theo ngày tạo. Những cột nào có thể bị hiểu sai nếu chỉ ghi “số tiền”? Vì sao không đổi captured của O402 về 0 hoặc gọi net315 là tiền thực thu từ dữ kiện này?

### Bài 3: Null và 0

Mô tả customer_id null của O404 và captured_amount0 của nó. Điều kiện nào cho phép diễn giải captured0 là không có capture trong fixture? Nếu source payment chưa tải đủ, có được giữ cùng lời mô tả như thể 0 đã được xác nhận không?

### Bài 4: Property YAML và docs block

Description trong YAML có tự tạo cột, test hoặc quyền đọc không? Tên trong `doc('...')` trỏ tới tên file Markdown hay docs block? Nếu dùng captured concept cho cả fact và mart, phần ngữ cảnh nào vẫn phải viết riêng?

### Bài 5: Ngày nhóm và lịch sử

Có thể dùng order_created_date để tính capture theo ngày thanh toán không? Nếu trạng thái một order đổi trong snapshot mới, metric ngày tạo cũ có thể đổi không? Cần dữ liệu/metadata gì để tái hiện bản báo cáo đã công bố trước đó?

### Bài 6: Generate, serve và persist

Phân biệt mục đích docs generate, docs serve và persist_docs. Chạy serve có tự làm mới model hoặc comment database không? Tạo catalog mới có tự chứng minh data tests đã đạt hoặc nguồn đủ không?

### Bài 7: Tài liệu và implementation lệch nhau

SQL đổi net thành một công thức khác nhưng YAML vẫn nói gross trừ discount. Hoặc chỉ YAML đổi nghĩa mà SQL giữ nguyên. Vì sao cả hai cần được review như một vấn đề contract? Model schema contract có tự phát hiện mọi thay đổi semantics này không?

### Bài 8: Review một bản công bố

Một người đưa manifest code mới, catalog của target cũ và dòng “dữ liệu cập nhật hàng giờ” chưa có lịch/đo lường xác nhận. Những bằng chứng nào cần bổ sung hoặc chỉnh lại trước khi gọi tài liệu và độ mới model đã được xác nhận?

## 15. Tự đối chiếu

**Bài 1.** Có thể viết: “Một hàng là trạng thái hiện tại của một đơn checkout trong input snapshot đã chốt. Khóa là source_system/order_id; fact giữ COMPLETED, OPEN và CANCELLED, kể cả đơn chưa có capture.” Một tên chung không cho biết lịch sử hay hiện tại, namespace hoặc phía nhiều hàng có thể làm order amount lặp khi join.

**Bài 2.** Gross330, discount15, net315, captured270 và unpaid45 trên toàn fact. COMPLETED chỉ O401 ở ngày01-05, count1/net140/captured140. Gross, net và captured có công thức/tập đóng góp khác nhau. O402 CANCELLED vẫn có capture90 theo dữ kiện, chưa có refund để đảo nó; net là giá trị sau discount, không tự là tiền thu thực tế hoặc doanh thu kế toán.

**Bài 3.** Customer null là chưa gán khách theo contract nguồn; captured0 là không có capture được xác nhận trong S11 đầy đủ. Khi nguồn chưa đủ, không thấy payment có thể chỉ là chưa nhận dữ liệu. Cần readiness/coverage hoặc cờ chưa biết và chính sách khác, không hứa 0 cuối cùng bằng một đoạn mô tả tĩnh.

**Bài 4.** Description chỉ mô tả; cột/kiểm tra/quyền là các cơ chế khác. Doc gọi định danh docs block, không tự lấy mọi text của file. Concept CAPTURED có thể dùng chung, nhưng fact phải nói theo một order, còn mart phải nói tổng của tập order COMPLETED trong nhóm ngày tạo. Không tái sử dụng một mô tả làm mất grain.

**Bài 5.** Không có capture timestamp nên không đủ để nhóm ngày thu. Metric current-state theo ngày tạo có thể thay lịch sử ngày cũ khi state mới tới. Muốn tái hiện bản đã công bố cần snapshot/publication history hoặc dữ liệu và metadata đủ để dựng đúng bản input/logic/reference khi đó; description hiện tại không tự giữ các bản kết quả cũ.

**Bài 6.** Generate xử lý dự án và thu/generate metadata tài liệu theo chế độ cấu hình; serve hiển thị artifact đã có; persist docs đưa mô tả tới metadata relation/cột khi adapter và vòng đời thực thi hỗ trợ. Serve không thay run/test hay cập nhật comment. Catalog mới không tự là kết quả test hoặc chứng nhận completeness của nguồn.

**Bài 7.** Một bên là lời cam kết, một bên là behavior; lệch nhau khiến consumer dùng sai dù query vẫn chạy. Cần xác định semantics đúng, cập nhật SQL/docs/expected và phạm vi dữ liệu/consumer liên quan. Schema contract có thể giữ nguyên tên/kiểu nên không tự phát hiện đổi công thức hoặc tập status; semantic tests và review vẫn cần.

**Bài 8.** Cần artifact/candidate của đúng code/invocation, target/schema hiện được đọc và metadata catalog tương ứng. Cần lịch/mức phục vụ thực sự được xác nhận, input coverage, kết quả test/cổng công bố và độ mới bản đang phục vụ. Nếu chưa có dữ kiện, ghi chưa xác nhận thay vì bịa SLA hoặc trộn artifact khác mốc thành một bằng chứng.

## 16. Hồ sơ tài liệu có thể review

Một model dùng trong nghiệp vụ nên có một bộ mô tả liên kết được với implementation:

```text
Danh tính và grain:
    model logic, key đầy đủ, một hàng đại diện cho gì
    current state, lịch sử hoặc snapshot được phân biệt rõ

Phạm vi:
    source và tập trạng thái/thực thể được giữ
    input coverage, phần thiếu hoặc chưa được giải quyết

Cột và metric:
    tên, công thức, đơn vị, miền giá trị và null/0
    ngày/timezone, điều kiện lọc và grain của phép tổng hợp
    ví dụ tính đúng cùng giới hạn câu hỏi không được nguồn hỗ trợ

Khai báo:
    property YAML gắn đúng model/cột
    docs block có tên ổn định, phần dùng chung không che ngữ cảnh
    source/ref và metadata hiển thị đúng tài nguyên

Bằng chứng:
    expected, actual và kiểm tra có ý nghĩa theo đúng snapshot
    artifact docs/catalog cùng code/target và bản được công bố

Vòng đời:
    chủ sở hữu thật, nơi liên hệ và quy trình thay contract
    thay đổi version, consumer và lịch sử công bố khi có
```

Tài liệu của S11 giúp người dùng phân biệt bốn order toàn fact với một order COMPLETED trong mart, gross330 với net315 và captured270 với captured140 của metric. Nó cũng giải thích vì sao null customer, captured0 và không có capture timestamp là ba điều kiện thông tin khác nhau.

Một mô tả tốt gắn tên trường với ý nghĩa, phạm vi và cách sử dụng có thể kiểm chứng. Property YAML giúp tìm nội dung ngay tại model/cột; docs block giữ phần nghiệp vụ dài nhất quán; vòng review và công bố giữ tài liệu cùng nhịp với dữ liệu mà người dùng thực sự đọc.