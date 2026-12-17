# Quản lý package, phiên bản và tính tương thích của adapter

Một thay đổi trong dự án dbt có thể đến từ SQL của model, macro trong package, phiên bản bộ máy thực thi hoặc adapter kết nối tới nền tảng dữ liệu. Giữ nguyên file model chưa chắc giữ nguyên SQL được biên dịch và kết quả nghiệp vụ nếu một phụ thuộc bên dưới đã đổi.

Quản lý phiên bản vì thế cần đi xa hơn việc ghi một số version trong YAML. Cần xác định thành phần nào được cài ở đâu, quan hệ phụ thuộc nào đã được giải quyết, adapter hỗ trợ những khả năng nào và bằng chứng nào cho phép nâng cấp mà không làm sai dữ liệu.

Bài học tập trung vào dự án model SQL chạy bằng dbt Core CLI trong một môi trường đã được quản lý. Những môi trường thực thi dbt khác có thể có cách cấp runtime, adapter và dependency riêng; không áp nguyên thao tác cài đặt của một môi trường sang môi trường khác. Các tên package nội bộ, cấu hình và dữ kiện minh họa là tài liệu học tập; bài không cài package, chạy dbt hoặc xác nhận một bộ phiên bản thực tế.

## 1. Tách các nhóm phụ thuộc

### 1.1. Runtime, adapter và package dự án khác nhau

| Thành phần | Vai trò | Nơi quản lý điển hình trong phạm vi bài |
|---|---|---|
| dbt Core | Phân tích dự án, biên dịch và điều phối thực thi tài nguyên | Môi trường thực thi được cài hoặc image đã chốt |
| Adapter | Kết nối, xử lý relation và hiện thực hành vi phù hợp nền tảng | Môi trường thực thi và các thư viện adapter phụ thuộc |
| Driver/thư viện kết nối | Giao tiếp với dịch vụ/database theo adapter | Dependency của môi trường thực thi |
| dbt package dự án | Macro, test hoặc tài nguyên dự án có thể tái sử dụng | Khai báo dependency và bước giải quyết/nạp package của dbt |
| Nền tảng dữ liệu | Thực thi SQL, lưu trữ và cung cấp giao thức dữ liệu | Dịch vụ/database, cấu hình và quyền thực tế |

Một package macro không phải adapter chỉ vì có đoạn SQL riêng cho một nền tảng. Một adapter cũng không được cài chỉ vì tên của nó xuất hiện trong một file package SQL/Jinja của dự án.

Trong môi trường Core CLI được quản lý bằng Python, các distribution runtime/adapter/driver có đồ thị dependency của trình cài môi trường. Các dbt package của dự án có một cơ chế dependency khác. Cần quản lý cả hai, không dùng lockfile của một phía để tuyên bố phía còn lại đã được cố định.

### 1.2. Vai trò của adapter

Với model SQL, adapter giúp dbt làm việc với nền tảng: tạo tên/quan hệ, truy vấn metadata, sinh hoặc thực hiện thao tác materialization và xử lý các khác biệt cần thiết của hệ đích.

Adapter không biến mọi SQL thành ngôn ngữ chung chạy giống nhau trên mọi database. Một hàm thời gian, phép chia số, cách xử lý identifier hoặc câu lệnh MERGE vẫn có thể phụ thuộc dialect và khả năng engine.

Các tính năng cũng không chỉ là một thuộc tính yes/no của “có adapter”. Cần xác nhận loại tài nguyên, materialization, incremental strategy, schema change và hành vi transaction mà dự án sử dụng có được hỗ trợ trong tổ hợp cụ thể hay không.

### 1.3. Hai version không bắt buộc bằng nhau mới là tương thích

Không suy ra runtime và adapter tương thích chỉ vì cùng major/minor hoặc không tương thích chỉ vì số phiên bản khác nhau. Chính các ràng buộc dependency và hợp đồng hỗ trợ của từng thành phần quyết định tập có thể dùng.

Cài đặt giải quyết được dependency là điều kiện cần để chạy môi trường, chưa chứng minh tính năng hoặc kết quả của dự án đạt. Một adapter có thể kết nối được nhưng một incremental strategy dự án dùng không được hỗ trợ như mong đợi.

Cũng không coi “đã từng chạy thành công trên adapter khác” là bằng chứng cho adapter đang dùng. Cần một ma trận phạm vi và kiểm chứng trên đúng nền tảng.

## 2. Package tái sử dụng những gì?

### 2.1. Macro và tài nguyên có tên

Package có thể cung cấp macro tạo biểu thức SQL, test dùng lại, model hoặc các tài nguyên khác trong phạm vi mà dự án và phiên bản môi trường hỗ trợ.

Namespace giúp gọi đúng macro, chẳng hạn:

```sql
{{ company_rules.nonnegative_amount_predicate('amount') }}
```

`company_rules` trong bài là package nội bộ giả định. Chuỗi `'amount'` là biểu thức SQL do người phát triển dự án kiểm soát, không phải dữ liệu đầu vào tùy ý từ người dùng được nối thẳng vào SQL.

Package giúp nhiều model dùng chung một hợp đồng. Đổi macro chung cũng có thể làm nhiều model thay SQL dù từng file model không đổi. Cần xem consumer và compiled SQL khi cập nhật package.

### 2.2. Package khai báo là mã sẽ được sử dụng trong môi trường

Macro có thể dùng ngữ cảnh biên dịch, gọi adapter, truy vấn metadata hoặc tham gia các thao tác thực thi. Một package không nên được hiểu như một tập văn bản thụ động được cô lập khỏi credential của workload.

Review nguồn, phiên bản và phạm vi tài nguyên/hook mà dự án tiếp nhận. Sử dụng quyền phù hợp ở môi trường thử; không thử một dependency chưa hiểu với credential có thể sửa mọi relation sản xuất.

Mục tiêu của việc review là hiểu tác động được dự án cho phép, không phải ngăn dùng package. Một package có chủ sở hữu, API rõ và kiểm chứng trên đúng adapter có thể giảm đáng kể các bản SQL khác định nghĩa nhau.

### 2.3. Macro công khai và chi tiết nội bộ

Một macro được tài liệu hóa để consumer gọi là một giao diện. Macro phụ trợ, nội dung bên trong materialization hoặc đường dẫn file có thể là chi tiết triển khai thay đổi qua phiên bản.

