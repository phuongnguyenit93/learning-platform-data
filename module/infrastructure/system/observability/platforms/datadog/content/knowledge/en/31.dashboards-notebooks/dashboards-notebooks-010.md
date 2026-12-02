# Quản lý JSON, phiên bản và tái sử dụng dashboard

Khi dashboard Datadog trở thành công cụ của ca trực, thay đổi một filter, formula hoặc đơn vị có thể làm người vận hành đọc dữ liệu khác trước. Quản lý dashboard bằng JSON và phiên bản giúp biết cấu hình nào đã thay đổi, vì sao thay đổi và cách khôi phục khi cần.

Bài học thuộc chương **Dashboard và Notebook**, hướng dẫn đưa định nghĩa dashboard vào một quy trình có thể xem xét và tái sử dụng. Nội dung tập trung vào JSON, lịch sử phiên bản, clone, template variables, Powerpack và lựa chọn quản lý bằng Terraform/API. Các metric, tên tài nguyên, cấu trúc thư mục và cấu hình lab đều tự dựng; bài viết không tạo file dự án phụ, chạy Terraform, gọi API hoặc sửa dashboard thật.

## 1. Định nghĩa dashboard khác với dữ liệu dashboard đang hiển thị

JSON mô tả cách tổ chức và query dữ liệu: title, widget, filter, formula, bố cục, biến và các tùy chọn được schema hỗ trợ. Một bản export cấu hình không phải bản sao toàn bộ telemetry từng xuất hiện trong graph.

| Thứ cần lưu hoặc quản lý | Mục đích | Điều không tự đi kèm |
|---|---|---|
| JSON định nghĩa dashboard | Tái tạo cấu hình được hỗ trợ | Lịch sử metrics/logs/traces đã query |
| ID và URL của dashboard đang chạy | Xác định tài nguyên triển khai | Nội dung của mọi dependency được tham chiếu |
| Git commit của cấu hình | Ghi phiên bản nội dung trong repository | Bằng chứng bản đó đã được áp dụng thành công |
| Kết quả kiểm chứng trên lab | Ghi hành vi quan sát được | Cam kết mọi môi trường có cùng dữ liệu/quyền |
| Ảnh/PDF tại thời điểm | Giữ cách nhìn hoặc nội dung đã xuất | Khả năng query tương tác và dữ liệu gốc đầy đủ |

Ví dụ widget tham chiếu monitor ID không tạo monitor đó khi sao chép JSON theo suy nghĩ của người viết. Cần quản lý monitor và mối liên hệ như một dependency riêng. Tương tự với Powerpack, tài nguyên SLO hoặc link tới một ứng dụng khác.

Tách ba phiên bản thường bị gọi chung:

- Phiên bản **mẫu thiết kế** do nhóm duy trì.
- Phiên bản **định nghĩa triển khai** cho một tổ chức/môi trường cụ thể.
- Phiên bản **ứng dụng hoặc dữ liệu** mà dashboard đang quan sát.

Tag `version` của ứng dụng không tự là version của dashboard. Một Git commit không tự nói metric đang dùng cùng phiên bản ứng dụng đó.

## 2. Ba trạng thái cần so sánh khi thay đổi cấu hình

Một quy trình đơn giản có thể phân biệt:

```mermaid
flowchart LR
    A[Baseline đã ghi nhận] --> B[Thay đổi đề xuất]
    B --> C[Đọc diff và kiểm tra dependency]
    C --> D[Thử trên dashboard lab hoặc candidate]
    D --> E[Áp dụng theo phạm vi được giao]
    E --> F[Đọc lại cấu hình và kiểm chứng dữ liệu]
    F --> G[Ghi phiên bản đang chạy]
    G --> A
```

Baseline là trạng thái được dùng làm mốc so sánh, không phải bản chắc chắn đúng cho mọi trường hợp. Thay đổi đề xuất cần mô tả mục đích; trạng thái đang chạy cần được đọc lại thay vì suy từ việc thao tác lưu không báo lỗi.

Ví dụ người trực sửa query trực tiếp trên UI để thu hẹp một sự cố, trong khi repository vẫn chứa query cũ. Nếu lần triển khai tiếp ghi lại toàn bộ cấu hình cũ, điều chỉnh của ca trực có thể mất. Đây là một trường hợp lệch giữa các bản cấu hình cần được xử lý có chủ đích.

Chọn nguồn quản lý chính cho tài nguyên và quy trình tiếp nhận sửa khẩn. Có thể dùng UI cho thử nghiệm và repository cho bản ổn định, miễn nhóm biết khi nào một thay đổi UI phải được đưa ngược vào nguồn quản lý.

## 3. Copy, export, import và clone có tác động khác nhau

