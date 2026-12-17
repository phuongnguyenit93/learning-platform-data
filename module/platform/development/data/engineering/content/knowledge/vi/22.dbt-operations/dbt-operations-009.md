# Nâng cấp dbt, adapter và package có kiểm thử tương thích

Nâng cấp dbt không chỉ là thay một số phiên bản trong môi trường cài đặt. Model còn phụ thuộc adapter, driver, package macro, cấu hình, metadata và trạng thái bảng đã tồn tại. Một môi trường cài được dependency và parse thành công vẫn có thể sinh SQL khác, gặp lỗi khi cập nhật incremental hoặc làm hỏng công cụ đang đọc artifact.

Một lần nâng cấp có kiểm soát cần xác định bộ thành phần trước/sau, dữ liệu dùng để so sánh, những hành vi phải giữ nguyên và cách đưa hệ thống trở lại trạng thái phục vụ nếu candidate không đạt. Kết quả cuối là một bộ runtime và mã nguồn có bằng chứng tương thích cho phạm vi dự án.

Bài học thuộc chương **Vận hành dbt** của module **DATA_ENGINEERING**. Nội dung gắn với vận hành luồng biến đổi dữ liệu trong warehouse/lakehouse, chất lượng, lineage và điều phối DataOps. Khi adapter làm việc trên Spark hoặc nền tảng có catalog, compute và table format riêng, kế hoạch nâng cấp cần xét cả các phiên bản và quyền ở phía nền tảng đó.

Sau bài học, người học có thể:

- Phân biệt phiên bản engine/core, adapter, dependency runtime và package dbt.
- Cố định một bộ cài có thể truy vết, thay vì dùng nhãn “latest” làm bằng chứng.
- Thiết kế baseline/candidate dùng cùng dữ liệu và trạng thái ban đầu phù hợp.
- Kiểm tra parse, compile, thực thi, incremental, metadata và tích hợp bên ngoài.
- Đặt điều kiện phát hành, triển khai từng phần và quay lui mã/dữ liệu phù hợp.

> Tất cả cấu hình, lệnh, SQL, fixture và kết quả trong bài là ví dụ học tập, chưa được thực thi. Không có bộ phiên bản cụ thể nào được chứng nhận tương thích qua bài này. Các lệnh Python/pip chỉ minh họa cho runtime dbt Core 1.x dựa trên Python; không được xem là cách cài mọi dbt engine hoặc dịch vụ được quản lý. Các số phiên bản xuất hiện trong ví dụ cú pháp là số minh họa lịch sử, không phải khuyến nghị phiên bản hiện tại.

## 1. Đơn vị nâng cấp là một bộ thành phần

| Thành phần | Vai trò | Ví dụ điểm cần kiểm tra |
|---|---|---|
| dbt engine/core | Parse dự án, biên dịch và điều phối thao tác | Cú pháp, behavior flag, selector, test và artifact |
| Adapter | Sinh/thực thi SQL và materialization trên nền tảng | MERGE, DDL, schema change, transaction và introspection |
| Dependency runtime | Thư viện mà core/adapter dùng | Driver, connector, thư viện xác thực và kiểu dữ liệu |
| Runtime hệ thống | Môi trường chạy engine | Python với Core 1.x, OS, image, kiến trúc và thư viện hệ thống |
| Package dbt | Macro, test, model hoặc materialization dùng lại | API macro, dispatch, đối số test và dependency bắc cầu |
| Mã dự án | Model, hook, macro override và cấu hình | Phụ thuộc vào hành vi cũ hoặc API nội bộ |
| Nền tảng dữ liệu | Nơi thực thi và lưu dữ liệu | Phiên bản server/runtime, catalog, table format, quyền |
| Công cụ tích hợp | Orchestrator, metadata collector, parser artifact | Cờ CLI, exit code, schema JSON và log |

Hai thành phần cùng ghi “1.x” không tự chứng minh tương thích. Một runtime candidate có thể cài được nhưng adapter chưa hỗ trợ tính năng dự án đang dùng. Một package có thể parse được nhưng macro của nó hoạt động khác trên kiểu dữ liệu hoặc chiến lược incremental cụ thể.

### 1.1 Không ép số adapter trùng số core