Nếu dự án gọi trực tiếp các hàm nội bộ của package/adapter, nó có thể phụ thuộc vào các chi tiết không có cam kết tương thích. Cần ghi nhận điểm đó trong kế hoạch nâng cấp thay vì cho rằng mọi tên có thể gọi đều là API ổn định.

Một thay đổi giữ nguyên tên và số tham số cũng có thể đổi ý nghĩa kết quả. Tương thích cú pháp chưa đủ cho tương thích nghiệp vụ.

## 3. Khai báo và giải quyết dependency dự án

### 3.1. Package cục bộ để minh họa cấu trúc

Một dự án thực hành có thể tham chiếu package cạnh bên bằng `packages.yml`:

```yaml
packages:
  - local: ../shared_dbt_rules
```

Thư mục package giả định có project name `company_rules` và các macro đã được review. Đường dẫn là ví dụ bố cục, không phải một thư mục đã được tạo hoặc một dependency đang có trên máy.

Tên project của package và đường dẫn thư mục không nhất thiết giống nhau. Namespace macro cần dựa vào tài nguyên đã được nạp, không đoán từ tên repository hoặc tên thư mục checkout.

Local dependency hữu ích khi phát triển đồng thời package và consumer. Tuy nhiên, đường dẫn trỏ tới working tree có thể đổi nội dung bất kỳ lúc nào; chỉ giữ chuỗi đường dẫn không đủ tái lập trong CI. Cần chốt hoặc đóng gói cả nội dung package, ví dụ bằng source revision đã biết trong workspace/image thực thi.

### 3.2. Package phát hành và Git dependency

Với package được phát hành qua registry, dự án khai báo định danh cùng version hoặc range theo cơ chế hỗ trợ. Với Git dependency, có thể chốt một revision theo cách hệ thống hỗ trợ.

Một branch có thể nhận commit mới, và một tag có thể bị di chuyển nếu quy trình kho mã cho phép. Một full commit identifier hoặc một bản phát hành bất biến được quản lý tốt giúp xác định nội dung cụ thể hơn một tên branch di động.

Pin một revision vẫn cần biết repository, quyền truy cập và nội dung thực sự được lấy. Không nhúng token trong URL dependency được commit vào repository hay ghi ra log để tiện tải package.

Không dùng một định danh package ví dụ làm lời khuyên cài đặt. Trước khi chọn một dependency thực, xem tài liệu hỗ trợ, chính sách version và nguồn phát hành của đúng package/phiên bản dự định dùng.

### 3.3. Constraint là tập được cho phép, resolution là bộ đã chọn

Giả sử một package giả định được phép dùng các bản từ 2.1 tới trước 3.0. Ràng buộc này cho một tập version; nó không tự nói môi trường hiện tại đang dùng chính xác bản nào.

Khi giải quyết dependency, các ràng buộc trực tiếp và gián tiếp phải cùng thỏa. Package A yêu cầu thư viện chung trước 3.0, trong khi package B chỉ chấp nhận từ 3.0 trở lên thì có thể không có lời giải cho hai yêu cầu đó trong cùng đồ thị.

Ép một version để trình giải quyết im lặng chưa chứng minh package cha có thể hoạt động với nó. Cần chọn các bản cha tương thích, thay dependency hoặc sửa consumer theo một kế hoạch được kiểm chứng.

### 3.4. dbt deps và lockfile

Trong một dự án Core CLI sử dụng cơ chế package này, ví dụ thao tác:

```shell
dbt deps
```

Bước deps giải quyết/nạp các dbt package được dự án khai báo. Nó không thay trình quản lý môi trường để cài runtime, adapter hoặc mọi driver cần cho kết nối.

Với cơ chế hỗ trợ `package-lock.yml`, lockfile ghi lại resolution của dependency dự án. Dự án ứng dụng cần giữ manifest và lockfile phù hợp trong quản lý phiên bản để người phát triển/CI tái sử dụng bộ dependency đã review theo hợp đồng công cụ.

Không sửa số version trong lockfile bằng tay để giả vờ đã hoàn thành một lần nâng cấp. Thay khai báo/ý định, giải quyết lại bằng công cụ rồi review diff cùng bằng chứng thực thi.

Một local dependency vẫn trỏ tới nội dung trên đĩa; lockfile không biến working tree mutable đó thành snapshot bất biến. Cũng không suy lockfile package dự án đã cố định toàn bộ runtime/adapter hoặc dữ liệu tham chiếu.

### 3.5. Nâng dependency có chủ đích

Khi muốn cập nhật resolution trong phạm vi khai báo mà môi trường hỗ trợ, có thể có thao tác:

```shell
dbt deps --upgrade
```

Đây là một công việc nâng dependency có chủ đích, không phải bước nên mặc định đặt trước mọi run sản xuất. Nó có thể thay bộ version được chọn trong phạm vi cho phép, gồm các dependency gián tiếp liên quan.

Sau thao tác, review cả khai báo, lockfile và dependency thực sự được nạp. Không kết luận “chỉ sửa một package trực tiếp” nếu đồ thị còn kéo theo các thành phần khác thay đổi.

## 4. Pin môi trường thực thi riêng với package dự án

### 4.1. Ghi lại bộ đã được cài

Môi trường Core CLI cần một bản mô tả có thể tái tạo cho runtime, adapter, driver và các dependency của chúng. Có thể dùng lock cơ chế môi trường hoặc image digest theo hệ thống triển khai.

Một lệnh kiểm tra phiên bản minh họa:

```shell
dbt --version
```

Kết quả giúp xem runtime/adapter mà executable đang sử dụng. Không lấy version trong file mong muốn thay bằng chứng môi trường đang chạy. Nhiều môi trường hoặc executable trên cùng máy có thể trỏ tới các bộ cài khác nhau.

Cần lưu thêm thông tin môi trường có ảnh hưởng, như hệ thực thi, cấu hình adapter và nền tảng dữ liệu. Không sao chép credential vào báo cáo version.

### 4.2. Một ảnh môi trường không cố định mọi đầu vào

Chốt image có runtime/adapter giúp tái tạo công cụ. Nó chưa cố định source snapshot, seed relation đã nạp, dimension hiện tại hoặc policy của dịch vụ đích.

