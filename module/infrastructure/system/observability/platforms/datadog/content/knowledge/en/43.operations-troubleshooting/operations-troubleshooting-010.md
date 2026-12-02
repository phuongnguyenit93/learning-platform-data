# Xây quy trình nâng cấp canary, rollback và kiểm tra tương thích

Nâng Datadog Agent lên phiên bản mới có thể cài thành công nhưng một custom check không còn chạy, một tag bị đổi hoặc dashboard nội bộ ngừng có dữ liệu. Nâng SDK cũng có thể giữ ứng dụng hoạt động trong khi một nhóm spans quan trọng không còn được tạo. Vì vậy, “đã lên version mới” chỉ là một bước trong việc xác nhận nâng cấp.

Bài học thuộc chương **Vận hành và khắc phục**, hướng dẫn xây quy trình nâng cấp các thành phần quan sát của Datadog bằng canary, kiểm tra tương thích, mở rộng theo đợt và rollback có kiểm chứng. Agent là ví dụ chính; SDK, integration và thành phần Kubernetes được xét như các phụ thuộc cần quản lý rõ ràng.

Các phiên bản ký hiệu, số lượng máy, tỷ lệ và ngưỡng trong bài là giả định học tập. Bài chỉ thiết kế quy trình; không yêu cầu cài gói, đổi image, bật remote management hoặc tác động hệ thống production.

## 1. Xác định thành công bằng khả năng quan sát còn được bảo vệ

Một lần nâng cấp cần đạt nhiều lớp:

| Lớp | Điều phải được chứng minh |
|---|---|
| Cài đặt | Artifact đúng được triển khai tới đúng đối tượng |
| Tiến trình | Thành phần khởi động và ổn định |
| Thu thập | Integration, SDK và nguồn logs vẫn tạo dữ liệu kỳ vọng |
| Vận chuyển | Dữ liệu được gửi qua đúng đường, không có lỗi hoặc drop ngoài giới hạn |
| Ngữ nghĩa | Tags, đơn vị, metric type và cấu trúc dữ liệu vẫn phù hợp |
| Sử dụng | Dashboard, monitor, SLO và điều tra mẫu vẫn dùng được |
| Tài nguyên, usage | Tác động có căn cứ và nằm trong mức đã chấp nhận |
| Khôi phục | Có thể trở về trạng thái đã xác nhận khi cần |

Nếu một lớp chưa có bằng chứng, trạng thái phù hợp là chưa đạt hoặc chưa xác minh. Không dùng việc lớp cài đặt xanh để thay phần còn lại.

Ví dụ yêu cầu:

> Sau nâng cấp Agent cho nhóm checkout, host metrics, log lỗi mẫu và trace của luồng thử vẫn tới đúng service/env; các cảnh báo thiết yếu còn dữ liệu; độ mới dữ liệu cùng tài nguyên không suy giảm vượt tiêu chí đã định.

Câu này gắn nâng cấp với công việc vận hành. Nó cũng giúp chọn canary đại diện: nhóm máy không có logs hoặc traces sẽ không đủ để kiểm chứng toàn bộ yêu cầu trên.

Một bản kế hoạch nên ghi điều gì được phép thay đổi và điều gì phải giữ. Có những metric mới hoặc tên mới là thay đổi có chủ đích; cần chuẩn bị tài sản phụ thuộc thay vì coi mọi khác biệt là lỗi.

## 2. Chốt phạm vi và trạng thái đích cụ thể

Đừng mô tả kế hoạch chỉ bằng “nâng lên latest”. Trong một đợt kéo dài, mục tiêu thay đổi có thể khiến các nhóm nhận artifact khác nhau.

Hồ sơ đích đề xuất:

```text
Thành phần được nâng:
Phiên bản hoặc artifact chính xác:
Nguồn phân phối:
Kiến trúc và nền tảng:
Cấu hình đi kèm:
Integration hoặc custom check đi kèm:
Feature flags:
Nguồn quản lý triển khai:
Tập đối tượng đích:
Trạng thái rollback đã chuẩn bị:
```

Đây là mẫu dữ liệu của quy trình, không phải schema cấu hình Datadog.

Nếu chọn một kênh cập nhật động theo chính sách, vẫn cần ghi phiên bản thực tế được phân giải tại từng lần triển khai. Việc phê duyệt một kênh và xác nhận artifact đã chạy là hai bằng chứng khác nhau.