Core và adapter có vòng đời phát hành riêng. Cần dùng ràng buộc hỗ trợ và hướng dẫn của đúng adapter, không suy rằng core 1.A phải ghép adapter 1.A hoặc rằng mọi cặp không cùng số đều sai. Tài liệu [About dbt versions](https://docs.getdbt.com/docs/dbt-versions) mô tả việc phát hành độc lập và các lớp giao diện liên quan.

Điều cần lưu là cặp/bộ phiên bản thực tế đã resolve và đã kiểm thử. Nhãn môi trường “dbt mới” không đủ để tái hiện. Với dịch vụ chọn release track, còn cần ghi runtime thực tế của từng lần chạy và hiểu phần nào do dịch vụ quản lý.

### 1.2 Nâng engine khác với nâng patch trong cùng engine

Nâng patch, nâng minor trong một dòng và chuyển sang một engine/dòng runtime khác có thể yêu cầu các kế hoạch khác nhau. Nếu thay engine, cần xem thêm tính năng được hỗ trợ, API chương trình, cờ CLI, parsing, networking và cách tích hợp.

Không tự dùng workflow pip của Core 1.x cho một runtime không dùng cùng cơ chế cài đặt. Ngược lại, dùng dịch vụ quản lý version không loại bỏ nhu cầu kiểm tra macro, dữ liệu và đầu ra của chính dự án.

Tài liệu [Version upgrade guides](https://docs.getdbt.com/docs/dbt-versions/dbt-upgrade) là điểm bắt đầu để chọn hướng dẫn của đúng đích nâng cấp. Khi lập kế hoạch thực tế, cần ghi rõ những hướng dẫn và release notes đã đọc, không chỉ một đường dẫn chung không gắn phiên bản.

## 2. Thế nào là tương thích trong một dự án dữ liệu?

### 2.1 Có nhiều lớp thành công

```mermaid
flowchart TD
    A["Resolve và cài dependency"] --> B["Parse cấu hình và tài nguyên"]
    B --> C["Compile SQL và macro"]
    C --> D["Thực thi trên nền tảng thực tế"]
    D --> E["Đối chiếu dữ liệu và trạng thái incremental"]
    E --> F["Kiểm tra artifact, điều phối và consumer"]
    F --> G["Đạt điều kiện phát hành của dự án"]
```

Một lớp đạt không tự chứng minh lớp sau đạt. Ví dụ pip không báo xung đột dependency chỉ hỗ trợ kết luận về các ràng buộc cài đặt được kiểm tra, không xác nhận unique_key, SQL hay ý nghĩa chỉ số kinh doanh.

Bài kiểm tra cần giữ hai mục tiêu khác nhau:

- **Tương đương mong đợi:** hành vi hoặc dữ liệu phải giữ nguyên nếu nâng cấp không chủ đích đổi logic.
- **Thay đổi có chủ đích:** có thể chấp nhận khác biệt khi thay đổi đã được mô tả, có oracle độc lập và kế hoạch dữ liệu phù hợp.

Không gọi mọi khác biệt là regression; cũng không bỏ qua mọi khác biệt vì “đây là phiên bản mới”.

### 2.2 Baseline không phải chân lý duy nhất

Nếu baseline có một lỗi đã biết và candidate sửa nó, dữ liệu mới có thể khác mà đúng hơn. Cần một hợp đồng nghiệp vụ hoặc kỳ vọng độc lập để phân xử. So candidate với baseline là công cụ tìm khác biệt, không phải phép định nghĩa đúng/sai duy nhất.

Ngược lại, baseline và candidate có thể cùng sai vì dùng chung macro lỗi. Hai tổng bằng nhau không đủ thay cho kiểm tra khóa, null, trạng thái, ngày và công thức quan trọng.

## 3. Tình huống học tập: kiểm tra dựng mới và incremental

Dự án giả định `orders_upgrade` có luồng `stg_orders -> fct_orders -> mart_daily_completed_orders`. Fact giữ mọi trạng thái, hạt một dòng mỗi order_id trong nguồn học tập duy nhất. Mart chỉ giữ COMPLETED và nhóm theo order_date.

Mã nghiệp vụ có revision **R61**. Bộ baseline gọi là **B0**, bộ candidate gọi là **C0**. Đây là nhãn cho những bộ thành phần đã cố định riêng trong kế hoạch, không phải phiên bản dbt thực và không mang cam kết tương thích sẵn có. Bài giữ nguyên R61 để tập trung vào thay đổi runtime/package.

Giá trị tiền là **training_amount_unit**, không phải tiền tệ thực. `order_date` là kiểu date theo quy ước ngày UTC. Không có thuế, shipping, refund hoặc dữ liệu hạch toán. Công thức của R61 là:

```text
net_amount = gross_amount - discount_amount
```

### 3.1 Snapshot ban đầu S61

Nguồn S61 cố định, đầy đủ cho chính bốn đơn dưới đây; không có khóa null hoặc trùng:

| `order_id` | Ngày | Trạng thái | Gross | Discount | Net | `source_version` |
|---|---|---|---:|---:|---:|---:|
| O1001 | 2026-08-01 | COMPLETED | 120 | 20 | 100 | 1 |
| O1002 | 2026-08-01 | CANCELLED | 80 | 0 | 80 | 1 |
| O1003 | 2026-08-02 | OPEN | 60 | 10 | 50 | 1 |
| O1004 | 2026-08-02 | COMPLETED | 90 | 0 | 90 | 1 |

Fact từ S61 phải có 4 dòng, gross 350, discount 30 và net 320. Mart có:

| Ngày | Số đơn COMPLETED | Tổng net |
|---|---:|---:|
| 2026-08-01 | 1 | 100 |
| 2026-08-02 | 1 | 90 |

Tổng mart là 190, với 2 đơn COMPLETED. O1002 vẫn nằm trong fact nhưng không vào mart; CANCELLED không có nghĩa net trong fact tự trở thành 0.

### 3.2 Snapshot sau thay đổi S62

S62 giữ ba đơn O1001, O1002, O1004 như S61, thay O1003 và thêm O1005:

| `order_id` | Ngày | Trạng thái | Gross | Discount | Net | `source_version` |
|---|---|---|---:|---:|---:|---:|
| O1001 | 2026-08-01 | COMPLETED | 120 | 20 | 100 | 1 |
| O1002 | 2026-08-01 | CANCELLED | 80 | 0 | 80 | 1 |
| O1003 | 2026-08-02 | COMPLETED | 60 | 5 | 55 | 2 |
| O1004 | 2026-08-02 | COMPLETED | 90 | 0 | 90 | 1 |
| O1005 | 2026-08-01 | COMPLETED | 50 | 0 | 50 | 1 |

O1005 là đơn đến muộn cho ngày 2026-08-01. `source_version` chỉ có ý nghĩa tăng trong từng order_id theo hợp đồng fixture, không phải watermark toàn bảng. Order_date không đổi, không có hard delete trong tình huống này. S62 là snapshot hiện tại đầy đủ cho cả năm đơn, không phải chỉ một batch delta gồm hai dòng.

Kỳ vọng fact sau cập nhật là 5 dòng, gross 400, discount 25 và net 375. Mart phải là:

| Ngày | Số đơn COMPLETED | Tổng net |
|---|---:|---:|
| 2026-08-01 | 2 | 150 |
| 2026-08-02 | 2 | 145 |

Tổng mart là 295 với 4 đơn COMPLETED. Thay O1003 làm fact tăng net 5; thêm O1005 làm tăng 50. Mart tăng 105 vì O1003 chuyển từ không thuộc mart thành COMPLETED net 55, còn O1005 thêm 50.

### 3.3 Hai đường kiểm thử độc lập

**Đường dựng mới:** B0 và C0 dùng R61 cùng S62, xây trong hai namespace riêng từ trạng thái đích chưa có. Cả hai cần đạt kỳ vọng S62.

**Đường nâng cấp có trạng thái:** chuẩn bị trạng thái đích T61 từ B0/R61/S61, tạo các bản tương đương riêng cho hai nhánh thử nghiệm, rồi dùng S62. Nhánh baseline dùng B0, nhánh candidate dùng C0 để cập nhật incremental. Mục tiêu là cả hai đạt trạng thái S62 từ cùng trạng thái ban đầu T61.

Cần có T61 tương đương về schema, dữ liệu, khóa, materialization và những metadata ảnh hưởng đường cập nhật. Không chỉ tạo một bảng rỗng có tên giống nhau. Không chạy B0 và C0 cùng ghi một relation vì thứ tự ghi sẽ làm mất khả năng phân biệt tác động.

Chạy lại incremental cùng S62 là một bước riêng: nếu hợp đồng ghi theo khóa đúng và nguồn không đổi, số dòng vẫn phải là 5 và tổng net vẫn 375. Điều đó kiểm tra một phần tính chạy lặp, không chứng minh mọi loại retry hoặc hard delete đều đã được bao phủ.

## 4. Lập hồ sơ baseline trước khi thay đổi

Một hồ sơ baseline nên trả lời được “đang chạy cái gì” ở mức đủ để dựng lại môi trường và hiểu kết quả:

| Nhóm | Nội dung cần giữ |
|---|---|
| Mã dự án | Commit/revision, cấu hình và các macro tùy chỉnh |
| Engine/core | Dòng engine, bản phát hành chính xác hoặc thông tin runtime do dịch vụ cung cấp |
| Adapter và runtime | Phiên bản adapter, driver/dependency quan trọng, runtime hệ thống |
| Package dbt | Khai báo package, lock file, revision package Git, nội dung local package |
| Đích dữ liệu | Nền tảng, tính năng, schema state, quyền và materialization |
| Invocation | Lệnh, selector, biến, behavior flag, profile/target không chứa bí mật |
| Dữ liệu | Snapshot/cutoff, phạm vi và cách cấp nguồn kiểm thử |
| Tích hợp | Parser artifact, orchestrator, log collector và consumer quan trọng |
| Bằng chứng | Artifact, test, kết quả đối chiếu, runtime và query ID |

Với Core 1.x dùng Python, các lệnh quan sát sau có thể giúp kiểm kê; chúng chỉ là minh họa, chưa chạy:

```sh
dbt --version
python --version
python -m pip check
python -m pip freeze
```

`pip freeze` là bản kê môi trường hiện tại, không tự là lock file hoàn chỉnh có hash, nguồn phân phối và tính tái lập đa nền tảng. `pip check` kiểm tra quan hệ dependency theo metadata cài đặt, không chứng minh chức năng dữ liệu. `dbt --version` không cho biết toàn bộ package macro mà `dbt deps` đã resolve.

Nếu dùng container, ghi digest/image thực tế và cách tạo image, không chỉ một tag mutable. Nếu dùng dịch vụ quản lý runtime, ghi cấu hình environment/job cùng runtime thực tế của các lần kiểm thử; không tuyên bố pin được thứ mà dịch vụ tự thay đổi theo release track.
## 5. Cố định runtime và package ở đúng lớp

### 5.1 Hai loại dependency cần hai cách theo dõi

Dependency cài engine/adapter thuộc lớp runtime, còn package mà `dbt deps` cài thuộc lớp dự án dbt. Một `package-lock.yml` không pin phiên bản Python, dbt-core hay driver của adapter. Một lock runtime cũng không tự pin revision của package macro được tải từ Git.

Trong workflow Core 1.x, có thể chuẩn bị một môi trường candidate riêng rồi cài từ bộ khai báo runtime đã cố định theo quy trình của nhóm:

```sh
# Chỉ minh họa; tệp đầu vào chưa được tạo trong bài.
python -m pip install -r runtime-candidate.lock.txt
python -m pip check
dbt --version
```

Nội dung tệp lock phải được tạo/kiểm tra theo công cụ quản lý dependency mà dự án lựa chọn. Việc đặt tên tệp là `.lock.txt` không tự làm nó đầy đủ. Cần hiểu nó có pin dependency bắc cầu, nguồn tải và hash hay không, có phù hợp OS/runtime đang chạy hay không.

Không nâng cấp trực tiếp tại môi trường đang phục vụ rồi cố suy baseline từ những gói còn lại. Môi trường mới giúp so sánh và quay lại bộ cài trước dễ hơn, đồng thời tránh dependency sót lại ảnh hưởng kết quả.

### 5.2 Package dbt cần revision có thể truy vết

Ví dụ cú pháp khai báo một bản package cụ thể:

```yaml
# packages.yml — ví dụ cú pháp lịch sử, không phải bộ phiên bản khuyến nghị
packages:
  - package: dbt-labs/dbt_utils
    version: 1.3.0
```

Trang [dbt_utils 1.3.0 trên Package Hub](https://hub.getdbt.com/dbt-labs/dbt_utils/1.3.0/) cung cấp khai báo cho bản này. Việc dùng nó ở đây chỉ minh họa pin package; không kết luận bộ core/adapter thực tế của người học tương thích với nó.

Với một package Git nội bộ, tên nhánh như `main` có thể đổi nội dung. Cần lưu commit/revision thực tế đã resolve. Local package còn có nội dung từ filesystem, nên phải bảo đảm mã đó được đưa vào đơn vị phát hành hoặc có định danh nội dung, không chỉ một đường dẫn trên máy cá nhân.

Các package bắc cầu cũng có thể đổi. Review một nâng cấp không chỉ nhìn tên package trực tiếp mà còn cần xem tập dependency cuối cùng. Thay nguồn package hoặc revision là thay đổi mã được dự án dùng để biên dịch/thực thi, dù model SQL của dự án không có diff.

### 5.3 Lock package và nâng package là hai việc khác nhau

`dbt deps` sử dụng khai báo package và lock file theo cơ chế của phiên bản hỗ trợ. Khi khai báo không đổi, lock giúp cài lại tập đã resolve; khi khai báo thay đổi hoặc chủ động upgrade, tập resolve/lock có thể được cập nhật. Tài liệu [About dbt deps command](https://docs.getdbt.com/reference/commands/deps) mô tả cơ chế này.

Ví dụ hai lệnh có mục tiêu khác nhau, chưa thực thi:

```sh
dbt deps
dbt deps --upgrade
```

Không đặt `--upgrade` vào mọi lần deploy nếu mục tiêu là phát hành đúng tập đã kiểm thử. Nhóm có thể dùng nó ở bước chuẩn bị candidate, review lock diff, kiểm thử, rồi phát hành bộ đã cố định. Giữ lock file cùng mã nguồn giúp biết package nào thực sự thuộc candidate.

Lock file không tự bảo đảm macro đúng với dữ liệu của dự án. Nó giúp truy vết và tái lập đầu vào; tương thích chức năng vẫn cần bằng chứng từ các bước kiểm thử.

### 5.4 Ràng buộc phiên bản trong dự án là một lời khai báo

Một ví dụ cú pháp lịch sử của `require-dbt-version`:

```yaml
# Chỉ minh họa một khoảng phiên bản, không phải mục tiêu nâng cấp hiện tại
require-dbt-version: [">=1.10.0", "<1.11.0"]
```

Cấu hình này được đặt ở cấp dự án trong `dbt_project.yml`. Ví dụ chỉ minh họa cách diễn đạt khoảng cho phép; khi áp dụng, chọn khoảng theo hợp đồng hỗ trợ và bộ phiên bản thực tế của dự án.

Khoảng phiên bản là điều kiện cho phép, không phải bộ cài chính xác và không chứng minh mọi patch trong khoảng đã được dự án kiểm thử. Các ràng buộc của package cũng phải được xét. Với release track được quản lý, hành vi áp dụng ràng buộc có thể khác; tài liệu [require-dbt-version](https://docs.getdbt.com/reference/project-configs/require-dbt-version) nêu rõ phạm vi và ngoại lệ theo dịch vụ.

Không dùng `--no-version-check` như cách thông thường để “chữa” candidate không đáp ứng ràng buộc. Cần tìm lý do ràng buộc tồn tại, nâng package/mã thích hợp hoặc xác minh rồi thay đổi hợp đồng phiên bản có chủ đích.

## 6. Chọn đường nâng cấp và khoanh vùng thay đổi

### 6.1 Đọc đúng release notes

Kế hoạch cần tổng hợp thay đổi từ engine/core, adapter và từng package đang nâng, không chỉ changelog core. Những điểm thường cần tìm gồm:

- Cú pháp/field bị deprecated hoặc bị bỏ.
- Behavior flag đổi mặc định, cách parse/compile và phạm vi Jinja.
- Signature macro, dispatch, test arguments và custom materialization.
- Cách quote identifier, cast dữ liệu, DDL và incremental strategy.
- Hành vi artifact/log, selector, retry và orchestration API.
- Driver, phương thức xác thực, connection/session và quyền nền tảng.

Không mặc định mọi thay đổi đều tác động dự án. Dùng inventory để chỉ ra model, macro, cấu hình hoặc công cụ nào thực sự dựa vào hành vi được nêu. Cũng không mặc định “patch” không cần kiểm thử nếu bản sửa chạm đúng đường thực thi quan trọng của dự án.

Nếu khoảng nâng cấp dài, cần đọc các thay đổi trung gian theo hướng dẫn. Có thể thử qua từng mốc để thu hẹp nguyên nhân khi có quá nhiều khác biệt, nhưng không cần triển khai mọi mốc trung gian vào production chỉ để làm theo một nghi thức.

### 6.2 Ma trận candidate phải gồm những bộ được hỗ trợ

Một ma trận thử nghiệm có thể là:

| Bộ | Runtime/core/adapter | Package | Mục tiêu |
|---|---|---|---|
| B0 | Bộ hiện tại đã cố định | P0 hiện tại | Lấy baseline |
| C1 | Bộ runtime candidate được hỗ trợ | P0 nếu vẫn hợp lệ | Thu hẹp ảnh hưởng của runtime/adapter |
| C2 | Bộ runtime candidate được hỗ trợ | P1 candidate | Đánh giá thay đổi package |
| Cfinal | Bộ phát hành cuối, gồm mọi sửa tương thích cần thiết | Tập cuối đã lock | Xác nhận đúng đơn vị sẽ triển khai |

Không phải mọi ô đều thực hiện được: package P0 có thể không hỗ trợ runtime mới hoặc adapter mới yêu cầu dependency chung khác. Khi đó nâng một nhóm có ràng buộc đi cùng nhau, ghi rõ không thể tách riêng và dùng diff/kiểm thử để điều tra. Không ép một tổ hợp không được hỗ trợ chỉ để có bảng “mỗi lần đổi đúng một gói”.

Sau khi sửa thêm mã, behavior flag hoặc lock file, bằng chứng trước đó không tự áp cho Cfinal. Cần chạy lại những kiểm tra bị thay đổi tác động và xác nhận bộ cuối. Một candidate tạm thời đã pass không phải đơn vị phát hành nếu nội dung sau đó còn đổi.

### 6.3 Tách migration cú pháp với thay đổi nghiệp vụ khi có thể

Nếu R61 chưa parse được dưới candidate vì cú pháp cũ, có thể cần một revision tương thích riêng. Ghi rõ revision đó và loại thay đổi mong muốn giữ nguyên nghĩa dữ liệu. Không tiếp tục báo “cùng R61 nguyên vẹn” nếu đã sửa YAML hoặc macro.

Một thay đổi cú pháp tưởng nhỏ vẫn có thể đổi scope test hoặc cấu hình. Review cần đối chiếu tài nguyên được phát hiện/chọn và SQL/ngữ nghĩa thực tế. Công cụ autofix hỗ trợ tạo diff, nhưng kết quả của công cụ không tự là bằng chứng mọi trường hợp đã được chuyển đúng.

## 7. Kiểm tra parse, deprecation và compile

### 7.1 Bắt đầu từ môi trường sạch, tách output

Baseline và candidate cần output/log/cache riêng để không ghi đè artifact hoặc dùng nhầm kết quả. Package install directory và checkout cũng cần được tổ chức sao cho thay một bên không sửa đầu vào bên kia.

Một cache parsing cũ có thể không dùng được sau nâng cấp hoặc che mất bước quan sát cần thiết. Dùng chế độ kiểm tra sạch mà engine hỗ trợ khi xác nhận candidate; không lấy một lần dùng cache nhanh làm bằng chứng duy nhất. Việc dọn cache phải giới hạn đúng thư mục công việc, không xóa rộng theo phỏng đoán.

### 7.2 Liệt kê deprecation bằng cờ đúng phiên bản

Ví dụ cho Core 1.x ở các phiên bản hỗ trợ các cờ tương ứng, chưa thực thi:

```sh
dbt parse --no-partial-parse --show-all-deprecations
```

Tài liệu [Deprecations](https://docs.getdbt.com/reference/deprecations) mô tả cách hiển thị đầy đủ và cũng nêu khác biệt cờ ở engine mới. Cần kiểm tra `--help` và hướng dẫn của runtime định dùng, không sao chép mọi cờ từ một dòng sang dòng khác.

Parse đạt giúp xác nhận một lớp cú pháp/cấu hình, không thực thi model để kiểm tra dữ liệu. Cảnh báo deprecated còn tồn tại có thể cần được sửa trước mốc engine loại bỏ hành vi đó; chính sách phát hành nên ghi warning nào được chấp nhận tạm và lý do, thay vì tắt mọi warning.

### 7.3 Compile và kiểm tra SQL quan trọng

Ví dụ lệnh minh họa cho target riêng đã được cấp đúng:

```sh
dbt compile --target upgrade_candidate --select "+mart_daily_completed_orders"
```

Compile có thể cần metadata/introspection từ nền tảng tùy dự án. Nó không phải một sandbox offline cho mọi macro. Credential của candidate cần giới hạn ở phạm vi thử nghiệm, kể cả trước lệnh build.

Khi so SQL baseline/candidate, nên chú ý:

- Tên nguồn/đích đã resolve có đúng môi trường không.
- Join, điều kiện lọc, cast và phép tính có thay đổi nghĩa không.
- Nhánh incremental/full refresh có SQL hợp lệ và phạm vi đúng không.
- Macro từ package/dispatch có được resolve tới implementation mong muốn không.
- DDL/DML và câu introspection có yêu cầu quyền hoặc cú pháp mới không.

Diff văn bản có ích để tìm vùng đổi, nhưng whitespace, alias tạm hoặc thứ tự render khác không tự là lỗi. Ngược lại, SQL nhìn gần như nhau vẫn có thể có thay đổi ngữ nghĩa null, precision hoặc timezone. Cần chuyển câu hỏi từ “diff nhiều hay ít” sang “hợp đồng nào có thể thay đổi”.

### 7.4 Số lượng test có thể thay đổi mà không phải mất test

Engine/phiên bản có thể bổ sung loại test hoặc thay cách phân loại tài nguyên. Một lệnh test không tách rõ loại có thể chọn thêm công việc so với baseline. Hướng dẫn [Upgrading to v1.8](https://docs.getdbt.com/docs/dbt-versions/dbt-upgrade/upgrading-to-v1.8) là một ví dụ lịch sử về sự xuất hiện native unit test và cách phân biệt data test.

Khi kiểm tra coverage, so định danh và loại tài nguyên được chọn theo mục tiêu, không chỉ tổng số dòng log. Một test bị đổi tên, không được chọn, disabled hoặc bị skipped có ý nghĩa khác nhau. Không đếm test compile thành công như đã pass kiểm tra dữ liệu.
## 8. Thực thi trên môi trường có trạng thái phù hợp

### 8.1 Build mới không kiểm tra đủ đường incremental

Một namespace trống buộc model incremental đi qua đường tạo mới. Nếu candidate xây thành công ở đó, nó chưa chứng minh có thể cập nhật bảng production đã tồn tại với schema, index, quyền và dữ liệu cũ.

Đường nâng cấp có trạng thái cần chuẩn bị T61 tương đương riêng cho B0 và C0, rồi cập nhật bằng S62. Các khác biệt về ownership, schema change, unique key hoặc kiểu cột phải được giữ ở mức phù hợp với mục tiêu kiểm thử. Nếu đã “sửa sạch” mọi trạng thái cũ trước thử nghiệm, có thể bỏ mất chính điều kiện khiến production lỗi.

Khi không có clone native, có thể tạo bản tương đương bằng một quy trình sao chép hoặc dựng trạng thái có kiểm soát. Cách đó cần xác minh metadata nào không được sao chép, nhất là grants, index, partition hoặc properties của table format. Không gọi một bản chỉ có cùng số dòng là một bản clone tương đương hoàn toàn.

### 8.2 Đủ dữ kiện để kiểm tra bộ lọc incremental của fixture

Ngoài source_version theo từng order_id, fixture cung cấp `change_seq` tăng trên toàn nguồn, không null, với thứ tự cam kết của riêng tình huống này:

| Khóa | `change_seq` trong S61 | `change_seq` trong S62 |
|---|---:|---:|
| O1001 | 1 | 1 |
| O1002 | 2 | 2 |
| O1003 | 3 | 5 |
| O1004 | 4 | 4 |
| O1005 | Không có | 6 |

Nguồn S62 vẫn chỉ có một dòng hiện tại cho mỗi khóa. Phiên bản cũ O1003/change_seq 3 đã được thay bằng dòng version 2/change_seq 5. Snapshot và chuỗi thay đổi đã hoàn tất, không có thay đổi mới trong lúc thử; không có hard delete hoặc sequence cấp trước rồi commit muộn trong fixture.

Một model incremental PostgreSQL minh họa có thể dùng:

```sql
{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='delete+insert'
) }}

select
    order_id,
    order_date,
    status,
    gross_amount,
    discount_amount,
    gross_amount - discount_amount as net_amount,
    source_version,
    change_seq
from {{ ref('stg_orders') }}
{% if is_incremental() %}
where change_seq > (
    select coalesce(max(change_seq), 0)
    from {{ this }}
)
{% endif %}
```

Bài giả định đã chọn cặp adapter/runtime hỗ trợ `delete+insert` với ngữ nghĩa cần dùng; đây không phải chiến lược mặc định cho mọi adapter. Unique key phải thực sự duy nhất, không null trong batch và đích. Không coi cấu hình là một constraint vật lý tự bảo vệ mọi lỗi.

Từ T61, max change_seq là 4 nên đường incremental chọn O1003/change_seq 5 và O1005/change_seq 6. Nó thay O1003, thêm O1005, giữ ba khóa còn lại. Sau đó max là 6. Chạy lại với cùng S62 trả batch rỗng và không được làm mất đích hoặc tạo bản sao.

Đây là hợp đồng đủ dữ kiện cho fixture; không phải một watermark an toàn chung cho mọi nguồn. Nếu sequence có thể được cấp trước commit, dữ liệu nguồn bị giới hạn retention, checkpoint không nguyên tử hoặc có hard delete, cần thiết kế khác. Timestamp cập nhật cũng không tự có cùng bảo đảm với change_seq đã được định nghĩa trong bài.

### 8.3 Downstream phải nhận đủ thay đổi lịch sử

Mart của fixture được cấu hình dựng lại toàn bộ từ fact sau cập nhật. Nhờ đó, ngày 2026-08-01 nhận O1005 đến muộn và ngày 2026-08-02 nhận thay đổi trạng thái/giá trị O1003.

Nếu mart production là incremental, cần kiểm thử cách xác định ngày/partition bị ảnh hưởng. Chỉ chọn “ngày mới nhất” có thể bỏ O1005 hoặc giữ tổng cũ cho ngày 1. Một upgrade có thể không tạo ra lỗi này, nhưng bài kiểm thử đúng phải phát hiện nó nếu đang tồn tại.

Nếu B0 và C0 cùng cho mart sai so với kỳ vọng S62, đó là lỗi so với oracle nghiệp vụ dù không phải regression riêng của candidate. Không cho phép C0 phát hành chỉ vì nó sai giống baseline nếu tiêu chí phát hành yêu cầu các điều kiện đó đạt.

### 8.4 Kiểm tra các đường đặc biệt thật sự được sử dụng

Ngoài fixture, chọn kiểm thử cho những tính năng dự án có dùng: snapshot lịch sử, seed đổi schema, incremental schema change, model contract, unit test, Python model nếu nền tảng hỗ trợ, custom materialization hoặc hook thay quyền.

Không cần tạo một bộ kiểm thử mọi tính năng dbt nếu chúng không thuộc dự án. Cũng không bỏ qua một đường đặc biệt chỉ vì nó ít chạy: một snapshot cập nhật hàng ngày hoặc một full refresh hàng tháng có thể là điểm đầu tiên lộ lỗi sau khi đã triển khai.

## 9. So sánh dữ liệu có ý nghĩa

### 9.1 Kiểm tra hạt trước khi nối so sánh

Để so fact theo order_id, trước hết kiểm tra baseline và candidate đều không null và duy nhất ở order_id. Nếu một bên có duplicate, phép join có thể nhân dòng và làm báo cáo sai. Không tự deduplicate để diff trông sạch hơn khi uniqueness là một yêu cầu cần kiểm tra.

Với một model hạt nhiều cột, dùng đủ khóa đã định nghĩa, không chọn một cột tiện có tên `id`. Với dữ liệu không có khóa ổn định, có thể cần so multiset theo schema/giá trị chuẩn hóa phù hợp, đồng thời hiểu ảnh hưởng duplicate.

So tổng và số dòng là bước quan sát nhanh, nhưng các lỗi tăng/giảm có thể bù nhau. Với S62, candidate có 5 dòng và tổng 375 vẫn có thể sai nếu O1001 thiếu 5 và O1003 thừa 5.

### 9.2 Diff theo khóa và null một cách tường minh

Ví dụ PostgreSQL sau giả định hai relation đã có uniqueness và cùng kiểu dữ liệu cần so. Nó chưa thực thi:

```sql
with b as (
    select order_id, order_date, status,
           gross_amount, discount_amount, net_amount,
           source_version, change_seq
    from upgrade_b0_finance.fct_orders
),
c as (
    select order_id, order_date, status,
           gross_amount, discount_amount, net_amount,
           source_version, change_seq
    from upgrade_c0_finance.fct_orders
)
select
    coalesce(b.order_id, c.order_id) as order_id,
    b.net_amount as baseline_net,
    c.net_amount as candidate_net,
    b.status as baseline_status,
    c.status as candidate_status
from b
full outer join c on c.order_id = b.order_id
where b.order_id is null
   or c.order_id is null
   or b.order_date is distinct from c.order_date
   or b.status is distinct from c.status
   or b.gross_amount is distinct from c.gross_amount
   or b.discount_amount is distinct from c.discount_amount
   or b.net_amount is distinct from c.net_amount
   or b.source_version is distinct from c.source_version
   or b.change_seq is distinct from c.change_seq;
```

Các schema trong ví dụ là namespace đã giả định cho kiểm thử, không phải các tệp hay database đã được tạo. Không thể chạy câu diff này qua mọi nền tảng nếu chúng không hỗ trợ truy cập hai namespace theo cú pháp đó.

`IS DISTINCT FROM` giúp giữ khác biệt null thay vì để phép `!=` cho kết quả chưa biết. FULL OUTER JOIN giữ cả khóa thiếu và khóa thừa. Nếu kiểu dữ liệu baseline/candidate khác, phải đánh giá đó là một phát hiện tương thích trước khi cast cho chúng bằng nhau.

### 9.3 Quy tắc chuẩn hóa cần được định nghĩa trước

Các cột như thời điểm nạp, invocation ID hoặc tên namespace có thể cố ý khác giữa hai lần chạy. Cần phân loại cột nghiệp vụ phải bằng, cột vận hành được phép khác và điều kiện hợp lệ của mỗi nhóm.

Đừng bỏ mọi cột có diff sau khi nhìn kết quả. Nếu phải dùng tolerance cho số floating point, xác định lý do, đơn vị, công thức và ngưỡng theo yêu cầu của chỉ số trước khi chấm candidate. Với numeric của fixture, phép so là chính xác; bài không có một tolerance tự do để che sai lệch tiền.

Timezone, collation, case, encoding, empty string và NULL có thể làm thay đổi ý nghĩa. Một bước chuẩn hóa chỉ nên loại bỏ khác biệt biểu diễn đã được hợp đồng cho phép, không tự gộp các giá trị nghiệp vụ khác nhau.

### 9.4 Oracle độc lập cho fixture

Với S62, có thể đối chiếu fact với bảng expected chứa năm khóa và các giá trị đã nêu; mart với hai dòng ngày count/net là 2/150 và 2/145. Việc baseline/candidate bằng nhau và việc từng bên đạt expected là hai kiểm tra riêng.

Một báo cáo kiểm thử nên giữ số khóa thiếu/thừa, số giá trị khác và nhóm cột bị ảnh hưởng. Lấy mẫu có thể giúp điều tra, nhưng không nói đã đối chiếu toàn bộ nếu chỉ so một phần dữ liệu.

### 9.5 Trường hợp biên cần cho macro

Giả sử dự án dùng một package nội bộ học tập có macro tính net. Hợp đồng của macro là phép trừ với null propagation: nếu gross hoặc discount null, net là null; số 0 là giá trị hợp lệ. Đây là một tình huống riêng, không thêm dòng vào tổng S61/S62.

| Gross | Discount | Kỳ vọng theo hợp đồng macro học tập |
|---:|---:|---:|
| 100 | 20 | 80 |
| 0 | 0 | 0 |
| 100 | 100 | 0 |
| 100 | null | null |
| null | 10 | null |

Nếu candidate macro tự đổi discount null thành 0, dòng 100/null cho 100 thay vì null. Fixture chính không có null nên có thể không phát hiện; test trường hợp biên mới chỉ ra khác biệt. Đây là ví dụ giả định về package nội bộ, không phải tuyên bố rằng một bản dbt_utils cụ thể đã đổi theo cách đó.

Đổi tên đối số macro cũng có thể làm caller dùng keyword cũ lỗi dù caller positional còn chạy. Inventory nên biết dự án gọi những macro/API nào, không chỉ số package đã cài.

## 10. Kiểm tra artifact và tích hợp bên ngoài

### 10.1 Dữ liệu đúng nhưng công cụ giám sát có thể hỏng

Orchestrator, catalog, hệ thống lineage, quality dashboard hoặc công cụ chọn state có thể đọc manifest/run results/log. Engine mới có thể tạo schema hoặc trường khác với parser hiện tại. Cần kiểm tra các consumer metadata cùng với dữ liệu đích.

Tài liệu [About dbt artifacts](https://docs.getdbt.com/reference/artifacts/dbt-artifacts) nêu metadata phiên bản và việc artifact được version độc lập. Công cụ tích hợp nên nhận diện `dbt_schema_version`, kiểm tra các trường cần dùng và báo không hỗ trợ khi cần, thay vì mặc định parse lỗi thành kết quả xanh.

Trong so sánh, invocation ID và generated_at giữa B0/C0 thường khác nhau. Chúng cần để xác minh nguồn gốc từng bundle, không phải cột mà hai bundle phải trùng. Còn `unique_id`, loại tài nguyên, phụ thuộc, status và tập chọn phải được đọc theo mục tiêu kiểm thử cụ thể.

### 10.2 So tập công việc chứ không chỉ một exit code

Một candidate có exit code 0 nhưng không chọn một test quan trọng chưa đủ tương đương baseline. Cần so tập model/test dự kiến với kết quả thực tế; giữ rõ pass, fail, warn, error, skipped và thiếu kết quả theo schema/cơ chế tương ứng.

Các bộ lọc resource type, test type, selector mặc định hoặc behavior flag có thể ảnh hưởng phạm vi. Nếu một test đổi unique_id do cách đặt tên hoặc cấu hình, cần đánh giá nó là tài nguyên mới, bị mất hay được ánh xạ có chủ đích; không âm thầm bỏ mọi unmatched khi join.

Test compile thành công không có nghĩa test dữ liệu đã được thực thi. Bảng catalog có đối tượng không chứng minh build cuối đã đạt chất lượng. Mỗi artifact có vai trò và invocation riêng cần giữ khi ghép bằng chứng.

### 10.3 Kiểm tra state/defer với artifact đúng vai trò

Nếu pipeline dùng state comparison hoặc defer, cần thử đường đó với manifest baseline thực tế mà candidate sẽ đọc. Một candidate chạy toàn bộ DAG không dùng state có thể pass nhưng job slim CI thực tế vẫn gặp vấn đề tương thích artifact hoặc tham chiếu.

Khả năng đọc artifact cũ/mới phụ thuộc cặp engine/schema và tính năng đang dùng. Không kết luận mọi cặp đều không tương thích; cũng không mặc định chúng luôn dùng chung được. Cần kiểm tra đúng tổ hợp trong kế hoạch phát hành, gồm cả giai đoạn mixed-version nếu các environment nâng ở những thời điểm khác nhau.

Giữ baseline state ở nơi không bị output candidate ghi đè. Các lựa chọn state/defer còn có thể làm một phần tham chiếu tới dữ liệu ngoài namespace candidate; dữ liệu dùng để so sánh cần ghi rõ những phụ thuộc đó thay vì gọi mọi đầu ra là hoàn toàn độc lập.

### 10.4 Hợp đồng CLI và API điều phối

Nếu orchestrator gọi CLI, kiểm tra tên cờ, vị trí cấu hình, profile resolution, exit code và cách cancel/timeout. Nếu gọi API chương trình hoặc plugin nội bộ, cần xem đó là giao diện được hỗ trợ hay phụ thuộc implementation detail.

Một thay đổi engine có thể cần thay cách đóng gói hoặc gọi công cụ, không chỉ đổi version trong requirements. Phần này cần được thử trên runtime tương đương worker thực tế, kể cả môi trường network/identity phù hợp; một lần chạy từ máy cá nhân không chứng minh scheduler service account sẽ hoạt động.

## 11. Kiểm tra hiệu năng và tác động vận hành

So hiệu năng cần điều kiện đủ tương đồng: snapshot, kích thước dữ liệu, trạng thái bảng, compute, concurrency, materialization và tác động cache. Không so baseline full refresh với candidate incremental rồi gọi đó là cải thiện do nâng cấp.

Có thể đo tổng thời gian, thời gian node quan trọng, queue/lock wait, số query, lượng scan và chỉ số chi phí mà adapter/nền tảng thực sự cung cấp. Cần giữ đơn vị và nguồn đo, không suy tiền chỉ từ số giây chạy hoặc gộp rows_affected không áp dụng thành số dòng dữ liệu.

Một thử nghiệm nhỏ giúp tìm lỗi chức năng nhưng không chứng minh đáp ứng tải production. Nếu candidate đổi cách MERGE, schema sync hoặc introspection, cần dữ liệu/cấu trúc đủ đại diện để đo đúng đường đó.

Đặt ngưỡng chấp nhận theo SLA/ngân sách của dự án và độ biến động đo được, không theo một phần trăm tùy ý sau khi thấy kết quả. Với thay đổi không ảnh hưởng đường hiệu năng quan trọng, có thể giữ phạm vi đo phù hợp; không phải lần nâng cấp nào cũng cần một benchmark toàn bộ hệ thống nếu không có lý do.
## 12. Điều tra khác biệt thay vì thử đổi phiên bản ngẫu nhiên

### 12.1 Giữ một câu hỏi cho mỗi phép thử

Khi candidate lỗi, trước hết xác định lớp xảy ra: cài dependency, parse, compile, kết nối, SQL thực thi, dữ liệu, artifact hay orchestration. Lưu thông báo, query ID, revision, bộ cài và đầu vào của attempt đó trước khi sửa tiếp.

Nếu thay core, adapter, package và macro cùng lúc rồi chạy lại với nguồn khác, một lần pass mới khó giải thích nguyên nhân. Có thể tạo một phép tái hiện nhỏ hơn, giữ đúng kiểu dữ liệu và cấu hình gây lỗi. Không cần sao chép dữ liệu production đầy đủ để tái hiện một lỗi signature macro hoặc một cast cụ thể nếu một fixture nhỏ đủ đại diện.

Cần phân biệt lỗi do candidate với vấn đề môi trường kiểm thử: quyền thiếu, nguồn chưa cấp, namespace sai hoặc driver không được worker tải đúng. Sửa môi trường không tự chứng minh candidate không có regression; sau sửa vẫn cần kết quả của bộ cuối trên đúng kế hoạch.

### 12.2 Ưu tiên giao diện được hỗ trợ

Một macro dự án phụ thuộc thuộc tính nội bộ adapter hoặc cấu trúc Python không công khai có thể hỏng khi nâng runtime dù model SQL cơ bản vẫn được hỗ trợ. Cần tìm điểm phụ thuộc và chuyển sang giao diện được tài liệu hóa khi có thể.

Nếu package dùng dispatch hoặc override materialization, hãy kiểm tra implementation nào thực sự được chọn. Hai package có thể cung cấp macro trùng tên; một thay đổi thứ tự tìm kiếm hoặc cấu hình override có thể tác động nhiều model hơn phần diff của caller.

Không sửa trực tiếp mã trong thư mục package đã cài rồi quên đưa thay đổi vào đơn vị phát hành. Một fix cần nằm ở mã dự án có quản lý, một fork/revision package đã pin hoặc bản upstream thích hợp. Nếu không, lần `dbt deps` sau có thể làm mất fix mà lock vẫn trông như trước.

### 12.3 Thay đổi surrogate key cần kế hoạch dữ liệu

Một package nâng cấp có thể thay cách hash, xử lý null/empty hoặc chuyển kiểu của một macro tạo khóa. Đây là nhóm hành vi cần kiểm tra nếu dự án dùng macro đó; bài không khẳng định package cụ thể nào đã có thay đổi như vậy ở một bản nào.

Nếu key mới khác key cũ, incremental có thể xem cùng một thực thể là dòng mới, join downstream có thể không khớp và snapshot có thể sinh thêm phiên bản ngoài dự kiến. Không giải quyết chỉ bằng cách đổi tên macro để compile pass.

Cần đối chiếu key cũ/mới trên trường hợp thường và biên, xác định có chủ đích giữ hành vi cũ hay migrate, rồi lập kế hoạch backfill/rebuild/ánh xạ cho các tài nguyên liên quan. Xóa và dựng lại snapshot lịch sử không phải một giải pháp mặc định, vì nguồn hiện tại có thể không còn đủ lịch sử để tái tạo.

### 12.4 Autofix là một thay đổi cần review

Công cụ tự sửa deprecation có thể giảm công sức, nhưng cần chạy trên checkout/nhánh đã tách và giữ diff cụ thể. Review xem công cụ đã đổi field nào, ở scope nào, có chạm package hay business config không và còn cảnh báo chưa giải quyết nào.

Nếu công cụ sửa cú pháp nhưng candidate vẫn có test thiếu hoặc dữ liệu khác, không gán pass chỉ vì bước autofix hoàn tất. Sau mọi sửa tương thích, phải xác nhận đúng Cfinal bằng các kiểm tra bị tác động. Không tái sử dụng một báo cáo của candidate trước sửa như thể nó đã kiểm tra nội dung mới.

## 13. Đặt điều kiện phát hành có thể kiểm tra lại

### 13.1 Một ma trận bằng chứng cho Cfinal

| Nhóm | Bằng chứng đạt trong kế hoạch học tập | Điều không được thay thế cho bằng chứng đó |
|---|---|---|
| Bộ cài | Engine/adapter/runtime được định danh; dependency hợp lệ theo hỗ trợ | Chỉ “pip install thành công” |
| Package | Khai báo và lock cuối đã review, đúng nội dung được kiểm thử | Chỉ một tên package hoặc version range |
| Cú pháp | Parse đạt; deprecation được xử lý theo policy | Chỉ dùng lại cache không rõ nguồn |
| SQL/quyền | Compile và thực thi ở target phù hợp, đích/nguồn đúng | Chỉ xem SQL có vẻ giống baseline |
| Dựng mới | B0 và Cfinal từ S62 đạt oracle fixture | Chỉ baseline/candidate bằng một tổng |
| Incremental | T61 sang S62 đạt, O1003 được thay và O1005 được thêm | Chỉ build trên schema trống |
| Chạy lặp | Cùng S62 không tăng dòng hoặc làm đổi giá trị ngoài hợp đồng | Chỉ một lần incremental có exit code 0 |
| Test | Đúng tập dự kiến có kết quả chấp nhận theo policy | Chỉ số tổng test mà không biết loại/phạm vi |
| Tích hợp | Artifact/log/state/orchestrator đọc và xử lý đúng candidate | Chỉ dữ liệu đích đúng nhưng dashboard chất lượng mất kết quả |
| Vận hành | Có kiểm tra tải phù hợp, rollout và quay lui rõ | Chỉ một lần chạy nhỏ trên máy cá nhân |

Ma trận này là tiêu chí học tập. Dự án thực cần điều kiện tương ứng với tính năng và mức tác động của nó. Nếu một nhóm không áp dụng, ghi lý do cụ thể thay vì tự xem mọi nhóm là đã đạt.

Có thể dùng ba trạng thái kết luận:

- **Đạt trong phạm vi:** bằng chứng đầy đủ cho phạm vi kế hoạch và không có vi phạm tiêu chí.
- **Chưa đạt:** có phát hiện cụ thể vi phạm hợp đồng.
- **Chưa đủ bằng chứng:** một bước chưa chạy, môi trường chưa tương đương hoặc kết quả không xác minh được.

“Chưa đủ bằng chứng” không được tự chuyển thành đạt. Nó cũng không nhất thiết là lỗi runtime candidate: có thể cần bổ sung dữ liệu, cấu hình hoặc kiểm thử để trả lời câu hỏi còn thiếu.

### 13.2 Một ví dụ ứng viên dựng mới pass nhưng cập nhật sai

Xét **kịch bản giả định độc lập**: Cbad dựng mới từ S62 đúng, nhưng đường incremental của nó append batch thay đổi thay vì thay theo order_id. Đích bắt đầu là T61, batch được chọn đúng O1003 net 55 và O1005 net 50.

Sau một lần append:

```text
số dòng fact = 4 + 2 = 6
net fact    = 320 + 55 + 50 = 425
```

O1003 tồn tại hai dòng: bản cũ OPEN/net 50 và bản mới COMPLETED/net 55. Các giá trị đúng cần có là 5 dòng và tổng 375. Unique test theo order_id sẽ phát hiện vấn đề nếu đã chạy trên đúng fact và có kết quả được kiểm tra.

Mart chỉ giữ COMPLETED có thể vẫn tổng 295 trong kịch bản này, vì bản O1003 cũ OPEN không góp vào mart. Nghĩa là một tổng mart đúng không đủ xác nhận fact không bị trùng hoặc mọi đường tương thích đã đạt.

Đây là lỗi do bài giả lập để luyện kiểm tra, không phải kết quả chạy hay nhận xét về một adapter/package có thật. Không dùng nó để kết luận mọi chiến lược append sai; append có thể đúng cho một hạt sự kiện bất biến khác. Nó sai với mục tiêu cập nhật order_id đã có của fixture này.

### 13.3 Hồ sơ kết quả phải gắn đúng bộ phát hành

Một hồ sơ rút gọn có thể ghi:

```yaml
upgrade_id: upgrade-training-61
project_revision: R61
baseline_bundle: B0
candidate_bundle: Cfinal
input_snapshots:
  - S61
  - S62
paths_checked:
  - fresh_build_from_S62
  - incremental_T61_to_S62
  - repeat_incremental_on_S62
expected_final_fact_rows: 5
expected_final_fact_net: 375
expected_final_mart_net: 295
result: PENDING_EXECUTION
```

Đây là metadata do kế hoạch học tập đặt, không phải file cấu hình chuẩn dbt. `PENDING_EXECUTION` phản ánh đúng việc bài chưa chạy kiểm thử; không ghi PASS hoặc chữ ký chấp thuận giả định.

Trong một hồ sơ thực tế, B0/Cfinal phải được nối tới phiên bản/digest/lock cụ thể, thêm target, attempt/invocation, artifact, số đo và phát hiện. Một nhãn Cfinal đơn lẻ không đủ xác định bộ cài nếu nội dung có thể thay mà không đổi nhãn.

## 14. Triển khai từng phần và theo dõi production

### 14.1 Canary cần phản ánh đường thực thi thật

Canary là một phạm vi triển khai nhỏ được chọn để giảm tác động và quan sát trước khi mở rộng. Nó có thể là một nhóm model, một job hoặc một environment đại diện, tùy kiến trúc. Không chọn chỉ những model đơn giản nếu các rủi ro chính nằm ở incremental, snapshot hoặc macro đặc biệt.

Nếu canary ghi production, cần quyền và cơ chế công bố theo đường triển khai đã được tổ chức quản lý. Nếu chạy shadow trong namespace riêng, cần biết nó có thực sự dùng cùng nguồn/cấu hình đại diện hay không và không để consumer vô tình đọc dữ liệu thử nghiệm.

B0 và Cfinal không được cùng sửa một relation chỉ để “so sánh song song”. Cần output riêng hoặc một protocol điều phối đúng phạm vi. Hai job thành công nhưng ghi đè nhau sẽ làm mất khả năng đối chiếu và có thể gây trạng thái dữ liệu lẫn lộn.

### 14.2 Một lần nightly không bao phủ mọi lịch chạy

Dự án có thể có job hourly, daily, weekly, snapshot và bảo trì. Một candidate pass một lần daily chưa chứng minh các đường ít chạy đã hoạt động. Kế hoạch theo dõi cần xét các lịch/tính năng bị tác động, có thể kiểm thử trước trong môi trường đại diện thay vì chờ production lộ lỗi sau nhiều tuần.

Các dấu hiệu cần quan sát có thể gồm test mới fail, nguồn bị resolve khác, số dòng/khóa ngoài khoảng hợp đồng, lỗi artifact parser, schema change, runtime và queue wait tăng. Dùng ngưỡng đã định nghĩa cho dự án; không thay ngưỡng sau mỗi cảnh báo để duy trì màu xanh.

### 14.3 Mixed-version cần một kế hoạch riêng

Trong giai đoạn nâng cấp, dev/CI có thể dùng candidate còn production dùng baseline. Nếu các job chia sẻ manifest state, deferred relation hoặc một catalog, cần kiểm tra tổ hợp giao tiếp đó. Không copy artifact candidate vào vị trí baseline rồi khiến job cũ đọc nó ngoài kế hoạch.

Cũng cần giữ phạm vi writer: một scheduler dùng runtime cũ không được âm thầm tiếp tục cập nhật cùng bảng trong khi một job mới đang migration. Tính tương thích cài đặt không giải quyết tranh chấp dữ liệu giữa các job.

Nếu dịch vụ quản lý release track, phạm vi pin/rollback có thể khác workflow tự quản lý. Cần biết có thể chọn lại runtime nào, trong bao lâu, ai quản lý và dữ liệu đã ghi có bị tác động ra sao. Không hứa quay lui về một binary không còn sẵn trong dịch vụ.

## 15. Quay lui: khôi phục bộ cài và kiểm tra trạng thái dữ liệu

### 15.1 Giữ bản trước khi cần đến

Kế hoạch rollback nên có bộ runtime baseline, dependency/lock, mã, cấu hình và thông tin khởi chạy tương ứng. Với môi trường self-hosted, một artifact/image bất biến có thể giúp quay lại bộ cài. Với dịch vụ được quản lý, dùng đường version/track mà dịch vụ thực sự hỗ trợ.

Đồng thời cần biết candidate đã thay đổi dữ liệu/metadata nào. Adapter mới có thể tạo cấu trúc, properties hoặc grant khác; package mới có thể đổi key hoặc dữ liệu lịch sử. Khôi phục mã và package cũ không tự đưa bảng về trạng thái trước.

### 15.2 Phân loại tác động trước khi rollback

| Tác động quan sát | Điều cần đánh giá |
|---|---|
| Candidate chưa ghi dữ liệu | Có thể đổi runtime/mã về baseline rồi chạy lại phù hợp |
| Chỉ ghi namespace thử riêng | Cần giữ bằng chứng và quản lý cleanup đúng phạm vi |
| Đã cập nhật production đúng một phần | Cần đối chiếu khóa/partition và quyết định tiếp tục hay phục hồi |
| Đã đổi schema/key/table property | Cần khả năng baseline đọc/ghi cấu trúc mới hoặc migration ngược |
| Đã cập nhật snapshot lịch sử | Cần bảo toàn dải hiệu lực và bản dữ liệu có thể phục hồi |
| Đã công bố cho downstream | Cần xem những đầu ra nào phải tính lại hoặc chuyển phiên bản |

Không rollback bằng cách thả toàn bộ schema rồi dựng lại từ nguồn hiện tại nếu nguồn không còn đủ lịch sử. Không full refresh snapshot như một thao tác sửa chung cho mọi loại tài nguyên. Khả năng restore/time travel/backup phụ thuộc nền tảng và thời hạn giữ dữ liệu thực tế.

### 15.3 Điều kiện tiếp tục sau quay lui

Xác minh không còn job candidate hoặc query remote đang có thể ghi muộn. Đối chiếu target, principal, checkpoint/watermark và artifact của bộ đang phục vụ. Một task client đã thoát không luôn chứng minh query trên warehouse đã kết thúc.

Chạy các kiểm tra cần thiết trên trạng thái sau rollback, không chỉ xác nhận `dbt --version` đã hiện baseline. Nếu rollback runtime cũ vẫn giữ dữ liệu candidate, phải biết tổ hợp đó có được hỗ trợ và có đúng mục tiêu phục vụ hay chưa.

Hồ sơ nên giữ cả kết quả candidate, lý do dừng/mở rộng, tác động dữ liệu và các bước quay lui. Không xóa bằng chứng candidate chỉ vì đã quay về một runtime ổn định.

## 16. Một quy trình nâng cấp có thể chuyển giao

### Bước 1: Kiểm kê và xác định mục tiêu

Ghi B0 và lý do nâng cấp: tính năng cần dùng, sửa lỗi, vòng đời hỗ trợ hoặc yêu cầu nền tảng. Chọn candidate có phạm vi và tài liệu hỗ trợ rõ; không mặc định mục tiêu luôn là một tag mới nhất chưa được kiểm tra.

Nêu các đầu ra, SLA và công cụ tích hợp quan trọng. Xác định những đường có trạng thái hoặc override đặc biệt để chọn kiểm thử có ý nghĩa.

### Bước 2: Chuẩn bị candidate riêng

Tạo bộ cài/lock có thể truy vết, review các thay đổi trực tiếp và bắc cầu, tách namespace/runtime/output khỏi baseline. Đảm bảo credential không ghi vào production ngoài kế hoạch.

Giữ mã nghiệp vụ và snapshot ổn định cho phép so sánh; nếu cần sửa cú pháp tương thích, ghi revision mới và mục tiêu giữ nguyên nghĩa.

### Bước 3: Xử lý parse và deprecation

Parse sạch theo cờ của phiên bản, xem tài nguyên phát hiện được và warning. Review autofix nếu dùng, sửa đúng scope và lưu diff. Không tự bỏ version check hoặc tắt mọi warning để qua bước này.

### Bước 4: Compile và kiểm tra các đường nhạy cảm

Xem nguồn/đích resolve, SQL và macro implementation. Thực thi trong phạm vi kiểm thử với quyền/cấu trúc đủ đại diện. Compile pass là một bằng chứng trong chuỗi, không phải điểm kết thúc.

### Bước 5: Đối chiếu dữ liệu và trạng thái

Thử dựng mới, cập nhật từ trạng thái baseline, dữ liệu đến muộn, chạy lặp và những đường đặc biệt dự án có dùng. So baseline/candidate theo hạt và oracle nghiệp vụ. Giữ rõ khóa thiếu/thừa, null, kiểu dữ liệu và thay đổi được phép.

### Bước 6: Kiểm tra metadata và điều phối

Cho parser artifact, state/defer, scheduler và log collector đi qua đúng đường candidate thực tế. Kiểm tra đủ tập công việc dự kiến và các trạng thái không thành công/thiếu bằng chứng. Đo hiệu năng theo phạm vi tác động có lý do.

### Bước 7: Đánh giá Cfinal và chuẩn bị rollout

Chốt bộ cuối sau mọi sửa đổi; chạy lại kiểm tra bị tác động; ghi điều kiện đạt/chưa đạt/chưa đủ bằng chứng. Chuẩn bị canary, phạm vi mở rộng và phương án rollback có cả dữ liệu.

### Bước 8: Triển khai, quan sát và lưu hồ sơ

Triển khai đúng bộ đã kiểm thử, điều phối writer và xác minh consumer. Theo dõi các đường lịch/tính năng bị tác động, rồi mở rộng theo tiêu chí đã định. Giữ B0, bằng chứng và bản dữ liệu theo thời hạn cần phục hồi.

## 17. Các sai lầm thường gặp

| Cách làm | Hậu quả | Nguyên tắc sửa |
|---|---|---|
| Cài latest trực tiếp trên worker đang phục vụ | Mất baseline, dependency khó tái hiện | Chuẩn bị bộ candidate riêng và định danh thực tế |
| Ép số adapter bằng số core | Có thể loại một bộ hợp lệ hoặc tạo giả định sai | Đọc hợp đồng hỗ trợ của đúng adapter/bộ dependency |
| Có package-lock nên bỏ qua runtime lock | Core/adapter/driver vẫn có thể khác | Quản lý hai lớp dependency riêng |
| `dbt deps --upgrade` ở mọi deploy | Package phát hành có thể khác bộ đã kiểm thử | Resolve có chủ đích, review lock và phát hành tập đã chốt |
| Chỉ thử trên schema trống | Không kiểm tra đường incremental production | Chuẩn bị trạng thái trước tương đương để thử cập nhật |
| So dữ liệu từ hai snapshot khác nhau | Nhầm thay đổi nguồn với regression | Giữ đầu vào/cutoff và tham số đủ tương đồng |
| Chỉ so tổng cuối hoặc exit code | Bỏ lọt duplicate, test thiếu và khác biệt bù trừ | So hạt/khóa/giá trị, oracle và tập công việc |
| Sửa package trong thư mục cài | Fix mất ở lần cài lại, không có trong release | Đưa fix vào mã/revision có quản lý |
| Mọi diff SQL đều là lỗi | Tốn công với khác biệt biểu diễn | Đánh giá ngữ nghĩa và hợp đồng cụ thể |
| Dữ liệu bằng nhau nên bỏ parser artifact | Giám sát/điều phối có thể hỏng sau nâng | Kiểm tra consumer metadata và mixed-version |
| Rollback runtime là xong | Bảng có thể còn schema/dữ liệu candidate | Đánh giá và xác nhận cả trạng thái dữ liệu |

## 18. Bài tập tự thực hành

Các bài dùng R61, S61/S62, B0/C0 và các kịch bản đã cho; không cần cài hay chạy dbt. Không tự suy bộ phiên bản C0 tương thích nếu đề chưa cung cấp bằng chứng kiểm thử.

### Bài 1: Xác định đơn vị phát hành

Một nhóm chỉ lưu `packages.yml` với version range và nói candidate là “dbt mới nhất”. Họ không giữ package-lock, runtime dependency hay revision package Git đã resolve.

Hãy nêu những thông tin cần bổ sung để biết bộ nào đã được kiểm thử và triển khai. Vì sao package-lock, nếu được thêm vào, vẫn chưa đủ pin core/adapter/driver?

### Bài 2: Tính oracle fixture

Từ S61 và S62, tính số dòng fact, tổng net và tổng mart tương ứng. Với S62, cho biết hai dòng count/net của mart.

Vì sao tổng fact tăng 55 còn tổng mart tăng 105? Có được dùng tổng 375 làm kỳ vọng cho production khi chưa có dữ liệu production không?

### Bài 3: Dựng mới pass, incremental chưa biết

C0 dựng mới từ S62 đạt 5 dòng và tổng 375. Chưa có lần thử từ T61, chưa chạy lặp, chưa kiểm tra công cụ đọc manifest.

Có đủ bằng chứng kết luận C0 tương thích toàn bộ pipeline không? Hãy ghi kết luận phù hợp và ba nhóm kiểm tra còn thiếu.

### Bài 4: Candidate append sai

Đích là T61. Candidate chọn đúng O1003/change_seq 5 và O1005/change_seq 6 nhưng append, không thay khóa cũ.

Tính số dòng và tổng net fact sau cập nhật. Tại sao tổng mart chỉ giữ COMPLETED có thể vẫn là 295? Kiểm tra nào sẽ chỉ ra vấn đề mà tổng mart không phát hiện?

### Bài 5: Khác biệt null trong macro

Macro nội bộ baseline quy định gross/null cho net null. Candidate đổi thành coi discount null là 0. Fixture chính không có null và hai bên bằng nhau.

Có thể kết luận macro giữ nguyên mọi hành vi cần dùng không? Hãy viết kỳ vọng của trường hợp gross 100, discount null theo hợp đồng đã cho và cách phân loại candidate.

### Bài 6: Lock và lệnh deps

Một developer chạy `dbt deps --upgrade`, lock diff có thêm thay đổi package bắc cầu. CI tiếp tục dùng lock cũ từ commit trước, còn máy developer dùng lock mới và pass.

Kết quả đó đã kiểm tra đúng cùng candidate chưa? Cần chốt và kiểm tra lại những gì trước phát hành? Có nên bỏ lock file để môi trường nào cũng tự lấy bản mới nhất không?

### Bài 7: Dữ liệu đúng nhưng quality dashboard trống

Candidate tạo dữ liệu đúng trên fixture; manifest/run results dùng schema mà parser dashboard chưa hỗ trợ. Dashboard xử lý lỗi bằng cách không hiện dòng kết quả và pipeline vẫn mở cổng.

Lớp tương thích nào đang thiếu? Phải diễn giải bằng chứng và quyết định gate như thế nào khi parser chưa hiểu schema cần dùng?

### Bài 8: Rollback sau đổi cấu trúc

Candidate đã thay kiểu cột của một bảng production và ghi một phần dữ liệu. Job lỗi sau đó. Nhóm đổi image về B0 và tuyên bố đã rollback hoàn toàn.

Hãy nêu những điều chưa được thao tác đổi image chứng minh. Cần đánh giá những nguồn bằng chứng và phương án dữ liệu nào trước khi mở lại lịch?

## 19. Gợi ý tự đối chiếu

### Đáp án 1

Cần biết engine/core, adapter, dependency runtime/driver, runtime hệ thống hoặc image digest, revision mã, tập package đã resolve kể cả bắc cầu/Git/local, cấu hình và bộ đầu vào kiểm thử. Các nhãn B0/Cfinal phải trỏ tới những nội dung đủ định danh.

Package-lock thuộc dependency dbt do deps quản lý, không pin môi trường cài core/adapter/Python/driver. Hai lớp cần cơ chế cố định và kiểm kê tương ứng. Bỏ lock để mọi môi trường tự resolve mới không tạo ra cùng một candidate có thể kiểm chứng.

### Đáp án 2

S61 có 4 dòng fact, net 320; mart tổng 190, hai ngày lần lượt count 1/net 100 và count 1/net 90. S62 có 5 dòng fact, net 375; mart ngày 2026-08-01 count 2/net 150, ngày 2026-08-02 count 2/net 145, tổng 295.

Fact tăng 5 từ đổi discount O1003 và 50 từ O1005, tổng +55. Mart trước không chứa O1003 OPEN; sau có O1003 COMPLETED net 55, cộng O1005 net 50 nên tăng 105. Tổng 375 chỉ là kỳ vọng của S62 học tập, không áp cho production chưa cung cấp dữ liệu.

### Đáp án 3

Chỉ có bằng chứng cho đường dựng mới trong phạm vi fixture đã kiểm tra. Kết luận toàn pipeline hiện là chưa đủ bằng chứng. Cần thử cập nhật T61 sang S62 trên trạng thái tương đương, chạy lặp/kiểm tra hạt và dữ liệu, cùng kiểm tra artifact parser/điều phối và những tính năng khác thực sự thuộc dự án.

Một parse/compile/build pass cũng không thay việc kiểm tra đúng tập test và đối chiếu với oracle. Chỉ ghi đạt trong phạm vi đã có kết quả xác minh.

### Đáp án 4

Fact có 6 dòng, tổng 320 + 55 + 50 = 425, với hai bản O1003. Bản cũ OPEN/net 50 bị mart loại, bản mới COMPLETED/net 55 được giữ, nên mart có thể vẫn tổng 295 đúng theo phép tính fixture.

Unique test order_id, số dòng fact, phép đối chiếu theo khóa/hạt và tổng net fact sẽ phát hiện vấn đề. Một tổng mart đúng hoặc số dòng mart bằng 2 không đủ thay các kiểm tra đó.

### Đáp án 5

Chưa đủ. Fixture không có null nên không quan sát đường ngữ nghĩa đã đổi. Theo hợp đồng học tập, gross 100 và discount null cho net null; candidate cho 100 vi phạm hợp đồng giữ nguyên hành vi đó.

Nếu nhóm thật sự muốn đổi nghĩa null, cần một thay đổi nghiệp vụ được mô tả cùng kế hoạch dữ liệu/kiểm thử mới; không gọi nó là tương đương chỉ vì các dòng không null vẫn bằng nhau.

### Đáp án 6

Hai bên chưa kiểm tra cùng tập package. Cần review và chốt khai báo/lock cuối, ghi bộ runtime tương ứng, để CI cùng candidate đó rồi chạy lại các kiểm tra chịu ảnh hưởng, gồm macro/tài nguyên dùng package bắc cầu mới.

Không nên bỏ lock chỉ để tránh nhìn diff. Mục tiêu là phát hành đúng tập đã xác minh; tự resolve ở mỗi môi trường làm mất mục tiêu đó. Một lock cuối vẫn cần kiểm thử chức năng, không phải bằng chứng tự thân rằng code trong package đúng.

### Đáp án 7

Thiếu tương thích metadata/integration. Dữ liệu đúng chưa đủ cho pipeline có gate phụ thuộc parser. Cần hỗ trợ schema tương ứng hoặc điều chỉnh tích hợp được kiểm tra, giữ artifact gốc và kiểm tra tập kết quả thực tế.

Nếu parser chưa hiểu bằng chứng bắt buộc, gate phải báo chưa đủ bằng chứng/không thể quyết định đạt và giữ bước phụ thuộc theo policy. Không diễn giải danh sách trống do lỗi parse thành không có test fail.

### Đáp án 8

Đổi image chỉ khôi phục một phần runtime, chưa chứng minh schema, dữ liệu, grants, snapshot/checkpoint hoặc downstream đã quay về trạng thái mong muốn. Cần đối chiếu query history/artifact, các thao tác đã commit, trạng thái relation và consumer, đồng thời xác minh query candidate không còn ghi muộn.

Đánh giá baseline có đọc/ghi được cấu trúc mới không, dữ liệu nào cần restore/rebuild/backfill, nguồn lịch sử và bản trước có đủ không, phương án migration ngược có được hỗ trợ không. Sau đó kiểm tra trạng thái sau phục hồi trước khi bật lại lịch; không drop lịch sử theo phỏng đoán.

## 20. Giữ bằng chứng gắn với đúng bộ được nâng cấp

Một lần nâng cấp có thể đánh giá lại được khi người khác xác định được bộ baseline, bộ phát hành cuối, revision, snapshot và những đường thực thi đã kiểm tra. Mỗi kết quả cần nói rõ nó chứng minh được điều gì và còn thiếu phần nào.

Cố định dependency giúp tái hiện đầu vào; kiểm thử có oracle giúp đánh giá hành vi; kiểm tra trạng thái và tích hợp giúp vận hành pipeline sau thay đổi. Khi những phần này cùng thuộc một hồ sơ phát hành rõ ràng, nâng cấp dbt, adapter và package trở thành một thay đổi có thể xem xét, triển khai và phục hồi theo bằng chứng.