Muốn tái lập số liệu, cần cả code/package resolution, môi trường và input/reference coverage. Tính tương thích phần mềm là một lớp của tính tái lập, không phải toàn bộ bài toán.

Một môi trường có thể bị hệ điều hành hoặc thư viện phụ trợ khác ảnh hưởng đến kết nối/serialization. Chọn mức chốt phù hợp cách triển khai, giữ đủ bằng chứng để phân biệt sự khác nhau của môi trường với sự khác nhau của dữ liệu.

### 4.3. Giới hạn runtime trong project không tự cài runtime

Dự án có thể khai báo một yêu cầu version dbt bằng cấu hình được hỗ trợ. Ý nghĩa là chặn hoặc báo môi trường ngoài tập được dự án cho phép theo cơ chế đó, không phải tự tải runtime hay chọn một adapter tương thích thay người vận hành.

Một range quá rộng có thể cho phép nhiều tổ hợp chưa được kiểm chứng. Một pin quá chặt có thể tăng chi phí cập nhật. Cần quyết định dựa vào phạm vi thực sự được hỗ trợ, quy trình kiểm thử và cách phân phối môi trường.

Không thay một kiểm tra version bằng việc tắt nó khi gặp môi trường khác. Trước hết xác định liệu môi trường có nằm trong hợp đồng được kiểm chứng và vì sao constraint ban đầu tồn tại.
## 5. Ma trận tương thích phải dựa trên tính năng đang dùng

Không chỉ ghi “adapter X chạy được”. Cần chốt một bộ thành phần và các đường thực thi mà dự án thực sự cần.

| Chiều kiểm tra | Nội dung cần ghi | Bằng chứng phù hợp |
|---|---|---|
| Runtime–adapter | Các bản nằm trong ràng buộc hỗ trợ thực tế | Resolution môi trường và version đang chạy |
| Package–runtime | API/Jinja/resource configuration mà package dùng | Hợp đồng package, parse/compile đúng môi trường |
| Package–adapter | Macro/dispatch được dùng cho adapter cụ thể | Compiled SQL, test trên đúng adapter |
| Adapter–engine | Dialect, phiên bản/khả năng dịch vụ, quyền | Thực thi trên target có điều kiện tương đương |
| Tính năng dự án | Table/view/incremental/snapshot và các tùy chọn đang dùng | Kết quả theo từng nhánh thực thi có ý nghĩa |
| Ngữ nghĩa dữ liệu | Key, kiểu số, null, thời gian và metric | Expected độc lập, diff và đối soát |

Không cần kiểm mọi tổ hợp có thể tưởng tượng. Xác định tập dự án thực sự hỗ trợ và không quảng bá vượt phạm vi đã chứng minh. Nếu chỉ triển khai một adapter, kiểm chứng sâu trên adapter đó có giá trị hơn một danh sách dài adapter chưa được thử.

### 5.1. Tương thích cài đặt, thực thi và nghiệp vụ

Có thể xem ba mức:

```text
Cài đặt:
    các dependency được giải quyết và executable khởi động được.

Thực thi:
    dự án biên dịch, kết nối và chạy đúng các tài nguyên/tính năng.

Nghiệp vụ:
    output vẫn đáp ứng contract hoặc thay đổi đúng mục tiêu đã phê duyệt.
```

Một mức đạt không tự suy ra các mức sau. Cùng một macro signature có thể tạo SQL hợp lệ nhưng lọc một tập hàng khác trước; câu query vẫn chạy nhanh và không exception.

### 5.2. Macro dispatch chọn triển khai nào?

Một package có thể dùng cơ chế dispatch để chọn macro theo adapter hoặc thứ tự tìm kiếm được cấu hình. Hai môi trường dùng cùng macro public nhưng khác adapter có thể đi vào các nhánh SQL khác nhau.

Project cũng có thể cung cấp override hoặc cấu hình tìm kiếm phù hợp. Cần biết macro cuối cùng được chọn tới từ project, package hay adapter nào, thay vì chỉ nhìn tên macro trên model.

Một override cũ có thể tiếp tục che triển khai mới của package sau nâng cấp. Ngược lại, đổi thứ tự dispatch có thể làm một nhánh SQL mới được chọn dù dependency versions không đổi. Cả cấu hình dispatch lẫn package code đều thuộc phạm vi review.

Không sao chép một macro nội bộ từ phiên bản cũ vào project chỉ để lỗi biến mất mà không ghi trách nhiệm duy trì. Khi đã override, dự án phải kiểm chứng và theo dõi sự lệch so với package upstream theo hợp đồng được chọn.

### 5.3. Những khác biệt adapter thường ảnh hưởng dữ liệu

Cần kiểm tra đúng các thao tác dự án dùng, chẳng hạn:

- Kiểu số, precision/scale, phép chia và overflow.
- Timezone, parse timestamp và ranh giới ngày/cửa sổ.
- Null, chuỗi rỗng, encoding và hash dùng tạo khóa.
- Case/quoting của identifier, schema/database/catalog được resolve.
- Cú pháp và ngữ nghĩa MERGE, delete, transaction và ghi cạnh tranh.
- Schema evolution, relation replacement và cách consumer nhìn thấy dữ liệu.

Một biểu thức SQL trông tương tự có thể có kiểu đầu ra hoặc quy tắc null khác. Không chỉ so compiled SQL bằng mắt; cần expected có các giá trị ranh giới mà hợp đồng dữ liệu quan tâm.

Nếu dự án chỉ dùng view/table, kiểm chứng đó chưa bao phủ một incremental branch sẽ chạy khi relation đã có. Khi có incremental model, cần cả lần tạo ban đầu và lần cập nhật relation hiện có với dữ liệu mới, cũ, trùng hoặc xóa theo hợp đồng.

## 6. Fixture nâng cấp package: cùng chữ ký, khác ý nghĩa

### 6.1. Dữ liệu nguồn đã chốt

Nguồn `payment_candidates` có bốn bản ghi duy nhất theo Event ID, cùng ngày UTC 2026-05-01. Amount là kiểu số chính xác với cùng đơn vị học tập; không chỉ định loại tiền.