Hướng dẫn nâng cấp Agent của Datadog phân biệt phương pháp theo nền tảng và công cụ quản lý; một số cách cài mặc định lấy phiên bản mới nhất. Vì vậy, cần dùng khả năng chọn phiên bản phù hợp với phương pháp đang quản lý và ghi lại kết quả thật. [Tài liệu Upgrade your Datadog Agent](https://docs.datadoghq.com/agent/guide/upgrade_agent_fleet_automation/).

Không thay đồng thời Agent, SDK, Helm chart và policy sampling nếu mục tiêu là đánh giá một thay đổi nhỏ. Nếu nâng theo một bộ phụ thuộc là bắt buộc, mô tả đó là một bundle với các bước và tiêu chí riêng.

Một nhóm canary chạy phiên bản đích cùng cấu hình A không chứng minh nhóm sau dùng phiên bản đích cùng cấu hình B sẽ có kết quả tương đương.

## 3. Lập inventory và ma trận tương thích

Inventory cần phản ánh các khác biệt có thể ảnh hưởng kết quả:

| Chiều | Ví dụ cần ghi |
|---|---|
| Nền tảng | OS, kiến trúc CPU, runtime container |
| Cách triển khai | Package, image, Operator, Helm hoặc cơ chế quản lý VM |
| Thành phần | Agent, Cluster Agent, SDK, integration hoặc collector |
| Tính năng bật | Logs, APM, profiling, system-probe hoặc các phần đang dùng |
| Mạng | Proxy, đường private, site và endpoint |
| Dữ liệu đặc thù | Custom checks, JMX, file logs, phân phối hoặc dữ liệu thưa |
| Tài nguyên | Dung lượng đĩa, memory limit, CPU và quyền cần có |
| Nguồn quản lý | GitOps, configuration management hoặc Fleet Automation |

Với mỗi tổ hợp quan trọng, ghi trạng thái: đã hỗ trợ, cần thay đổi, chưa xác minh hoặc không được hỗ trợ.

Datadog có ma trận Supported Platforms theo OS và kiến trúc. Không suy luận “cùng Agent major” nghĩa là mọi hệ điều hành cũ đều nâng được tới mọi bản trong major đó. Phải đối chiếu bản đích cùng môi trường thực tế. [Tài liệu Supported Platforms](https://docs.datadoghq.com/agent/supported_platforms/).

Ma trận minh họa:

| Nhóm | Điều kiện | Bằng chứng | Quyết định trước canary |
|---|---|---|---|
| Linux dùng proxy | Artifact và đường mạng phù hợp | Tài liệu và thử lab | Có thể chuẩn bị thử |
| Windows VM | Phương pháp quản lý có hỗ trợ | Yêu cầu nền tảng | Xác minh quyền và tài nguyên |
| Kubernetes | Agent cùng các thành phần phụ thuộc | Ma trận phiên bản | Chốt bộ phiên bản |
| Custom check cũ | Runtime và dependencies | Kiểm tra tương thích | Chưa nâng nếu chưa rõ |
| SDK ứng dụng | Language/runtime/framework | Ma trận SDK | Tách đợt nâng nếu cần |

Một ô chưa xác minh không nên được gán PASS chỉ vì nhóm khác đã chạy tốt. Có thể tiếp tục phần độc lập của kế hoạch, nhưng không mở rộng vào tổ hợp chưa có căn cứ.

## 4. Đọc release notes theo đường dữ liệu đang dùng

Release notes cần được chuyển thành các việc kiểm tra, không chỉ lưu một liên kết.

Bảng đọc đề xuất:

| Nội dung release | Câu hỏi vận hành |
|---|---|
| Đổi mặc định | Cấu hình nào thay hành vi khi không ghi rõ? |
| Đổi endpoint hoặc payload | Proxy và đường xử lý có hỗ trợ không? |
| Đổi metric, type hoặc tag | Dashboard, monitor và SLO nào phụ thuộc? |
| Đổi quyền hoặc truy cập hệ thống | Môi trường đang cấp đủ và đúng quyền chưa? |
| Sửa lỗi | Đường từng lỗi đã có mẫu để chứng minh sửa chưa? |
| Loại bỏ hỗ trợ | Nhóm nào cần dừng hoặc chuyển đổi trước? |

Ví dụ thực tế từ release notes Agent 7.86.0: đường gửi distribution metrics có thay đổi mặc định liên quan API v3, với hành vi riêng cho các đích khác nhau. Điều này cho thấy một thay đổi minor có thể đòi hỏi kiểm tra đường proxy và payload; không có nghĩa mọi môi trường phải bật cùng một tùy chọn. [Release notes Datadog Agent](https://github.com/DataDog/datadog-agent/releases).

Trong kế hoạch thật, phải đọc đúng release và các bản trung gian liên quan, rồi ghi các thay đổi áp dụng cho hệ thống của mình.

Một mục kiểm tra nên có cấu trúc:

```text
Thay đổi trong release:
Thành phần chịu ảnh hưởng:
Cấu hình hiện tại:
Điều kiện cần thử:
Bằng chứng chấp nhận:
Cách trở lại trạng thái cũ:
```

Không thấy mục breaking change không bảo đảm mọi custom check hoặc query nội bộ đều tương thích. Dữ liệu đặc thù của tổ chức vẫn cần được kiểm chứng.

## 5. Kiểm tra SDK, integrations và tài sản phụ thuộc

Agent không phải phiên bản duy nhất cần xem.

Đối với SDK, ma trận thường phụ thuộc ngôn ngữ, runtime, thư viện và framework. Ví dụ, tài liệu Java liệt kê runtime cùng web framework được hỗ trợ; việc Agent đã nâng không tự chứng minh thư viện instrumentation của ứng dụng tương thích với runtime đang chạy. [Tài liệu Java Compatibility Requirements](https://docs.datadoghq.com/tracing/trace_collection/compatibility/java/).

Đối với custom checks, cần kiểm tra mã và dependencies theo runtime Agent đích. Hướng dẫn nâng Agent 7 nêu yêu cầu Python 3 cho custom checks; một đường nâng major có thể cần bước migration riêng. [Tài liệu Upgrade to Datadog Agent 7](https://docs.datadoghq.com/agent/guide/upgrade/).

Đối với các tài sản dùng dữ liệu, lập danh sách:

| Tài sản | Kiểm chứng |
|---|---|
| Dashboard | Query có dữ liệu, đơn vị và groups phù hợp |
| Monitor | Không mất nguồn hoặc đổi ý nghĩa ngưỡng ngoài ý định |
| SLO | Tử/mẫu hoặc nguồn monitor còn đúng |
| Truy vấn điều tra | Service, env, resource và trường liên kết đúng |
| Báo cáo usage | Không hiểu đổi tags thành tăng/giảm tải giả |
| Công cụ nội bộ | Schema hoặc field cần dùng còn được hỗ trợ |

Integration Datadog Agent dựa trên OpenMetrics hiện thay integration Agent Metrics cũ; tên, type và tags có khác biệt, gồm việc chuyển một số counters sang tên `.count`. Nâng hoặc chuyển integration cần kiểm tra mapping tài sản theo tài liệu, không chỉ copy dashboard cũ. [Tài liệu Datadog Agent integration](https://docs.datadoghq.com/integrations/datadog-agent-openmetrics/).

Một monitor không có dữ liệu sau nâng cấp có thể là lỗi đường thu thập hoặc query dùng tên cũ. Canary phải có khả năng phân biệt hai tình huống.

## 6. Chọn canary đại diện và nhóm đối chứng

Canary là tập nhỏ được thay đổi trước để đánh giá tác động, với giới hạn phạm vi rõ ràng. “Nhỏ” cần đi cùng “đại diện”.

Một canary chỉ có máy nhàn rỗi không chứng minh behavior dưới tải. Một canary chỉ có Linux không chứng minh Windows. Tuy nhiên, không cần thử mọi tổ hợp tưởng tượng; ưu tiên các nhóm đang có trong inventory và đường dữ liệu quan trọng.

Bảng thiết kế giả định:

| Nhóm đại diện | Điều cần chứng minh | Đối chứng |
|---|---|---|
| Host thu logs nhiều | Đọc, gửi, rotation và freshness | Host cùng vai trò, phiên bản cũ |
| Ứng dụng có APM | Tạo spans, tags và liên kết mẫu | Workload tương đương chưa nâng |
| Custom check | Tính tương thích và kết quả đo | Instance cũ cùng nguồn phù hợp |
| Qua proxy | Đường endpoint và payload | Cùng proxy với cấu hình đã biết |
| Tài nguyên hạn chế | Khởi động cùng mức dùng tài nguyên | Baseline của nhóm cùng cỡ |

Đối chứng không cần có số tuyệt đối giống canary. Nó cần đủ tương đồng để nhận diện thay đổi do tải chung và thay đổi chỉ xảy ra ở phiên bản mới.

Không dùng nhãn `version` của ứng dụng như thể nó là phiên bản Agent. Chọn metadata cho từng thành phần rõ ràng; nếu thêm tag chiến dịch nội bộ, giữ miền giá trị nhỏ và có hạn sử dụng.

Trước khi bắt đầu, xác nhận chính xác danh sách đối tượng. Một query tags có phạm vi rộng hơn ý định có thể làm “canary” trở thành rollout lớn ngay từ đầu.

Không triển khai thêm một Agent song song thu cùng nguồn chỉ để tạo nhóm so sánh nếu chưa có thiết kế tránh trùng dữ liệu, tranh quyền hoặc cổng. Nhóm đối chứng nên được tạo theo kiến trúc đã kiểm chứng.

## 7. Ghi baseline cùng tải và các bằng chứng đầu cuối

Baseline cần đủ để phân biệt thay đổi phần mềm với thay đổi hoạt động nghiệp vụ.

| Nhóm đo | Nội dung cần ghi |
|---|---|
| Tiến trình | Version thực tế, restart và thời điểm khởi động |
| Integration | Instance kỳ vọng, lỗi cùng thời gian thực thi |
| Vận chuyển | Lỗi gửi, retry, queue và drop |
| Độ mới dữ liệu | Mốc nguồn và thời điểm có thể sử dụng |
| Chất lượng metadata | Host, service, env và trường liên kết |
| Tài nguyên | CPU, memory, disk và giới hạn |
| Usage | Events, bytes hoặc chỉ tiêu phù hợp, có đơn vị |
| Sức khỏe ứng dụng | Latency, lỗi cùng tải trong cùng phạm vi |
| Tài sản phụ thuộc | Query, monitor và SLO thiết yếu có dữ liệu |

Một số câu hỏi không thể trả lời chỉ bằng throughput. Sau nâng cấp thấy logs gửi nhiều hơn có thể do tăng tải, sửa được lỗi mất log, trùng collection hoặc parser thay đổi cách chia event. Cần đủ bằng chứng để phân biệt.

Một mẫu đầu cuối cho lab có thể gồm:

```text
Metric hoặc check có giá trị biết trước
Một log mới có định danh thử nghiệm
Một request tạo trace của luồng kiểm tra
Các tags cần dùng để tìm lại
Thời điểm phát và thời điểm quan sát được ở đích
```

Không cần dùng dữ liệu khách hàng thật cho mẫu này.

Giữ baseline trước canary và nhóm đối chứng trong cùng thời gian canary. Hai nguồn giúp giải thích trường hợp toàn hệ thống cùng tăng tải.

Nếu phiên bản mới đổi chính metric tự giám sát, cần có một đường quan sát độc lập hoặc mapping đã thử. Không dùng một monitor đã mất nguồn làm bằng chứng rằng nâng cấp không gây lỗi.

Baseline không cần thu mọi thứ. Nó cần bao phủ các câu hỏi quyết định GO, HOLD hoặc ROLLBACK và có chủ sở hữu đọc kết quả.

## 8. Đặt các tiêu chí GO, HOLD và ROLLBACK trước khi chạy

Một đợt canary cần một cơ chế quyết định rõ ràng:

| Quyết định | Ý nghĩa |
|---|---|
| GO | Các bằng chứng bắt buộc đạt, có thể xem xét mở rộng trong phạm vi đã giao |
| HOLD | Chưa đủ dữ liệu, điều kiện so sánh không phù hợp hoặc có vấn đề chưa giải thích |
| ROLLBACK | Có vi phạm tiêu chí cần khôi phục bằng phương án đã chuẩn bị |

Không có dữ liệu không được mặc định là GO. Đó có thể chính là dấu hiệu đường quan sát bị hỏng.

Bảng tiêu chí giả định:

| Tiêu chí | Điều kiện được mô tả trong kế hoạch |
|---|---|
| Thành phần chạy đúng artifact | Version hoặc digest đã xác minh trên toàn canary |
| Integration thiết yếu | Không có lỗi mới chưa giải thích |
| Mẫu đầu cuối | Tìm được với metadata và độ mới đáp ứng yêu cầu |
| Drop | Không xuất hiện mức mất bằng chứng ngoài mức đã chấp nhận |
| Queue | Không tăng kéo dài mà chưa giải thích được |
| Ứng dụng | Không có suy giảm vượt tiêu chí so với baseline/đối chứng |
| Tài nguyên | Không vượt giới hạn vận hành đã định |
| Tài sản giám sát | Các query cùng monitor cần thiết còn dùng đúng |

Giá trị ngưỡng và thời gian quan sát phải được điền theo hệ thống thật. Một số cố định trong bài học không phải quy tắc an toàn chung.

Cần xác định sự kiện nào phải phản ứng ngay và sự kiện nào cần xác nhận bằng cửa sổ. Ví dụ, crash loop hoặc mất một đường telemetry thiết yếu có thể khác với một điểm CPU tăng khi khởi động.

Ghi rõ ai được quyết định dừng, ai thực hiện rollback và ai xác minh khôi phục. Thời gian chờ một cuộc họp không nên là phần còn thiếu của runbook khi canary đã ảnh hưởng chức năng.

Một điều kiện ngoại lệ cần có lý do, người chịu trách nhiệm và phạm vi. Không đổi ngưỡng trong lúc chạy chỉ để coi kết quả là đạt mà không ghi thay đổi yêu cầu.

## 9. Kiểm tra lab trước và dành đủ chu kỳ quan sát

Trước canary trên hệ thống phục vụ công việc thật, lab cần bao phủ các đường có rủi ro từ ma trận tương thích.

Một kế hoạch thử:

| Nhóm thử | Ví dụ cần chứng minh |
|---|---|
| Cấu hình | File hoặc giá trị hiệu lực được nạp đúng |
| Integration | Instance có kết quả kỳ vọng |
| Logs | Log mới, multiline và rotation nếu nguồn sử dụng |
| APM | Request có spans cùng tags cần thiết |
| Mạng | Proxy hoặc đường endpoint đang dùng hoạt động |
| Tài sản | Dashboard và monitor tương thích query mới |
| Tài nguyên | Có đủ disk lúc nâng và mức chạy ổn định |
| Khôi phục | Trở lại artifact/cấu hình đã xác nhận |

Bài học không yêu cầu chạy các thử nghiệm này trên workspace hoặc production. Đây là các công việc cần có trong quy trình được cấp quyền.

Không kết thúc quan sát chỉ vì tiến trình đã chạy vài phút. Nếu một check chạy theo lịch thưa hoặc lỗi chỉ xuất hiện khi rotation, cần ít nhất bao phủ sự kiện quan trọng đó hoặc ghi rằng chưa thử được.

Thời gian quan sát nên trả lời:

```text
Đã có đủ tải đại diện chưa?
Đã chạy các integration thiết yếu chưa?
Đã tạo mẫu đầu cuối sau thay đổi chưa?
Đã thấy các tác vụ theo lịch cần thiết chưa?
Đã xác nhận queue và freshness ổn định chưa?
Đã thử khôi phục trên lab phù hợp chưa?
```

Nếu chưa có tải hoặc sự kiện cần thiết, lựa chọn có thể là HOLD hoặc tổ chức một thử nghiệm lab có kiểm soát. Thời gian trôi qua không tự là bằng chứng tương thích.

Đồng thời, tránh kéo dài debug hoặc nhân đôi thu thập vô hạn để chờ kết quả. Mọi cấu hình hỗ trợ thử cần có hạn và người kết thúc.

## 10. Chọn cơ chế triển khai theo môi trường

Không dùng một runbook nâng Agent VM cho mọi container hoặc cluster.

Fleet Automation hỗ trợ quản lý nâng cấp từ xa cho các VM Linux và Windows đáp ứng điều kiện; đường remote upgrade này không hỗ trợ Agent trong containerized workloads. Cần xác minh version, Remote Configuration, remote management và tài nguyên theo tài liệu trước khi dùng. [Tài liệu Upgrade Agents](https://docs.datadoghq.com/agent/fleet_automation/upgrade_agents/).

Với Kubernetes, cần quản lý bộ thành phần cùng công cụ đang sở hữu chúng. Datadog khuyến nghị Agent và Cluster Agent có phiên bản phù hợp nhau và cung cấp ma trận theo Kubernetes. Chart hoặc Operator version là thông tin riêng, không phải chỉ một tên khác của Agent version. [Tài liệu Install the Datadog Agent on Kubernetes](https://docs.datadoghq.com/containers/kubernetes/installation/).

RollingUpdate của DaemonSet kiểm soát cách thay pods; OnDelete có hành vi cập nhật khác. Một rolling update không tự cung cấp đánh giá ngữ nghĩa telemetry hoặc một canary đại diện. Cần hiểu update strategy cùng giới hạn triển khai trước khi chọn cách thử. [Tài liệu cập nhật DaemonSet của Kubernetes](https://kubernetes.io/docs/tasks/manage-daemon/update-daemon-set/).

Một bảng phân công:

| Môi trường | Nguồn thao tác có thể chọn | Điều phải xác minh |
|---|---|---|
| VM do configuration management sở hữu | Chính công cụ đó | Phiên bản đích, phạm vi và khôi phục |
| VM dùng Fleet Automation | Quy trình Fleet được cấp quyền | Điều kiện hỗ trợ và trạng thái triển khai |
| Kubernetes do Operator quản lý | Cấu hình khai báo của Operator | Các thành phần và reconcile |
| Kubernetes dùng Helm/GitOps | Release hoặc nguồn khai báo đang quản lý | Diff, selectors, version và kế hoạch trở lại |
| SDK đóng trong ứng dụng | Quy trình phát hành ứng dụng | Runtime, artifact và restart/redeploy cần thiết |

Bảng không yêu cầu chuyển công cụ đang dùng. Nó nhấn mạnh việc thay đổi phải qua đúng nguồn quản lý của hệ thống.

## 11. Giữ một nguồn quản lý trạng thái và chia rollout thành đợt

Datadog khuyến nghị quản lý nâng cấp qua một nguồn tại một thời điểm. Nếu configuration management áp lại phiên bản khác sau thao tác Fleet, trạng thái thực tế có thể bị đổi trở lại ngoài ý định. [Tài liệu Upgrade precedence](https://docs.datadoghq.com/agent/fleet_automation/upgrade_agents/#upgrade-precedence).

Nguyên tắc này cũng hữu ích với hệ thống khai báo: sửa tài nguyên con bằng tay có thể bị controller hoặc GitOps đưa trở lại. Kế hoạch cần nêu nơi thay đổi có hiệu lực bền vững.

Sơ đồ quyết định đề xuất:

```mermaid
flowchart LR
    A[Inventory và ma trận] --> B[Lab cùng thử khôi phục]
    B --> C[Canary đại diện]
    C --> D{Bằng chứng}
    D -->|Đạt| E[Đợt mở rộng có giới hạn]
    D -->|Chưa đủ| F[HOLD và làm rõ]
    D -->|Vi phạm| G[Dừng mở rộng và rollback]
    E --> D
    E --> H[Phần còn lại và xác minh cuối]
    G --> I[Kiểm tra dữ liệu và trạng thái khôi phục]
```

Một kế hoạch giả định cho 100 VM có thể dùng lab riêng, rồi một tập canary 5 VM, sau đó các đợt được xác định. Con số 5 không phải tỷ lệ được bảo đảm an toàn; cần xem vai trò, tải và mức ảnh hưởng của các VM đó.

Mỗi đợt cần có danh sách đối tượng, artifact, thời gian quan sát, người quyết định cùng kết quả gates. Không mở rộng chỉ vì công cụ triển khai báo complete.

Nếu phải HOLD một cohort, ghi những phần còn ở bản cũ. Trạng thái mixed-version có thể tồn tại trong lúc thử; cần biết nó nằm trong ma trận tương thích và có thời hạn xử lý.

Sau khi đủ bằng chứng, thực hiện phần tiếp theo trong phạm vi đã được giao. Quy trình không cần tạo thêm vòng xin xác nhận cho từng thao tác đã được ủy quyền, nhưng cần có kết quả cụ thể tại mỗi điểm ra quyết định.

## 12. Chuẩn bị rollback như một trạng thái hoàn chỉnh

Rollback không chỉ là ghi “cài version cũ”.

Hồ sơ rollback:

| Thành phần | Nội dung phải sẵn sàng |
|---|---|
| Artifact | Gói, image hoặc SDK đã xác định và còn lấy được |
| Cấu hình | Phiên bản cấu hình tương thích với artifact cũ |
| Integration | Custom checks và dependencies phù hợp |
| Runtime | Môi trường đủ khả năng chạy trạng thái cũ |
| Deployment source | Nơi khai báo cần trở lại để không bị ghi đè |
| Quyền và kết nối | Người/công cụ có thể thực hiện trong tình huống lỗi |
| Trạng thái cục bộ | Những phần cần giữ, kiểm tra hoặc xử lý theo tài liệu |
| Kiểm chứng | Mẫu đầu cuối và baseline để xác nhận khôi phục |

Đặc biệt, nếu cấu hình mới chứa tùy chọn bản cũ không hỗ trợ, chỉ đổi binary có thể chưa khôi phục đúng. Cần kiểm tra khả năng trở lại của cả bundle.

Fleet Automation có cơ chế tự trở về phiên bản trước khi quy trình upgrade thất bại. Cơ chế đó không thay thế việc kiểm tra mất tags, thiếu spans hoặc query sai sau một nâng cấp đã được công cụ coi là thành công. [Tài liệu Upgrade process](https://docs.datadoghq.com/agent/fleet_automation/upgrade_agents/#upgrade-process).

Không suy luận mọi cơ chế cài đặt khác cũng có cùng tự động rollback. Với mỗi công cụ, ghi rõ lỗi nào nó phát hiện, hành động nào nó thực hiện và phần nào vẫn cần runbook.

Nên thử khôi phục trong lab có đại diện. Bằng chứng phải gồm phiên bản thực tế cùng dữ liệu sử dụng được, không chỉ exit code của lệnh.

Không xóa hàng đợi, offsets hoặc dữ liệu trạng thái để làm Agent chạy lại khi chưa có căn cứ cho thao tác đó. Việc xử lý state cần theo đường triển khai và tài liệu phù hợp, với ảnh hưởng mất hoặc trùng dữ liệu được đánh giá rõ.

## 13. Runbook rollback: dừng lan rộng, trở lại trạng thái đã biết và xác minh

Khi đạt điều kiện rollback đã định, thực hiện theo trình tự phù hợp công cụ và phạm vi được giao.

### Bước 1: dừng mở rộng

Xác nhận không còn job, lịch hoặc controller khác tiếp tục đưa phiên bản đích sang nhóm mới. “Dừng thao tác đang nhìn thấy” chưa đủ nếu một nguồn quản lý khác vẫn tự triển khai.

Ghi danh sách đối tượng đã nhận thay đổi, đang xử lý và chưa thay. Đây là mẫu số cho phần kiểm tra sau khôi phục.

### Bước 2: giữ bằng chứng tối thiểu

Lưu trạng thái phiên bản, thời điểm lỗi, cấu hình có hiệu lực và dấu hiệu suy giảm. Không kéo dài việc thu bằng chứng đến mức vượt yêu cầu khôi phục; chọn phần cần để giải thích nguyên nhân.

Một snapshot có thể gồm:

```text
Cohort:
Artifact thực tế:
Thời điểm bắt đầu:
Triệu chứng và mức ảnh hưởng:
Version/cấu hình trước:
Queue, drop, freshness liên quan:
Integration hoặc luồng mẫu thất bại:
Hành động sẽ thực hiện:
```

### Bước 3: áp lại bundle rollback qua nguồn quản lý

Thực hiện bằng cơ chế đã thử và phù hợp nền tảng. Nếu ứng dụng đóng SDK trong image, rollback có thể là một đợt redeploy ứng dụng; nếu Agent do công cụ khai báo quản lý, cần trở lại nguồn khai báo đúng.

Bài học không đưa một lệnh downgrade chung vì các phương pháp không có cùng yêu cầu về artifact, cấu hình và state.

### Bước 4: kiểm tra trạng thái thực tế

Trên Linux được cấp quyền, các ví dụ đọc trạng thái có thể gồm:

```bash
sudo datadog-agent version
sudo datadog-agent status
sudo datadog-agent health
```

Đối với container hoặc nền tảng khác, dùng lệnh tương ứng theo môi trường. Tài liệu Agent Commands mô tả các subcommands và cách xem thông tin Agent; đầu ra cần được đọc cùng phiên bản thực tế. [Tài liệu Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/).

Version cũ đã chạy là cần nhưng chưa đủ. Kiểm tra cả cấu hình, instance integration và dữ liệu mới.

### Bước 5: xác nhận khả năng quan sát trở lại

Phát hoặc chờ mẫu mới theo kế hoạch, kiểm tra tags, độ trễ, tài sản và sức khỏe ứng dụng. Queue giảm cần được giải thích cùng throughput và drop; không mặc định queue rỗng nghĩa là mọi dữ liệu đã giao đủ.

### Bước 6: ghi phần không thể tự phục hồi

Rollback không tái tạo telemetry đã không được thu, bị loại hoặc mất trong khoảng ảnh hưởng. Ghi rõ cửa sổ thiếu bằng chứng, phần có thể tìm lại và phần chưa xác minh.

Một rollback chỉ hoàn tất khi trạng thái cần dùng được kiểm chứng, không khi lệnh cuối cùng trả exit code thành công.

## 14. So sánh canary với tải và nhóm đối chứng

Nếu tải thay đổi, số liệu tuyệt đối dễ dẫn tới kết luận sai.

Bộ dữ liệu giả định:

| Nhóm | Giai đoạn | Requests | Log events |
|---|---|---:|---:|
| Đối chứng | Trước | 1.000 | 2.000 |
| Đối chứng | Sau | 1.100 | 2.200 |
| Canary | Trước | 1.000 | 2.000 |
| Canary | Sau | 1.100 | 3.300 |

Đối chứng tăng log 10% cùng requests tăng 10%; tỷ lệ vẫn là 2 logs/request. Canary tăng log từ 2 lên 3 logs/request, tức tăng 50% ở chỉ tiêu chuẩn hóa đó.

Không thể từ bảng kết luận binary mới chắc chắn gây trùng logs. Các giả thuyết gồm:

- Có nguồn thu trùng.
- Chính sách log hoặc multiline thay đổi.
- Canary có luồng nghiệp vụ khác.
- Một lỗi vốn làm mất log đã được sửa.
- Bộ đếm hoặc phạm vi query đã đổi.

Cần thêm mẫu và cấu hình để phân biệt.

Phép chuẩn hóa cũng có giới hạn. Memory Agent không nhất thiết tỷ lệ tuyến tính với requests; một số metric hạ tầng đo trạng thái, không phải sự kiện. Chọn mẫu số theo ý nghĩa của đại lượng.

Bảng phân tích nên có:

```text
Chỉ tiêu:
Đơn vị:
Phạm vi:
Tải liên quan:
Baseline:
Đối chứng:
Kết quả sau thay đổi:
Khác biệt có chủ đích:
Khác biệt chưa giải thích:
Quyết định:
```

Không dùng riêng trung bình toàn fleet nếu một nhóm có lỗi nghiêm trọng. Một cohort nhỏ crash loop có thể bị phần lớn máy ổn định làm mờ.

Nếu một chỉ tiêu không thể so do nguồn đo đã thay đổi, đánh dấu HOLD cho tiêu chí đó và dùng bằng chứng khác đã được chấp nhận. Không thay số thiếu bằng 0 để tiếp tục mở rộng.

## 15. Bảo vệ khả năng quan sát trong chính đợt nâng cấp

Đội đang nâng công cụ dùng để nhìn hệ thống. Nếu đường telemetry hỏng, chính bằng chứng để đánh giá có thể biến mất.

Cần chuẩn bị ít nhất một đường xác minh không hoàn toàn phụ thuộc vào thành phần đang đổi, tùy kiến trúc:

| Đường bổ sung | Giá trị |
|---|---|
| Inventory hoặc supervisor | Biết đối tượng kỳ vọng có còn tồn tại |
| Trạng thái tại host/container | Xem tiến trình, phiên bản và lỗi cục bộ |
| Nhóm đối chứng giữ phiên bản cũ | Phân biệt vấn đề chung với vấn đề riêng |
| Sức khỏe ứng dụng từ nguồn phù hợp | Phát hiện ảnh hưởng dù Agent không gửi |
| Log hoặc mẫu đầu cuối được giữ dấu vết | Đối chiếu dữ liệu thực sự tới nơi sử dụng |

Không cần triển khai một hệ thống giám sát thứ hai cho mọi bài tập. Mục tiêu là tránh vòng suy luận “không nhận cảnh báo nên canary tốt” khi monitor đã mất dữ liệu.

Các trạng thái cần tách:

```text
Tốt: có dữ liệu chứng minh các tiêu chí đạt.
Xấu: có bằng chứng vi phạm tiêu chí.
Chưa biết: không đủ dữ liệu để đánh giá.
```

Trong nhiều kế hoạch, mất khả năng quan sát một đường thiết yếu có thể là tiêu chí dừng hoặc rollback đã được đặt trước. Không đợi đủ số lỗi ứng dụng nếu chính nguồn phát hiện lỗi đã không còn.

Cũng cần giữ các thay đổi cảnh báo có phạm vi. Nếu tạm giảm nhiễu trong cửa sổ nâng, ghi rõ monitor nào và trong bao lâu; không để thao tác mute che mất vấn đề chưa được đánh giá.

Nhìn thấy dữ liệu host trở lại không chứng minh logs, APM, integration và các tính năng khác đều phục hồi. Bộ kiểm tra phải quay về ma trận đường dữ liệu ban đầu.

## 16. Thực hành thiết kế một chiến dịch giả định

Bài tập dùng sáu nhóm để luyện cách chọn đại diện, không phải danh sách hạ tầng thật.

| Nhóm | Môi trường | Đặc điểm |
|---|---|---|
| A | Linux VM lab | Host metrics và một integration chuẩn |
| B | Linux VM lab | Custom check cùng proxy |
| C | Windows VM lab | File logs và rotation |
| D | Kubernetes lab | Node Agent cùng Cluster Agent |
| E | Ứng dụng lab | SDK và một luồng trace có kiểm chứng |
| F | Nhóm đối chứng | Chưa nhận phiên bản mới |

Mục tiêu giả định: đánh giá Agent đích P1 thay P0, trong khi SDK và cấu hình nghiệp vụ giữ nguyên ở đợt đầu. Nếu một dependency bắt buộc thay cùng, cần nêu lại phạm vi.

### Phần 1: điền ma trận

Với từng nhóm, ghi:

1. Artifact P0 và P1 chính xác.
2. Hệ điều hành, kiến trúc hoặc Kubernetes.
3. Thành phần phụ thuộc.
4. Tài liệu tương thích cần dùng.
5. Trạng thái đã xác minh hoặc còn thiếu.
6. Bundle rollback.
7. Đường đầu cuối để thử.

Nếu nhóm B chưa xác nhận runtime custom check, nhóm đó không được tự coi là đạt nhờ nhóm A.

### Phần 2: thiết kế gates

Chọn tiêu chí bằng câu có thể kiểm tra, chẳng hạn:

```text
Mẫu log mới tìm được đúng service/env.
Instance custom check trả kết quả biết trước.
Luồng thử có spans cần thiết.
Không có lỗi gửi hoặc drop mới chưa giải thích.
Monitor thiết yếu vẫn có dữ liệu sau đổi metric.
Tài nguyên không vượt tiêu chí được nhóm sở hữu xác nhận.
```

Điền ngưỡng cùng thời gian dựa trên lab nếu có. Nếu chỉ làm trên giấy, mô tả bằng chứng cần thu và ghi rõ chưa có số thực nghiệm.

### Phần 3: xử lý kết quả giả định

Cho các kết quả:

| Nhóm | Công cụ báo triển khai | Bằng chứng chức năng |
|---|---|---|
| A | Thành công | Mẫu và integration đạt |
| B | Thành công | Custom check không nạp |
| C | Thành công | Log mới đạt, chưa thử rotation |
| D | Thành công | Chưa xác nhận đủ bộ phiên bản |
| E | Chưa thay SDK | Trace đối chứng vẫn đạt |
| F | Không thay | Không có suy giảm tương ứng |

Quyết định phù hợp trong bài:

- A có bằng chứng đạt phạm vi đã thử.
- B phải dừng mở rộng phần ảnh hưởng và xử lý theo tiêu chí rollback hoặc sửa được giao.
- C chưa đủ bằng chứng cho tiêu chí rotation nếu đó là điều kiện bắt buộc.
- D cần xác minh tương thích bộ thành phần, chưa thể GO.
- E và F giúp đối chiếu, không thay phần kiểm chứng còn thiếu của B–D.

Không mở rộng toàn chiến dịch chỉ vì phần mềm ở mọi nhóm đã cài thành công.

### Phần 4: lập một phiếu rollback cho B

Ghi artifact, custom check, dependencies, cấu hình và nguồn triển khai cần trở lại. Sau đó đặt mẫu xác nhận check cùng dữ liệu ở đích.

Nêu riêng khoảng thiếu dữ liệu của check trong lúc lỗi. Khôi phục check chạy mới không chứng minh lịch sử trong khoảng đó đã được đo lại.

### Phần 5: nộp kết quả

Sản phẩm của bài gồm inventory, ma trận, nhóm thử, gates, kế hoạch rollback và bảng quyết định theo kết quả. Không cần thực thi nâng cấp để hoàn thành thiết kế.

## 17. Ghi nhận kết quả chiến dịch và xử lý phần chưa nâng

Một chiến dịch có thể hoàn tất toàn bộ, dừng có kiểm soát hoặc để một số nhóm chờ xử lý. Báo cáo cần phản ánh trạng thái thật.

| Nội dung | Cần ghi |
|---|---|
| Phạm vi ban đầu | Danh sách hoặc tiêu chí đối tượng |
| Đã nâng | Artifact cùng số đối tượng xác nhận |
| Đã rollback | Nhóm, lý do và kết quả khôi phục |
| Chưa nâng | Lý do, trạng thái tương thích và chủ sở hữu |
| Cấu hình | Phiên bản thực tế cùng nguồn quản lý |
| Bằng chứng | Gates, mẫu đầu cuối và theo dõi |
| Ảnh hưởng | Telemetry thiếu, trùng hoặc đến muộn |
| Tài sản | Query hoặc monitor đã migration |
| Việc còn lại | Người chịu trách nhiệm và hạn xem lại |

Không dùng một tỷ lệ triển khai làm đại diện duy nhất cho độ hoàn tất. “95% đã nhận artifact” vẫn có thể còn một nhóm thiết yếu chưa được kiểm chứng.

Đối chiếu inventory kỳ vọng với trạng thái thực tế. Một máy mất khỏi giao diện quản lý không được tự biến thành máy đã thành công hoặc đã chủ động loại khỏi chiến dịch.

Với nhóm ở phiên bản cũ, ghi rủi ro hoặc giới hạn theo căn cứ tương thích. Không giữ một trạng thái mixed-version không có người sở hữu vô thời hạn, nhưng cũng không ép nâng khi điều kiện chưa đạt.

Sau sự cố canary, cập nhật tập kiểm tra và ma trận để lần sau phát hiện sớm hơn. Nếu lỗi là query đổi type, lưu mapping; nếu lỗi là custom check, thêm trường hợp runtime và dependency phù hợp.

Thành công của canary không phải luôn mở rộng. Dừng sớm với bằng chứng và khôi phục đúng cũng là kết quả có giá trị của quy trình.

## 18. Tự kiểm tra quy trình trước đợt tiếp theo

**Canary khác rollout nhỏ ở điểm nào?**

Canary cần tập đại diện, đối chứng hoặc baseline, tiêu chí quyết định và cách dừng/khôi phục. Chỉ triển khai ít máy mà không đọc bằng chứng vẫn thiếu phần đánh giá.

**Công cụ báo upgrade thành công có đủ để GO không?**

Chưa đủ. Cần integration, dữ liệu đầu cuối, metadata, tài sản cùng tài nguyên đáp ứng tiêu chí. Một lỗi ngữ nghĩa có thể không làm tiến trình cài đặt thất bại.

**Tự động rollback có thay thế runbook không?**

Không nên suy rộng như vậy. Cần biết cơ chế tự động phát hiện loại lỗi nào; vẫn cần kế hoạch cho lỗi chức năng sau cài, các nguồn quản lý khác và phần dữ liệu bị ảnh hưởng.

**Tại sao cần artifact cũ cùng cấu hình cũ?**

Vì khả năng chạy phụ thuộc cả bundle. Binary cũ có thể không dùng được tùy chọn hoặc dependency vừa được thay.

**Có thể dùng host xanh làm bằng chứng cho mọi telemetry không?**

Không. Mỗi đường logs, metrics, APM hoặc integration cần mẫu phù hợp. Tín hiệu của một đường không tự chứng minh mọi đường khác.

**Khi nào chọn HOLD?**

Khi thiếu dữ liệu, chưa đủ tải đại diện, chưa qua tác vụ theo lịch cần thử hoặc chưa giải thích được khác biệt. HOLD phải có bước làm rõ cụ thể, không chỉ để chiến dịch đứng yên.

**Rollback có khôi phục mọi dữ liệu thiếu không?**

Không có bảo đảm như vậy. Cần ghi khoảng ảnh hưởng và đánh giá bản lưu hoặc khả năng đo lại phù hợp. Luồng mới khỏe là một kết quả riêng với phục hồi dữ liệu cũ.

Một quy trình nâng cấp có thể tin cậy phải chỉ rõ trạng thái đích, bằng chứng tương thích, lý do mở rộng, điều kiện dừng và cách chứng minh hệ thống đã trở lại khả năng quan sát cần dùng sau khôi phục.