Datadog có các thao tác Copy dashboard JSON, Export dashboard JSON và Import dashboard JSON. Import ghi đè toàn bộ nội dung dashboard đích; clone tạo dashboard mới. Xem [Configure — Copy, import, or export dashboard JSON](https://docs.datadoghq.com/dashboards/configure/#copy-import-or-export-dashboard-json).

| Thao tác | Dùng khi | Điểm cần xác định trước |
|---|---|---|
| Copy JSON | Lấy định nghĩa vào clipboard để xem/chuyển tiếp | Nội dung clipboard có đúng dashboard cần lấy không? |
| Export JSON | Lưu một bản cấu hình để quản lý hoặc đối chiếu | Bản export thuộc tổ chức, ID và thời điểm nào? |
| Import JSON | Thay nội dung dashboard đích bằng định nghĩa đã chuẩn bị | Đích có phải tài nguyên cần thay toàn bộ không? |
| Clone dashboard | Bắt đầu một bản độc lập từ cấu hình có sẵn | Bản mới có dependency/filter nào còn trỏ về nguồn cũ? |
| Copy widget | Tái dùng một phần hình ảnh/query | Biến, units và scope trong nơi mới có phù hợp không? |

Trước một thao tác ghi đè trong lab, giữ baseline và xác nhận ID tài nguyên đích. Tên dashboard có thể gần giống hoặc bị đổi; dùng tham chiếu đủ rõ để tránh nhầm đối tượng.

Sau export, đọc bản định nghĩa trước khi commit. Title, note, query, URL hoặc tag có thể chứa thông tin nội bộ không cần chia sẻ trong repository rộng. Không đặt credential vào JSON để query “dễ chạy hơn”.

Bài này mô tả việc lưu một bản định nghĩa trong dự án lab; không có file export hoặc clipboard của tài khoản thật được đọc trong quá trình soạn.

## 4. Đọc cấu trúc JSON theo đúng cấp

Datadog cho phép chỉnh JSON của widget; schema trong editor liên hệ với schema của Dashboard API. Xem [Graphing with JSON](https://docs.datadoghq.com/dashboards/guide/graphing_json/).

Phân biệt các cấp:

```text
Dashboard
  title / description / layout_type
  template_variables
  widgets[]
    definition
      type / title
      requests[]
        queries[]
        formulas[]
        response_format / display_type khi widget hỗ trợ
      tùy chọn trục hoặc định dạng theo loại widget
    layout nếu cơ chế bố cục đó yêu cầu
```

Sơ đồ là phần cấu trúc thường gặp để học cách đọc, không phải schema đầy đủ của mọi widget. Query value, table, heatmap và nhóm widget có trường riêng; không copy các tùy chọn trục của timeseries vào mọi definition.

Trong Dashboard API, `title`, `layout_type` và `widgets` là những trường cơ bản của create request. Với ordered layout, `reflow_type` quyết định cơ chế layout tương ứng; đối chiếu [Create a new dashboard](https://docs.datadoghq.com/api/latest/dashboards/create-a-new-dashboard/) trước khi xây payload.

Một object `definition` của widget không tự là một create-dashboard request. Ngược lại, dán cả dashboard object vào editor chỉ nhận widget definition có thể sai cấp cấu trúc dù JSON vẫn đúng cú pháp.

Cũng phân biệt response API với payload được phép gửi. Một response có thể kèm ID, tác giả, URL và thời điểm sửa. Chọn các field theo schema của thao tác đích thay vì chuyển mọi field lấy được vào request mới.

## 5. Một định nghĩa lab tối giản có biến môi trường và service

Ví dụ sau dùng metric COUNT tự dựng `lab.checkout.requests`, đại diện số request theo khoảng gửi, có tags `env` và `service`. Query biểu diễn request/giây bằng `as_rate()`. Dữ liệu và tags phải tồn tại trong lab thì graph mới có cơ sở trả kết quả.

```json
{
  "title": "Checkout lab — traffic",
  "description": "Mẫu học JSON; cần đối chiếu dữ liệu và quyền tại nơi dùng.",
  "layout_type": "ordered",
  "reflow_type": "auto",
  "template_variables": [
    {
      "name": "env",
      "prefix": "env",
      "default": "lab"
    },
    {
      "name": "service",
      "prefix": "service",
      "default": "checkout"
    }
  ],
  "widgets": [
    {
      "definition": {
        "type": "timeseries",
        "title": "Request/giây — theo bộ lọc env và service",
        "requests": [
          {
            "queries": [
              {
                "data_source": "metrics",
                "name": "requests",
                "query": "sum:lab.checkout.requests{$env,$service}.as_rate()"
              }
            ],
            "formulas": [
              {
                "formula": "requests"
              }
            ],
            "response_format": "timeseries",
            "display_type": "line"
          }
        ],
        "yaxis": {
          "scale": "linear",
          "min": "auto",
          "max": "auto",
          "include_zero": true
        }
      }
    }
  ]
}
```

Đây là cấu hình tham khảo để đọc schema và quan hệ giữa biến/query. Nó chưa được gửi tới API hay import vào một tổ chức. Ví dụ chọn ordered/auto và không đặt layout cho từng widget theo cách bố cục đó.

Những điểm cần đọc được từ mẫu:

- `env` và `service` là biến filter, không phải placeholder JSON tùy ý.
- `requests` trong `queries` là tên được formula tham chiếu.
- Title nói request/giây, phù hợp mục đích query rate của dữ liệu count giả định.
- Không có monitor ID, credential hoặc dependency bên ngoài cần tạo mới trong mẫu.
- Có một widget giúp tập trung vào cấu trúc; nó chưa phải dashboard vận hành đầy đủ.

Nếu thay `as_rate()` bằng cách tính tổng count, phải xem lại ý nghĩa và tên widget. Tái dùng JSON không miễn việc kiểm tra đơn vị và phép tổng hợp.

## 6. Template variables tạo sự linh hoạt tại thời điểm xem

Template variables lọc hoặc group widget động; chỉ các widget thực dùng biến mới thay phạm vi theo lựa chọn đó. Saved view lưu lựa chọn biến để mở lại thuận tiện. Xem [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Một dashboard tham số hóa có thể đủ cho nhiều service nếu schema dữ liệu, metric và câu hỏi thực giống nhau. Khi đó người xem đổi biến thay vì phải duy trì hàng chục bản chỉ khác `service`.

Nhưng biến `service` không làm mọi metric hỗ trợ tag `service`. Một widget CPU có thể cần scope theo host hoặc nhóm hạ tầng; một widget log có cú pháp khác. Kiểm tra cách gắn biến vào từng nguồn thay vì thay chuỗi trên toàn JSON.

Phân biệt hai cơ chế:

| Cơ chế | Thời điểm tác động | Ví dụ |
|---|---|---|
| Template variable Datadog | Khi người dùng chọn trên dashboard | Chọn env từ lab sang staging được phép |
| Tham số của công cụ sinh JSON | Khi tạo định nghĩa trước triển khai | Điền mapping ID monitor của tổ chức đích |

Một chuỗi `{{ENV}}` hoặc `__MONITOR_ID__` do nhóm đặt không tự được Datadog thay. Nếu dùng placeholder ở nguồn sinh, phải có bước render rõ và kiểm tra không còn placeholder ở payload cuối.

Biến là cách chọn scope để đọc dữ liệu. Quyền tài nguyên, quyền dữ liệu và shared view vẫn cần cơ chế tương ứng; không dùng giá trị mặc định của biến làm bằng chứng đã hạn chế người xem.

## 7. Giữ JSON trong Git để đọc được thay đổi có ý nghĩa

Một bản định nghĩa được lưu trong Git có thể đi cùng mô tả mục đích, diff và người xem xét. Chọn convention đơn giản để người khác tìm đúng tài nguyên và hiểu phiên bản nào đang được dùng.

Cấu trúc đề xuất cho một dự án lab riêng, không phải các file được tạo trong phiên soạn bài này:

```text
observability/
  dashboards/
    checkout-traffic.json
  environments/
    lab-mapping.json
  notes/
    dashboard-deployment-record.md
```

Tên và cách tách file là convention do nhóm chọn. Datadog không tự hiểu thư mục `environments` hay tự nạp `lab-mapping.json` chỉ vì chúng tồn tại.

Mỗi thay đổi nên nói vấn đề và kết quả mong muốn:

```text
Mục đích:
  Giữ request/giây của checkout nhưng tách theo region để điều tra lệch tải.

Thay đổi:
  Thêm grouping region vào query traffic và cập nhật title/legend.

Phạm vi:
  Chỉ dashboard lab được ánh xạ trong bản triển khai này.

Bằng chứng:
  Ghi kết quả đã kiểm tra và phần chưa thực hiện riêng.
```

Đừng chỉ ghi “update dashboard”. Một người xem diff cần hiểu query mới có giữ cùng tập dữ liệu và đơn vị không, số nhóm có tăng không và người dùng sẽ đọc graph khác thế nào.

Với mốc phát hành mẫu, nhóm có thể dùng tag hoặc tên version như `dashboard-template-v2`. Đây là nhãn quản lý của dự án, không phải một field schema Datadog tự nhận. Nếu muốn ghi version trong description, dùng một quy ước nhất quán và không suy rằng description đó chứng minh bản triển khai đã thành công.

## 8. Chuẩn hóa JSON để giảm nhiễu nhưng giữ nguyên ý nghĩa

Format nhất quán giúp diff dễ đọc: indentation, newline và cách sắp xếp key của object theo convention. Tuy nhiên, không có một thao tác “sort mọi thứ” an toàn cho toàn bộ định nghĩa.

| Thành phần | Cách xem xét |
|---|---|
| Khoảng trắng/indentation | Có thể chuẩn hóa để đọc dễ hơn |
| Thứ tự key trong object | Có thể thống nhất khi công cụ bảo toàn giá trị |
| Thứ tự widget trong mảng | Có thể liên quan thứ tự/bố cục; không tự sort |
| Query names và formula references | Phải giữ khớp khi đổi tên |
| Layout, IDs và dependency references | Xem theo schema và mục đích, không xóa hàng loạt |
| Trường chỉ có trong response | Đối chiếu payload đích trước khi giữ hoặc loại |

Một ID widget, một monitor ID và một ID dashboard không có cùng vai trò. Quy tắc xóa mọi field tên `id` có thể làm mất tham chiếu cần thiết hoặc tạo diff khó hiểu. Mặt khác, giữ nguyên mọi field response để tạo tài nguyên mới cũng không phải cách quản lý có chủ đích.

Không sort alphabetically mảng `widgets` chỉ để diff ngắn hơn. Với layout dựa thứ tự, người trực có thể nhìn các panel ở vị trí khác sau thay đổi. Cũng không đổi thứ tự/đổi tên query nền mà bỏ qua formula đang tham chiếu.

Khi công cụ import/API/provider chuẩn hóa một số field, đọc lại kết quả và so phần có ý nghĩa. Khác biệt whitespace không nhất thiết là drift nghiệp vụ; khác biệt filter, formula, grouping, timeframe, units hoặc marker có thể thay cách vận hành dù chỉ một dòng.

## 9. Đọc diff theo câu hỏi vận hành

Một diff nhỏ có thể tạo thay đổi lớn về phạm vi:

```diff
- "query": "sum:lab.checkout.requests{env:lab,service:checkout}.as_rate()"
+ "query": "sum:lab.checkout.requests{env:lab}.as_rate()"
```

Thay đổi này bỏ filter service trong ví dụ. Nếu nhiều service phát metric đó, kết quả không còn chỉ checkout. Title cũ có thể trở thành mô tả sai.

Một diff đơn vị cũng cần được đọc bằng số:

```diff
- "formula": "duration_ns"
+ "formula": "duration_ns / 1000000"
```

Nếu query `duration_ns` thực trả nanoseconds và mục đích là chuyển sang milliseconds, các cấu hình unit, marker và conditional threshold liên quan cần được xem cùng. Giữ mốc số cũ mà đổi lượng số mới có thể làm màu/marker mang nghĩa khác.

Với mỗi thay đổi, người đọc có thể hỏi:

- Tập dữ liệu được thu hẹp hay mở rộng?
- Phép tổng hợp hoặc grouping có đổi ý nghĩa hoặc tăng số series không?
- Formula references còn đúng và có mẫu số thiếu/0 không?
- Unit, axes, threshold và title còn khớp không?
- Có dependency ID, URL hoặc source nào đổi không?
- Có widget/source mới làm mở thêm dữ liệu cho người xem không?

Đây là hướng dẫn cho quy trình người học thiết kế để quản lý dashboard. Nó không ghi nhận rằng một vòng Content QA chuyên môn của bài học hay một dashboard thực đã được chạy.

## 10. Version History trên Datadog bổ sung cho lịch sử trong repository

Version History tự ghi các thay đổi dashboard, cho xem/preview, restore hoặc clone một phiên bản. Tài liệu hiện hành nêu thời gian mặc định 30 ngày, mở rộng tới 90 ngày khi có Audit Trail; xem điều kiện tại [Version History for Dashboards](https://docs.datadoghq.com/dashboards/guide/version_history/).

Preview không đổi tài nguyên người khác đang thấy. Restore cập nhật dashboard cho người dùng và thêm một entry lịch sử; clone một phiên bản tạo dashboard mới. Đây là ba hành động có phạm vi khác nhau.

Dùng hai loại lịch sử để trả lời các câu hỏi khác nhau:

| Câu hỏi | Nguồn bằng chứng có thể hữu ích |
|---|---|
| Ai sửa dashboard trên Datadog lúc nào? | Version History và thông tin thay đổi có sẵn |
| Thay đổi nhằm giải quyết vấn đề gì? | Nội dung thay đổi trong repository/quy trình của nhóm |
| Cấu hình nào đang được quản lý làm nguồn chính? | Repository hoặc cơ chế đã được nhóm chọn |
| Bản nào đã áp dụng vào dashboard ID nào? | Ghi nhận triển khai và readback |
| Cần quay về bản trước khi sửa trực tiếp ở UI? | Preview/restore trong cửa sổ lịch sử còn có |

Không dùng Version History có retention hữu hạn như bản lưu duy nhất cho những định nghĩa cần giữ lâu. Ngược lại, một repository có đủ commit không tự cho biết mọi sửa trực tiếp trên UI đã được đưa vào đó.

Khi muốn tìm hiểu bản cũ mà không đổi dashboard đang phục vụ ca trực, clone phiên bản là một lựa chọn theo cơ chế được tài liệu mô tả. Bản clone vẫn cần dữ liệu, dependency và quyền phù hợp để sử dụng.

## 11. Chọn một nguồn quản lý chính để tránh ghi đè thay đổi hợp lệ

Ba cách thường gặp:

| Cách làm | Phù hợp khi | Điều cần quản lý |
|---|---|---|
| UI là nơi chỉnh chính, export định kỳ/có mốc | Nhóm nhỏ hoặc cấu hình còn khám phá | Ghi mốc export, lịch sử và trách nhiệm khi cần khôi phục |
| JSON/API là nơi triển khai chính | Có công cụ tạo/kiểm soát payload | ID đích, schema, readback và tránh cập nhật từ bản cũ |
| Terraform là nơi quản lý chính | Dashboard thuộc vòng đời hạ tầng đã có state | Resource ownership, mapping ID, plan và thay đổi UI ngoài quy trình |

Không có cách nào làm query tự trở nên đúng. Chọn theo cách đội đang duy trì tài nguyên và năng lực kiểm chứng, không chỉ theo việc một công cụ có thể tạo dashboard nhanh.

Ví dụ quy tắc vận hành do nhóm tự đặt:

```text
Bản lab được chỉnh bằng UI khi thử câu hỏi mới.
Bản ổn định được ghi vào nguồn quản lý đã chọn.
Mỗi lần áp dụng phải xác định dashboard ID đích.
Sửa UI khẩn cần được ghi nhận và đối chiếu với nguồn trước lần áp dụng tiếp.
```

Nếu UI và công cụ quản lý cùng ghi lên một tài nguyên mà không phối hợp, lần ghi sau có thể làm mất thay đổi trước. Trước update/import, đọc lại trạng thái hiện tại và xử lý phần chênh mới thay vì chỉ dựa baseline lấy từ nhiều ngày trước.

Không mặc định cơ chế cập nhật có khóa phiên bản hoặc merge an toàn nếu chưa có tài liệu rõ của công cụ/thao tác đang dùng. Quy trình phối hợp và so diff là phần cần thiết để quản lý ghi đè.

## 12. Terraform: quản lý định nghĩa và state như hai phần liên quan

Datadog provider có resource `datadog_dashboard_json` nhận định nghĩa dashboard dạng JSON string và hỗ trợ import tài nguyên có sẵn theo ID. Xem [datadog_dashboard_json](https://registry.terraform.io/providers/DataDog/datadog/latest/docs/resources/dashboard_json).

Ví dụ HCL tham khảo cho một dự án lab đã có cấu hình provider phù hợp:

```hcl
resource "datadog_dashboard_json" "checkout_lab" {
  dashboard = file("${path.module}/checkout-traffic.json")
}
```

Ví dụ này chưa chạy và không tạo các file HCL/JSON thật trong phiên soạn. `checkout-traffic.json` là file nguồn giả định của dự án triển khai; nó phải chứa định nghĩa phù hợp và được quản lý riêng trong dự án đó.

Đối với tài nguyên đã tồn tại, cú pháp import được tài liệu provider hỗ trợ có dạng:

```text
terraform import datadog_dashboard_json.checkout_lab DASHBOARD_ID
```

`DASHBOARD_ID` là placeholder cần thay đúng tại nơi thực hiện, không phải ID dùng được. Import liên quan việc đưa tài nguyên vào state; nó không tự giải quyết sự khác nhau giữa cấu hình đã viết và tài nguyên đang chạy. Đọc plan và điều chỉnh có chủ đích trước thay đổi tiếp theo.

Cần quản lý cùng nhau:

- File JSON là định nghĩa mong muốn theo convention dự án.
- State gắn địa chỉ resource Terraform với tài nguyên triển khai.
- Provider và lock/version của dự án xác định công cụ xử lý schema.
- Kết quả plan và readback giúp thấy tác động và trạng thái thực.

Một tài nguyên nên có chủ sở hữu quản lý rõ. Không đưa cùng một dashboard vào nhiều state độc lập rồi kỳ vọng chúng tự phối hợp. Tương tự, một file JSON được commit không thay thế state hoặc mapping ID.

Dùng phiên bản provider đã được dự án chọn và cập nhật có chủ đích; không suy mẫu `latest` trên trang tài liệu là một yêu cầu phải nâng công cụ ngay. Nếu dự án dùng resource dashboard dạng khai báo khác, đối chiếu schema và quy trình chuyển đổi trước khi đổi sang JSON resource.

## 13. API: phân biệt tạo mới, cập nhật và đọc lại

Dashboard API cung cấp các thao tác quản lý dashboard và shared dashboard riêng; xem [Dashboards API](https://docs.datadoghq.com/api/latest/dashboards/). Với một công cụ sinh định nghĩa, cần xác định mục tiêu thao tác trước khi gửi payload.

| Ý định | Điều phải biết |
|---|---|
| Tạo một dashboard mới | Payload phù hợp create schema và nơi lưu ID trả về |
| Cập nhật dashboard đang có | ID đích, trạng thái mới nhất và phần nội dung sẽ thay |
| Đọc/export để đối chiếu | Đúng tổ chức/site, danh tính và tài nguyên |
| Quản lý shared view | Cấu hình chia sẻ và vòng đời riêng, không suy từ việc tạo dashboard |

Tạo mới mỗi lần chạy có thể sinh nhiều bản gần giống nếu công cụ không quản lý mapping. Cập nhật một ID cố định cũng có thể ghi nhầm tài nguyên nếu mapping sai. Không dùng title làm khóa nhận diện duy nhất khi các bản có thể trùng tên.

Một quy trình automation do nhóm thiết kế nên ghi nhận:

```text
Nguồn định nghĩa:
Phiên bản nguồn:
Tổ chức/site đích:
Địa chỉ logic trong công cụ:
Dashboard ID thực:
Thao tác dự kiến: tạo mới hoặc cập nhật
Phiên bản/readback đang có trước thao tác:
Kết quả API và trạng thái đọc lại:
```

Giữ credential ở cơ chế cấu hình được dự án chấp nhận; không đưa token vào JSON dashboard, URL note hoặc output log triển khai. Bài không cung cấp lệnh HTTP mang credential và không gọi endpoint thật.

Một response thành công chứng minh thao tác đã được chấp nhận theo API, chưa chứng minh query có dữ liệu đúng hoặc mọi widget đọc được với người dùng mục tiêu. Cần xem kết quả cấu hình và dữ liệu ở đúng phạm vi sau đó.

Cũng không dùng field `is_read_only` cũ như thiết kế quyền mới: create schema đánh dấu field này deprecated và hướng tới cơ chế restriction phù hợp. Đối chiếu [Create a new dashboard](https://docs.datadoghq.com/api/latest/dashboards/create-a-new-dashboard/) khi quản lý quyền qua công cụ. Quyền và cấu hình chia sẻ cần được quản lý rõ thay vì suy từ title hoặc vị trí lưu JSON.

## 14. Clone, copy widget, template và Powerpack phục vụ các mức tái sử dụng

Clone dashboard tạo bản độc lập, không liên kết cập nhật với nguồn. Datadog mô tả cách này và copy widget tại [Getting Started with Dashboards](https://docs.datadoghq.com/getting_started/dashboards/).

Powerpack là nhóm widget được đóng gói để tái sử dụng. Thay đổi custom Powerpack được đồng bộ tới các instance đang dùng; xem [Powerpack Widget](https://docs.datadoghq.com/dashboards/widgets/powerpack/).

| Nhu cầu | Cách phù hợp để cân nhắc | Vòng đời cần quản lý |
|---|---|---|
| Thử một góc nhìn mới từ dashboard hiện có | Clone độc lập | Bản mới tự tiến hóa, không tự nhận sửa từ nguồn |
| Lấy một graph cho cuộc điều tra khác | Copy widget | Scope, variables và dependency của nơi nhận |
| Một dashboard dùng cho nhiều service giống nhau | Template variables | Query/metric/tag có cùng contract |
| Nhiều dashboard dùng cùng khối tiêu chuẩn cần cập nhật chung | Powerpack | Tác động đồng bộ và người sở hữu khối dùng chung |
| Triển khai nhiều bản có khác biệt môi trường | Mẫu nguồn và mapping/render | Phiên bản mẫu, dependency và danh sách instance |

Không cần chọn một cơ chế cho mọi nội dung. Một dashboard có thể dùng Powerpack tiêu chuẩn cho tài nguyên hạ tầng và các widget riêng cho nghiệp vụ checkout.

Nếu tạo nhiều clone, cần kế hoạch đưa một sửa lỗi quan trọng tới các bản còn dùng. Chúng không tự nhận thay đổi chỉ vì cùng có tên bắt đầu bằng một mẫu chung.

Nếu chọn Powerpack, mỗi lần thay đổi khối chung cần xem các dashboard đang sử dụng và filter cấu hình của chúng. Khả năng đồng bộ giảm thao tác lặp nhưng mở rộng số nơi chịu ảnh hưởng của cùng thay đổi.

Đối với một khối dùng chung, viết rõ đầu vào, mục đích và cách diễn giải: metric nào cần có, tag nào cần query được, đơn vị và marker mang nghĩa gì. Tài liệu [Powerpack best practices](https://docs.datadoghq.com/dashboards/guide/powerpacks-best-practices/) mô tả việc làm nội dung tự giải thích và cấu hình filters phù hợp.

## 15. Tái sử dụng qua môi trường cần inventory dependency

Một JSON hợp lệ có thể trả graph trống hoặc nhìn nhầm dữ liệu khi chuyển sang tổ chức khác. Giữ một danh mục những gì phải có ở nơi nhận.

| Thành phần | Ví dụ cần kiểm tra khi chuyển lab sang nơi đích |
|---|---|
| Metric name và type | Metric COUNT có cùng ý nghĩa, unit và tags không? |
| Logs/APM source | Index/source và trường query có tồn tại, được phép đọc không? |
| Template variables | Prefix, default và query sử dụng có phù hợp không? |
| Monitor/SLO/application IDs | Có mapping tới tài nguyên đúng tại đích không? |
| Powerpack reference | Khối đó có sẵn ở đích và có đúng nội dung cần dùng không? |
| Custom links, note, iframe hoặc image | Có URL nội bộ, hostname hoặc nội dung cần thay không? |
| Units, axes và markers | Có còn đúng với dữ liệu đích không? |
| Quyền và sharing | Ai được xem/sửa, có bản chia sẻ nào cần quản lý riêng không? |

Không thay mọi chuỗi `lab` thành `prod` rồi coi đó là migration hoàn tất. Chuỗi đó có thể nằm trong title, URL, đoạn giải thích hoặc tên metric không nên đổi. Mapping có cấu trúc giúp biết field nào được phép khác và vì sao.

Ví dụ kế hoạch mapping tự dựng:

```text
Mẫu: checkout-overview-v2

Đích A:
  env tag: lab
  service tag: checkout
  monitor logic "availability": mapping do đích A cung cấp

Đích B:
  env tag: staging
  service tag: checkout-api
  monitor logic "availability": mapping khác do đích B cung cấp
```

Đây là ý định cấu hình, không phải file schema mà Datadog tự đọc. Nếu công cụ render dùng kế hoạch này, payload cuối phải được kiểm tra không còn placeholder, không có ID nguồn bị giữ nhầm và đúng filter của đích.

Một bản định nghĩa di động tốt cũng cần metric contract ổn định. Tái dùng cùng query không đảm bảo hai hệ thống phát dữ liệu theo cùng cách, đặc biệt với count/rate, duration units và percentile đã tổng hợp.

## 16. Quy trình kiểm chứng cấu hình nên có nhiều lớp bằng chứng

Đối với công việc triển khai dashboard thật, phân biệt các mức sau:

1. **Đọc được JSON:** cú pháp hợp lệ, không có nội dung ngoài object cần dùng.
2. **Đúng schema thao tác:** cấp dashboard/widget đúng, field và loại dữ liệu được hỗ trợ.
3. **Đúng dependency:** metric, tag và tham chiếu tài nguyên phù hợp nơi nhận.
4. **Đúng câu hỏi:** filter, aggregation, formula, unit, axis, marker và title cùng ý nghĩa.
5. **Đúng hành vi khi xem:** người dùng mục tiêu thấy được dữ liệu phù hợp, biến thực đổi những widget liên quan.
6. **Đúng quản lý triển khai:** biết ID đích và phiên bản đã được áp dụng/readback.

Không dùng một mức thay thế tất cả mức khác. Parse JSON thành công không chứng minh query có data; graph có data không chứng minh nó đang đọc đúng service; UI nhìn đúng ở tài khoản owner không chứng minh mọi viewer có cùng quyền.

Với thay đổi nhỏ, chọn bằng chứng gắn với mục tiêu. Ví dụ thêm region grouping thì so filter còn giữ nguyên, các group mong đợi xuất hiện và đơn vị không đổi. Không cần tạo một bộ kiểm tra khổng lồ chỉ để đổi một mô tả, nhưng thay công thức tỷ lệ cần mẫu số và kết quả biết trước.

Dùng dữ liệu giả hoặc nguồn lab đã được phép khi kiểm chứng mẫu. Không gửi telemetry mới vào production chỉ để làm một widget demo có đường dữ liệu.

Các lớp kiểm chứng này là hướng dẫn thực hành dashboard cho người học. Việc soạn tài liệu hiện tại chỉ lưu Markdown và trạng thái theo quy trình được giao, chưa triển khai dashboard hoặc chạy Content QA chuyên môn.

## 17. Drift và rollback phải xử lý cả nguồn lẫn tài nguyên đang chạy

Drift là khác biệt giữa trạng thái được quản lý làm nguồn và trạng thái thực mà nhóm không dự định giữ. Nó có thể đến từ sửa UI khẩn, công cụ triển khai từ bản cũ hoặc nhiều nơi cùng quản lý một ID.

Khi thấy khác biệt:

1. Xác định tài nguyên, nguồn quản lý và phiên bản đang so.
2. Đọc phần khác, người/thời điểm thay đổi nếu có bằng chứng phù hợp.
3. Quyết định giữ thay đổi thực và đưa vào nguồn, hoặc đưa tài nguyên về bản nguồn đã chọn.
4. Thực hiện qua đường quản lý phù hợp và đọc lại kết quả.
5. Ghi lý do để lần triển khai sau không lặp lại xung đột.

Rollback cũng cần xác định mục tiêu: phục hồi query, đơn vị, toàn nội dung hay một dependency đã thay. Một restore toàn dashboard có thể đưa về cả những phần mới không liên quan sự cố.

Nếu rollback bằng Version History trong UI nhưng repository vẫn chứa thay đổi gây vấn đề, lần triển khai tiếp có thể đưa vấn đề trở lại. Nếu rollback trong repository nhưng chưa áp dụng tới ID đang dùng, người trực vẫn thấy bản cũ trên hệ thống.

Đối với Powerpack dùng chung, xác định thay đổi nằm ở bản dashboard hay ở khối đồng bộ. Khôi phục một bản định nghĩa dashboard không nên được mặc định là đã khôi phục toàn bộ nội dung của mọi resource được tham chiếu.

Cấu hình cũ cũng có thể dựa vào metric/ID đã thay hoặc không còn data. Vì vậy, khôi phục định nghĩa không tự phục hồi telemetry đã hết retention, tài nguyên dependency đã mất hoặc quyền đã thay đổi riêng.

Giữ rõ dữ liệu trong bản sao/chia sẻ: sửa lại một query không tự thu hồi ảnh hoặc báo cáo đã gửi từ kết quả trước đó. Nếu một thay đổi có tác động tới bản shared, quản lý đường phân phối đó trong phạm vi công việc tương ứng.

## 18. Tình huống: đưa sửa đổi traffic từ UI vào mẫu dùng chung

Giả sử checkout team có dashboard lab từ mẫu v1. Người trực thêm region grouping trên UI để điều tra lệch tải. Sau đó nhóm muốn giữ cách nhìn mới cho nhiều service có cùng metric contract.

**Xác định trạng thái.** Ghi dashboard ID và export/read định nghĩa mới nhất bằng đường được phép. So với mẫu v1 để thấy phần grouping, title và legend đã đổi, cùng các sửa khác nếu có. Không lấy một bản export cũ chỉ vì tên file giống dashboard hiện tại.

**Quyết định phần sẽ dùng chung.** Nếu các service cần cùng query pattern và cập nhật tập trung, cân nhắc một khối Powerpack. Nếu mỗi service cần tự chỉnh đáng kể, mẫu nguồn với mapping hoặc clone có vòng đời riêng có thể phù hợp hơn.

**Đưa thay đổi vào nguồn.** Viết diff và lý do: giữ count/rate semantics, thêm region, giữ filter service và cập nhật nhãn. Ghi metric/tag cần có tại nơi dùng.

**Thử với một đích lab đại diện.** Kiểm tra biến service/env, region groups và unit request/giây. Nếu một service không có region tag, ghi rõ chưa đáp ứng contract; không diễn giải việc widget trống là traffic bằng 0.

**Ghi triển khai và khôi phục.** Liên kết version mẫu với ID đích trong ghi nhận quản lý. Giữ baseline cần thiết để có thể đưa query về trước thay đổi, đồng thời xử lý nguồn chính để lần áp dụng sau nhất quán.

Kết quả mong đợi là một thay đổi có ý nghĩa và có vòng đời rõ. Việc tạo thêm nhiều dashboard giống hình nhau chưa chứng minh mẫu đã có thể duy trì lâu dài.

## 19. Bài thực hành với một mẫu JSON lab

Bài thực hành này dành cho môi trường và tài nguyên đã được giao. Các lệnh/cấu hình trong bài chưa được chạy khi soạn tài liệu.

**Bước 1 — Chọn câu hỏi và dữ liệu.** Dùng query traffic ở mục 5 hoặc một metric lab có contract rõ. Ghi đơn vị, type, tags và phạm vi người xem.

**Bước 2 — Chuẩn bị định nghĩa.** Dùng đúng cấp dashboard và widget. Chọn layout tương ứng, giữ query names/formula references khớp và giải thích từng biến.

**Bước 3 — Lập baseline/version.** Trong dự án lab riêng, chọn convention lưu và version. Ghi rõ file nguồn nào là chính và ID đích đã có hay dự kiến tạo mới.

**Bước 4 — Tạo một thay đổi có mục đích.** Ví dụ thêm group region. Đọc diff cùng title/unit; ghi thay đổi về tập dữ liệu và số nhóm dự kiến.

**Bước 5 — Chọn cách tái dùng.** Viết lý do chọn dashboard tham số hóa, clone, mẫu render hoặc Powerpack. Nêu rõ thay đổi nguồn có tự tới các nơi dùng không.

**Bước 6 — Thực hiện phần được phép.** Nếu chỉ được đọc/thiết kế, giữ kết quả ở mức đó. Nếu có phạm vi triển khai lab, xác định đúng ID, baseline, dependency và công cụ trước khi tạo/cập nhật. Không import toàn bộ vào dashboard vận hành chỉ để thử cú pháp.

**Bước 7 — Ghi bằng chứng và giới hạn.** Phân biệt JSON đã được chuẩn bị, schema đã đối chiếu, thao tác đã áp dụng và dữ liệu đã kiểm chứng. Không báo “đã triển khai” nếu mới có một file định nghĩa.

**Bước 8 — Thiết kế khôi phục.** Nêu phiên bản cần quay về, đường thực hiện và cách đồng bộ lại nguồn quản lý. Không cần thực thi rollback thật nếu bài lab chỉ yêu cầu thiết kế.

Một kết quả đủ cụ thể có dạng: “Đã chuẩn bị mẫu JSON v2 thêm region grouping; chưa import/API apply. Contract yêu cầu env/service/region và metric COUNT theo khoảng. Clone là bản độc lập; phương án Powerpack chỉ mới được đề xuất cho khối dùng chung.”

## 20. Mẫu bàn giao định nghĩa và phiên bản

```text
Mục đích dashboard / người vận hành:
Người sở hữu:
Nguồn quản lý chính: UI, JSON/API hoặc Terraform

Version mẫu / commit nguồn:
Định nghĩa nguồn và convention format:
Metric/data-source contract:
Template variables và nơi sử dụng:
Mapping dependency theo môi trường:
Powerpack hoặc resource dùng chung:

Tổ chức/site và môi trường đích:
Dashboard ID / địa chỉ resource trong công cụ:
Phiên bản/baseline trước thay đổi:
Diff và lý do:

Trạng thái: đã chuẩn bị / đã áp dụng / đã đọc lại
Bằng chứng schema, dependency và hành vi query:
Quyền người xem và sharing cần quản lý riêng:
Giới hạn chưa kiểm chứng:

Cách tiếp nhận sửa UI khẩn:
Cách phát hiện/xử lý drift:
Phiên bản và đường rollback:
Cách đồng bộ lại nguồn sau rollback:
```

Quản lý JSON và phiên bản giúp dashboard có nguồn, mục đích và cách khôi phục rõ ràng. Chọn mức tái sử dụng theo vòng đời mong muốn, giữ các dependency trong phạm vi quản lý và đọc lại trạng thái thực sau thay đổi. Nhờ đó, việc mở rộng dashboard sang service khác vẫn giữ được ý nghĩa của tín hiệu và khả năng vận hành của nhóm.