| Event ID | Ngày UTC | Amount |
|---|---|---:|
| P1 | 2026-05-01 | 100 |
| P2 | 2026-05-01 | 0 |
| P3 | 2026-05-01 | -20 |
| P4 | 2026-05-01 | 40 |

Raw/staging giữ đủ bốn hàng, không khử trùng hoặc tự sửa giá trị nào. Metric của ví dụ là số bản ghi có amount **không âm** và tổng amount của tập đó. Nó không tự là doanh thu thực thu, và amount âm không được gọi là lỗi parse: nó bị loại khỏi metric này theo chính sách lọc đã công bố.

Input snapshot S12 và quy tắc metric không âm được giữ cố định khi đánh giá bản nâng cấp. Không thay expected để chạy theo package mới trước khi xác nhận thay đổi nghiệp vụ.

### 6.2. Hai phiên bản package nội bộ giả định

Package `company_rules` có macro cùng tên và cùng một tham số ở cả hai candidate. Các nhãn V1/V2 dưới đây chỉ là nhãn minh họa, không phải các release công khai hoặc khuyến nghị version.

Nội dung V1:

```sql
{% macro nonnegative_amount_predicate(expression) %}
    ({{ expression }} >= 0)
{% endmacro %}
```

Candidate V2 có một thay đổi:

```sql
{% macro nonnegative_amount_predicate(expression) %}
    ({{ expression }} > 0)
{% endmacro %}
```

Tên vẫn gợi ý “không âm” nhưng hành vi V2 chỉ chấp nhận dương. Một bản cập nhật không làm vỡ chữ ký gọi vẫn có thể làm vỡ contract được consumer dựa vào.

### 6.3. Model consumer giữ nguyên SQL nguồn

```sql
SELECT
    event_date,
    COUNT(*) AS eligible_event_count,
    SUM(amount) AS eligible_amount
FROM {{ ref('stg_payment_candidates') }}
WHERE {{ company_rules.nonnegative_amount_predicate('amount') }}
GROUP BY event_date
```

Model không đổi một ký tự khi package thay V1 sang V2. Compiled SQL của V1 có `amount >= 0`; compiled SQL của V2 có `amount > 0`.

Cả hai câu SQL có thể hợp lệ trên nền tảng thử và chạy thành công. Chỉ kiểm executable, compile hoặc run không đủ xác nhận metric không thay đổi.

### 6.4. Đề tự thực hành

Trước khi xem kết quả, hãy xác định tập Event ID của hai candidate, count, sum và key bị loại thêm. So với contract metric, candidate nào giữ đúng quy tắc không âm?

Sau đó liệt kê những bằng chứng cần thu nếu muốn phân biệt đây là thay đổi package, lỗi adapter hay dữ liệu nguồn khác. Có được chỉ nhìn tổng amount để chấp nhận nâng cấp không?

## 7. Tự đối chiếu hành vi package

| Candidate | Tập được chọn | Count | Amount sum |
|---|---|---:|---:|
| V1 | P1, P2, P4 | 3 | 140 |
| V2 | P1, P4 | 2 | 140 |

Tổng amount giống nhau vì hàng P2 có amount 0. Count và tập Event ID khác nhau. Theo contract metric không âm đã chốt, V1 đúng và V2 chưa đáp ứng yêu cầu hiện tại.

Không chọn V2 chỉ vì nó mang nhãn mới hơn hoặc query chạy được. Có thể sửa candidate package để giữ ngữ nghĩa, hoặc nếu nghiệp vụ chủ đích chuyển metric sang dương thì phải đổi định nghĩa/tên, đánh giá consumer và lịch sử cần tính lại.

### 7.1. Các kiểm tra có khả năng phát hiện thay đổi

Bộ expected cho fixture có thể gồm:

```text
P1/100 -> đủ điều kiện
P2/0   -> đủ điều kiện theo contract không âm
P3/-20 -> không thuộc metric
P4/40  -> đủ điều kiện

Expected count = 3
Expected sum = 140
Expected eligible keys = {P1,P2,P4}
```

Một test chỉ so SUM bằng 140 sẽ đạt ở cả hai candidate và bỏ qua thay đổi. Một test kiểm count/tập key hoặc hành vi ở amount 0 có khả năng phát hiện sai lệch.

Nếu viết test bằng cách gọi chính macro đang được kiểm để tạo expected, model và test có thể cùng thay đổi sang quy tắc sai rồi vẫn khớp nhau. Giữ một expected nhỏ độc lập với implementation giúp tránh lỗi tương quan đó.

Các kiểm tra null và kiểu số cần theo schema thực. Fixture không có null, nhưng nếu metric thực phải phân biệt thiếu amount với 0 thì bổ sung expected riêng; không để SQL three-valued logic quyết định ngầm ý nghĩa nghiệp vụ.

### 7.2. Tách lỗi package khỏi lỗi môi trường

Để quy diff về package V1/V2 trong ví dụ, giữ nguyên S12, model, runtime, adapter và cấu hình target. Chỉ thay nội dung package được xem xét và kiểm chứng dependency resolution thực tế.

Nếu đồng thời đổi runtime, adapter và package, có thể vẫn đánh giá cả bộ nâng cấp như một candidate. Tuy nhiên, khi gặp diff, cần thu hẹp có kiểm soát để biết thành phần nào làm thay đổi output; không đoán chỉ từ một thông báo lỗi đầu tiên.

Việc tách từng thay đổi là phương pháp điều tra, không phải quy tắc cứng rằng mọi lần nâng cấp phải được triển khai thành từng bước độc lập. Có bộ thành phần cần được cập nhật cùng nhau để thỏa dependency.

## 8. Compatibility checklist phải cụ thể với dự án

Một hồ sơ cho candidate có thể lưu:

```text
Runtime/adapter:
    version thực sự cài, môi trường/image reference
    ràng buộc hỗ trợ và các thay đổi liên quan

Package:
    manifest, lock resolution và nguồn revision đã review
    dependency gián tiếp đổi theo, macro/tài nguyên consumer dùng

Nền tảng:
    target, engine/capability/config và identity/quyền phù hợp

Phạm vi dự án:
    model và materialization được dùng
    dispatch/override, hook và cấu hình có thể thay hành vi

Dữ liệu:
    snapshot nguồn/tham chiếu, expected ranh giới và metric
    candidate/publication reference cùng actual diff
```

Không ghi “mọi adapter được hỗ trợ” nếu chỉ chạy một SQL đơn giản trên một target. Có thể nói chính xác hơn: bộ này đã được kiểm chứng cho các model và tính năng nào trong môi trường được nêu.

Một số thay đổi có thể chỉ tác động schema, kiểu cột hoặc quyền cần dùng mà không đổi count/sum của fixture. Kiểm tra cả contract schema, key và relation resolution ngoài các metric số học.

Các mục trên là kế hoạch bằng chứng cho thực hành, không phải báo cáo đã chạy kiểm thử compatibility của một package/adapter cụ thể.
## 9. Quy trình nâng cấp từ baseline tới candidate

### 9.1. Ghi baseline trước khi đổi dependency

Lưu bộ runtime/adapter và package resolution đang chạy, code/configuration, input snapshot, schema contract cùng các output cần so. Baseline phải là nội dung có thể xác định lại, không chỉ một nhãn “bản cũ đang tốt”.

Có thể giữ artifacts của invocation và reference tới snapshot/commit đầu ra. Không để lần compile/build candidate ghi đè artifact baseline rồi mất khả năng đối chiếu.

Nếu baseline đã có lỗi, phải ghi rõ. Candidate giống baseline ở một lỗi đã biết không tự trở thành kết quả nghiệp vụ đúng; cần expected độc lập hoặc mục tiêu sửa được xác định.

### 9.2. Xem phạm vi thay đổi và quan hệ dependency

Đọc thay đổi API/behavior của các thành phần cần nâng, xác định các macro, materialization, cấu hình hoặc kiểu dữ liệu dự án phụ thuộc. Xem cả package gián tiếp thay version trong lock diff.

Nếu adapter mới đòi runtime/driver khác, nâng như một bộ tương thích thay vì ép giữ một version trái constraint. Nếu package mới bỏ một macro public mà consumer gọi, cập nhật consumer hoặc chọn một bộ khác có hỗ trợ.

Semantic version và tên patch/minor/major có thể giúp hiểu ý định phát hành theo chính sách của nhà cung cấp. Chúng không thay việc xem khả năng hỗ trợ và behavior thực tế. Các thay đổi xử lý null, identifier hoặc timestamp có thể ảnh hưởng dữ liệu ngay cả khi model vẫn compile.

### 9.3. Tạo môi trường candidate cách ly

Chuẩn bị một environment/image khác với bộ dependency đã chốt, target và quyền phù hợp. Chốt cùng input/reference cho phép so; xác nhận source resolution, không chỉ schema output.

Một target có tên `upgrade` là ví dụ quản lý môi trường, không phải một target tự có sẵn. Nó cần được cấu hình trước bằng cơ chế môi trường hỗ trợ, không có credential bí mật trong repository mẫu.

Nếu candidate chạy cùng máy với baseline, không cập nhật chồng các package cài đặt toàn cục rồi mất môi trường đang cần phục hồi. Nếu cần chạy song song, cách ly cả thư mục artifact và quyền writer ở các relation liên quan.

### 9.4. Giải quyết và kiểm tra bộ thực sự được dùng

Đối chiếu executable version và package resolution, rồi xem cấu hình hiệu lực của dự án. Một cache cũ hoặc đường dẫn local có thể làm code thực tế khác file manifest mong muốn.

Không sửa trực tiếp nội dung package đã tải vào thư mục cài để chữa tạm rồi coi môi trường tái lập được. Bản sửa cần nằm trong nguồn/revision có thể review, hoặc một override có chủ đích và trách nhiệm rõ.

Nếu bước deps hoặc cài môi trường thất bại, phân biệt lỗi truy cập repository với constraint không có lời giải. Tắt kiểm tra version hoặc thêm quyền rộng không phải cách tự động phù hợp cho cả hai loại lỗi.

### 9.5. Compile để xem SQL và dispatch

Đặt tên model consumer của fixture là `mart_eligible_daily`. Một lệnh minh họa sau khi target candidate đã được cấu hình:

```shell
dbt compile --select +mart_eligible_daily --target upgrade
```

Kiểm tra SQL ở ngữ cảnh candidate: macro nào được chọn, tên relation nào được resolve, biểu thức biên có giữ `>= 0` theo contract không, kiểu cột hoặc điều kiện join có thay đổi không.

Compile có thể dùng metadata/macro truy vấn qua adapter. Nó không nên được coi là một thao tác luôn hoàn toàn cục bộ không cần hiểu code/quyền. Đồng thời, compile không thực thi mọi model để chứng minh dữ liệu đầu ra.

Không chỉ tìm diff văn bản rồi kết luận mọi diff SQL đều là lỗi hoặc mọi SQL giống nhau đều bảo đảm cùng kết quả. Nền tảng/configuration có thể ảnh hưởng semantics khi thực thi.

### 9.6. Build và test đúng nhánh/tính năng

Ví dụ cho nhánh thử:

```shell
dbt build --select +mart_eligible_daily --target upgrade
```

Selection và các test bắt buộc phải được review. Cùng selector không tự bao gồm mọi macro consumer hoặc mọi snapshot/incremental branch của toàn dự án.

Đánh giá từng node: model chạy, test pass/fail/warn, error và skipped có ý nghĩa khác nhau. Một test chỉ so SUM của fixture sẽ không phát hiện P2 bị loại; cần expected key/count/biên độc lập.

Nếu dự án có incremental model, thêm lượt trên relation đã tồn tại và cập nhật theo các trường hợp thực sự được hỗ trợ. Chỉ build từ schema rỗng có thể chưa chạy nhánh SQL xảy ra trong lần tải sau.

Nếu có snapshot, kiểm tra cách metadata, serializer/key và hành vi xóa/lịch sử được giữ theo cấu hình mới. Không đổi snapshot schema rồi thu lại từ hôm nay mà vẫn coi đó là lịch sử cũ đầy đủ.

### 9.7. So schema, key, payload và metric

Candidate của cùng S12 cần giữ expected của contract hiện tại. Nếu V2 lọc P2, ghi diff là một thay đổi semantics cần xử lý, không gán nhầm là mất dữ liệu do mạng khi input đã được chốt giống nhau.

Ngoài fixture, so output trên phạm vi đại diện có thể gồm null, số biên, timestamp sát ranh giới, nhiều version và các thao tác xóa. Phạm vi phải có expected hoặc tham chiếu đủ độc lập để phát hiện lỗi, không chỉ cùng một macro mới dùng ở cả model lẫn test.

Với output lớn, có thể sàng lọc theo nhóm để khoanh diff rồi so từng key trong phạm vi cần chứng minh. Hash/count/sum toàn kỳ khớp không tự thay mọi kiểm tra grain hoặc sự khác nhau bù trừ.

### 9.8. Đánh giá vận hành và công bố

Xem thời gian thực thi, tài nguyên, lỗi/retry và quyền mới cần dùng cùng tính đúng dữ liệu. Một bản SQL giữ đúng kết quả nhưng tạo full scan ngoài khả năng vận hành vẫn cần điều chỉnh trước triển khai.

Khi chấp nhận candidate, phát hành cùng code, manifest/lock, environment reference và cấu hình đã được review. Không chỉ cập nhật một file YAML ở production trong khi environment thực thi vẫn là bộ cũ.

Một build thành công không phải transaction chung cho toàn đồ thị hoặc hàng rào ngăn consumer đọc mọi relation giữa các bước. Dùng candidate/snapshot và giao thức công bố phù hợp nếu hợp đồng yêu cầu chỉ phục vụ dữ liệu đã kiểm chứng.

## 10. Phục hồi sau một nâng cấp không đạt

### 10.1. Quay lại code không tự hoàn tác dữ liệu

Một package/adapter mới có thể đã đổi kiểu cột, tạo relation, ghi dữ liệu tăng dần hoặc thay lịch sử snapshot. Trả manifest/lock và runtime về bộ cũ không tự đưa các tác động đó về trước nâng cấp.

Cần biết bản cũ có đọc được schema/data hiện tại không, state/checkpoint có tương thích không và đầu ra nào cần tái tạo. Việc chạy lại full refresh cũng cần đủ input, phạm vi và quyền công bố, không phải thao tác phục hồi mặc định cho mọi sự cố.

Một policy dự phòng nên giữ baseline environment và snapshot/reference đầu ra có thể quay lại trong phạm vi được nền tảng hỗ trợ. Nếu không có khả năng rollback một thay đổi dữ liệu, cần kế hoạch sửa tiến thay vì hứa có thể trở về chỉ bằng một Git revert.

### 10.2. Dừng writer cũ hoặc mới đúng phạm vi

Nếu chuyển quyền giữa hai bộ môi trường, không để cả hai tiếp tục ghi cùng relation không có giao thức. Một job cũ có thể hoàn tất muộn và thay candidate đã công bố; một job mới bị dừng ở scheduler có thể còn request đích đang chạy.

Cần quyền writer, fencing/epoch hoặc conditional publication được nơi tạo tác động thực thi theo thiết kế. Lease/nhãn version chỉ ghi trong log không tự ngăn lệnh ghi còn đang bay.

Với dữ liệu snapshot, reader cần biết bản nào được phục vụ. Với incremental state, job tiếp theo cần đúng ranh giới và quy tắc phục hồi, không chỉ một relation có tên giống trước đó.

### 10.3. Giữ bằng chứng để sửa nguyên nhân

Lưu resolved versions, compiled SQL, actual output diff, source coverage và log có kiểm soát. Không xóa lock hoặc sửa code package tải xuống tới khi job chạy rồi mất dấu bộ đã gây vấn đề.

Nếu lỗi do compatibility API, xem điểm gọi và hợp đồng của phiên bản. Nếu lỗi do semantics như V2, xác định contract được giữ hay chủ đích thay. Nếu do adapter/engine, tạo tình huống nhỏ tái hiện trên đúng môi trường thay vì kết luận từ một model quá lớn có nhiều thay đổi cùng lúc.

Các bằng chứng không cần chứa token, password hoặc payload nhạy cảm không liên quan. Giữ tham chiếu và quyền truy cập phù hợp cho việc điều tra.

## 11. Chẩn đoán theo lớp lỗi

| Dấu hiệu | Lớp cần xem trước | Câu hỏi tiếp theo |
|---|---|---|
| Không tải được package | Nguồn dependency, network, quyền repository | Có đúng nguồn/revision và khả năng truy cập không? |
| Constraint không giải được | Đồ thị version trực tiếp/gián tiếp | Có bộ version nào cùng thỏa các yêu cầu không? |
| Executable không thấy adapter hoặc import lỗi | Môi trường runtime/adapter/driver | Đang gọi đúng môi trường và bộ cài đã chốt không? |
| Macro không tìm thấy hoặc sai tham số | API/namespace/package resolution | Package nào thật sự nạp và macro public đã đổi chưa? |
| Cú pháp SQL hoặc loại tài nguyên không hỗ trợ | Dispatch, adapter và engine | Có nhánh cho nền tảng đó và tính năng được hỗ trợ không? |
| Query chạy nhưng count/key khác | Hợp đồng semantics, input và transformation | Dữ liệu/phụ thuộc có cùng mốc, macro/kiểu/null có đổi không? |
| Schema đích hoặc tên relation khác dự kiến | Cấu hình, adapter, quy tắc naming | Target, schema/alias/quoting có resolve đúng không? |
| Baseline chạy lại trên data mới bị lỗi | Tương thích dữ liệu/state và vòng đời release | Nâng cấp đã ghi thay đổi nào mà code cũ không đọc được? |

Một thông báo lỗi có thể là hệ quả của một lớp trước đó. Ví dụ macro không tìm thấy có thể do deps chưa nạp đúng package, không phải vì model cần đổi tên gọi. Lỗi quyền không tự chứng minh adapter không hỗ trợ query.

Không chữa mọi lỗi bằng cách cập nhật lên version mới nhất hoặc mở constraint vô hạn. Trước hết xác định bộ đang chạy, nguồn code và tính năng thực sự liên quan.

## 12. Chính sách dependency cho nhóm

### 12.1. Một nguồn sự thật cho phiên bản triển khai

Dự án nên biết manifest/lock nào được review, environment/image nào được triển khai và pipeline nào xác nhận chúng khớp. Môi trường cá nhân, CI và lịch chạy sản xuất có thể khác credential/target nhưng cần một hợp đồng phiên bản nhất quán cho code được phát hành.

Không để CI tự cập nhật deps trong mọi lần build rồi production lại cài một resolution khác. Nếu tự động tạo đề xuất nâng cấp, thay đổi đó cần thành một candidate có diff, bằng chứng và quyết định phát hành như các thay đổi code khác.

Khi lockfile thay mà manifest không thay, có thể đó là một lần cập nhật resolution hợp lệ. Cần review lý do và đồ thị thực tế, không bỏ qua như một file sinh tự động không có tác động.

### 12.2. Quản lý package nội bộ như một API dữ liệu

Tài liệu hóa macro public, kiểu tham số, cách xử lý null/timezone và phạm vi adapter được hỗ trợ. Có fixture boundary và consumer tests cho các hành vi quan trọng.

Một package chỉ dùng trong một nền tảng không cần giả vờ portable mọi nơi. Nó nên báo rõ nền tảng/tính năng không hỗ trợ, thay vì âm thầm dùng một fallback có kết quả khác mà consumer không biết.

Nếu deprecate một macro, cung cấp hướng chuyển đổi và thời điểm consumer cần sửa theo quy trình của nhóm. Đổi ý nghĩa từ không âm sang dương cần được nhận diện như thay contract, dù tên macro và kiểu output vẫn giống.

### 12.3. Giữ dependency vừa đủ và có chủ sở hữu

Mỗi package thêm một phần đồ thị, code và vòng đời cập nhật. Dùng dependency khi nó giải quyết một nhu cầu tái sử dụng cụ thể; không thêm một package lớn chỉ để thay một biểu thức đơn giản không có giá trị dùng chung.

Cũng không sao chép mọi macro vào project để tránh dependency mà mất khả năng theo dõi bản sửa. Chọn giữa phụ thuộc, override có quản lý và code nội bộ dựa vào trách nhiệm duy trì, phạm vi sử dụng và bằng chứng tương thích.

Theo dõi các dependency không còn được gọi/tài nguyên không dùng. Dọn chúng cần kiểm tra namespace, dispatch và hook liên quan; chỉ tìm một tên macro không xuất hiện trong model chưa chứng minh package không ảnh hưởng hành vi.

## 13. Bằng chứng vận hành cần lưu

Có thể liên kết một invocation với:

```text
Git/project revision
package manifest và lock reference
runtime/adapter/driver environment hoặc image digest
cấu hình target và version engine/capability liên quan
selection, vars và dispatch/override có ý nghĩa
input/reference snapshot hoặc source coverage
kết quả node/test, schema và row/metric diff
candidate/publication reference
```

Không nhất thiết mọi trường phải nằm trong một file. Điều quan trọng là truy được bộ thực sự dùng, thay vì chỉ bộ mong muốn trong tài liệu.

Artifacts chạy có thể bị ghi đè bởi invocation tiếp theo; lưu reference phù hợp nếu cần review/audit. Compiled SQL và manifest không tự chứa tất cả source data hoặc package working tree mutable mà chúng đã dùng.

Trong một nền tảng DataOps, quy trình có thể phối hợp kiểm tra môi trường, deps, model và publication. Công việc nâng version nên tạo được kết quả có thể review: thành phần nào đổi, output nào khác, tính năng nào đã được kiểm chứng và rủi ro chuyển đổi dữ liệu/state còn lại là gì.
## 14. Bài tập củng cố

Dùng đúng snapshot S12 và hai phiên bản package giả định V1/V2 ở mục 6. Các tình huống môi trường là độc lập; không tự thêm dữ liệu vào expected hoặc coi các nhãn V1/V2 là release của một package công khai.

### Bài 1: Phân loại dependency

Một dự án có runtime Core, adapter, driver và một package macro. Những nhóm nào được cơ chế môi trường cài đặt và nhóm nào do dependency dự án quản lý trong phạm vi bài? Chạy dbt deps có tự cài adapter/driver hoặc nâng runtime đang gọi không?

### Bài 2: Constraint và lock

Manifest cho phép một khoảng phiên bản package, còn lockfile ghi resolution cụ thể. Hai tài nguyên này trả lời câu hỏi khác nhau thế nào? Nếu chỉ commit manifest range mà mỗi môi trường giải quyết ở ngày khác nhau, điều gì có thể thay đổi?

### Bài 3: Local dependency

Một package dùng local path tới working tree cạnh dự án. Vì sao chỉ giữ package-lock.yml chưa chứng minh nội dung package bất biến? CI cần biết thêm điều gì để tái lập code đã review?

### Bài 4: Các mức tương thích

Môi trường cài được, dbt --version hiển thị adapter và một model SELECT đơn giản chạy được. Có thể từ đó kết luận mọi incremental strategy, snapshot hoặc macro của dự án đều tương thích không? Nêu những bằng chứng còn thiếu theo phạm vi tính năng thực sự dùng.

### Bài 5: Tính kết quả fixture

Liệt kê Event ID đủ điều kiện, count và sum ở V1/V2. Vì sao một test chỉ kiểm SUM bằng 140 không bắt được sai lệch? Candidate nào đáp ứng định nghĩa metric không âm đang được giữ cố định?

### Bài 6: Expected phụ thuộc implementation

Một test gọi chính macro company_rules để tạo tập expected, rồi so với model cũng gọi macro đó. Vì sao V2 có thể làm model và test cùng đổi mà không báo mismatch? Nêu một lớp expected độc lập phù hợp cho fixture.

### Bài 7: Dispatch và override

Model giữ nguyên lời gọi macro public, package version cũng không đổi, nhưng cấu hình dispatch hoặc adapter thay đổi. SQL được chọn có thể đổi không? Khi có một override cũ trong project, cần điều tra gì trước khi kết luận package nâng cấp không có tác động?

### Bài 8: Nâng cấp và công bố

Build candidate đã thành công trên schema rỗng với một model table. Nó có đủ chứng minh nhánh incremental trên relation có sẵn hoạt động đúng không? Có thể tự công bố candidate hoặc suy toàn DAG có rollback chung chỉ từ build success không?

### Bài 9: Quay lại bộ cũ

Adapter/package mới đã đổi schema đích hoặc ghi dữ liệu/snapshot mới. Nếu trả Git commit và environment về baseline, dữ liệu có tự quay lại không? Cần đánh giá những gì để chọn rollback dữ liệu, tái dựng hoặc sửa tiến?

### Bài 10: Báo cáo phạm vi đã hỗ trợ

Một nhóm chỉ kiểm chứng trên một adapter và một engine target. Vì sao không nên ghi package “portable trên mọi database” chỉ vì Jinja compile được? Báo cáo tương thích nên nêu chính xác những thành phần, tính năng và input nào?

## 15. Tự đối chiếu

**Bài 1.** Runtime, adapter và driver thuộc môi trường thực thi trong mô hình Core CLI của bài; dbt package SQL/Jinja thuộc dependency dự án. Deps giải quyết/nạp package dự án, không thay trình quản lý môi trường hoặc tự chọn executable/adapter mới. Cần giữ và xác nhận cả hai đồ thị phụ thuộc.

**Bài 2.** Constraint mô tả tập version được phép, lock mô tả bộ đã giải quyết cho dependency dự án theo cơ chế hỗ trợ. Nếu mỗi nơi tự giải ở lúc khác, một version mới hoặc dependency gián tiếp khác có thể được chọn trong range. Cần resolution đã review cùng bằng chứng môi trường đang dùng đúng bộ đó.

**Bài 3.** Local path trỏ tới nội dung trên đĩa có thể bị sửa sau khi lock được giữ. CI cần chốt/đóng gói đúng source revision hoặc nội dung package cùng consumer, kiểm tra đường dẫn và bộ thực sự được nạp. Một chuỗi đường dẫn không phải checksum của toàn working tree.

**Bài 4.** Chưa đủ. Đó là bằng chứng cài đặt/kết nối và một phần thực thi. Cần kiểm các macro/dispatch, model, materialization, schema/time/null và các nhánh incremental/snapshot mà dự án thật sự dùng trên đúng tổ hợp nền tảng. Không cần tuyên bố hỗ trợ những tính năng ngoài phạm vi đã được xác nhận.

**Bài 5.** V1 chọn P1/P2/P4, count 3, sum 140. V2 chọn P1/P4, count 2, sum 140. P2 amount 0 bị loại ở V2 nên sum vẫn bằng nhau. Contract không âm hiện tại được V1 giữ đúng; V2 là thay đổi hành vi chưa được chấp nhận chỉ nhờ compile/run success hoặc nhãn mới hơn.

**Bài 6.** Model và expected có thể cùng dùng điều kiện sai `> 0`, nên chúng nhất quán với nhau nhưng trái contract. Expected độc lập của fixture phải xác nhận P2/0 vẫn đủ điều kiện, eligible keys là P1/P2/P4 và count bằng 3, ngoài sum 140. Không lấy output candidate làm oracle cho chính nó.

**Bài 7.** Có thể đổi nhánh triển khai được chọn. Cần xem macro cuối cùng resolve từ project/package/adapter nào và nội dung compiled SQL trong đúng ngữ cảnh. Override cũ có thể che bản sửa upstream hoặc tự chứa hành vi lệch; nó cần chủ sở hữu và kiểm chứng riêng thay vì bị quên sau khi deps cập nhật.

**Bài 8.** Chưa chứng minh nhánh khi relation đã có. Cần thực hiện các lượt và tình huống incremental có ý nghĩa theo hợp đồng dự án. Build thành công không tự là quyền công bố hay transaction toàn DAG; cần quality gate và giao thức release/quyền writer phù hợp với nền tảng, cùng input coverage đã kiểm.

**Bài 9.** Không tự quay lại. Cần biết schema/state/snapshot đã thay gì, bộ cũ còn đọc được không, snapshot/input nào có thể phục hồi và writer nào còn hoạt động. Chọn khôi phục bản đích có thẩm quyền, dựng lại phạm vi đủ hoặc sửa tiến theo khả năng thật; giữ bằng chứng và ngăn writer khác ghi đè ngoài giao thức.

**Bài 10.** Compile không tự chứng minh dialect/kiểu dữ liệu/transaction hay mọi tính năng trên engine khác. Báo cáo nên nêu runtime/adapter/driver thực tế, package resolution, engine/target, cấu hình dispatch, các materialization/nhánh đã kiểm và snapshot input/expected. Kết luận giới hạn ở phạm vi đó, không mở rộng bằng một nhãn portability chung.

## 16. Mẫu hồ sơ quyết định nâng cấp

Một hồ sơ ngắn có thể được tổ chức như sau:

```text
Mục tiêu:
    thay package/runtime/adapter nào và vì sao

Baseline:
    code, package manifest/lock, environment reference
    target/cấu hình, input/reference snapshots, output đã biết

Candidate:
    bộ dependency thực sự giải quyết và cài đặt
    thay đổi trực tiếp/gián tiếp, API và dispatch có liên quan

Phạm vi compatibility:
    model/tính năng/materialization được dự án sử dụng
    engine và quyền/configuration tương ứng

Bằng chứng:
    compiled SQL, kết quả thực thi/test của đúng invocation
    schema/key/payload/metric diff và expected độc lập
    tải vận hành, lỗi/retry và thời gian phục hồi khi liên quan

Công bố:
    candidate nào được chọn, snapshot/commit có thẩm quyền
    cách ngăn writer cũ, dữ liệu lịch sử cần tính lại

Phục hồi:
    baseline môi trường còn dùng được không
    schema/state/đầu ra đã đổi gì, cách khôi phục hoặc sửa tiến
```

Với fixture, hồ sơ sẽ ghi rõ V2 làm P2 bị loại dù tổng amount vẫn 140. Kết luận không phải adapter đã hỏng hoặc nguồn thiếu dữ liệu: trong phép đối chiếu đã giữ cố định môi trường/input, thay đổi đã được nhìn thấy trong compiled predicate của package. Candidate cần được sửa hoặc định nghĩa metric phải được thay theo một quyết định nghiệp vụ riêng.

Quản lý package và adapter có hiệu quả khi nhóm biết bộ nào đang chạy, các thành phần có hợp đồng tương thích nào và output nào đã được kiểm chứng. Pin/lock giúp xác định phụ thuộc; fixture và đối soát bảo vệ ngữ nghĩa; ranh giới công bố/phục hồi bảo vệ dữ liệu khi bộ mới bắt đầu tạo tác động thực tế.