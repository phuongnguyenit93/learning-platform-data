# Vai trò trưởng nhóm kỹ thuật và người trực tiếp thực hiện thay đổi

Khi một dịch vụ đang gặp sự cố nghiêm trọng, việc biết *cần làm gì* và việc *thực sự thay đổi hệ thống* là hai trách nhiệm liên quan nhưng khác nhau. **Trưởng nhóm kỹ thuật** (Technical Lead, viết tắt **TL**) dẫn dắt điều tra, đề xuất hướng giảm thiểu và xác định cách kiểm chứng. **Người thực thi thay đổi** (Change Executor hoặc Operator) thao tác trên hệ thống theo phạm vi, điều kiện an toàn và quyền truy cập được cấp. Hai vai trò phối hợp dưới nhịp điều phối của **Incident Commander (IC)** để khôi phục dịch vụ có kiểm soát.

Bài thuộc chương **Tổ chức chỉ huy** trong module **DEVOPS_INCIDENT_MANAGEMENT**. Phạm vi kiến thức của module là quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng, Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp đến postmortem không đổ lỗi, cải tiến runbook và diễn tập. Nội dung dưới đây tập trung vào trách nhiệm kỹ thuật và hoạt động thay đổi trong thời gian ứng cứu. Cơ chế cấp quyền, phê duyệt thay đổi khẩn cấp và phân cấp SEV phải tuân theo chính sách cụ thể của từng tổ chức.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt trách nhiệm của IC, TL, người thực thi và người phê duyệt thay đổi khẩn cấp.
2. Chuyển một giả thuyết kỹ thuật thành kế hoạch giảm thiểu có phạm vi, người phụ trách, điều kiện dừng, phương án quay lui và tiêu chí xác minh.
3. Thực thi thay đổi an toàn trong lúc sự cố đang diễn ra, đặc biệt với rollback, feature flag, điều chỉnh lưu lượng và các thao tác có nguy cơ ảnh hưởng dữ liệu.
4. Báo cáo tiến độ, xử lý bất đồng, phối hợp nhiều nhóm, bàn giao ca và cung cấp bằng chứng cho postmortem.
5. Nhận biết khi nào cần dừng thao tác hoặc chuyển cấp vì vượt giới hạn quyền, rủi ro hoặc dữ liệu quan sát.

## 1. Ba tầng trách nhiệm trong Incident Command

Giả sử API thanh toán bắt đầu trả lỗi hàng loạt sau một lần triển khai. Trong kênh xử lý có thể có nhiều kỹ sư, nhưng nhóm cần trả lời rõ:

- **IC:** “Ta ưu tiên khôi phục tác động nào trước, ai đang làm gì, khi nào cập nhật, và cần chuyển cấp cho ai?”
- **TL:** “Bằng chứng đang chỉ đến những hướng nào, phương án nào giảm tác động an toàn nhất, làm sao biết nó hiệu quả?”
- **Người thực thi:** “Lệnh và thao tác chính xác là gì, tôi có quyền và phê duyệt cần thiết chưa, điều kiện nào buộc tôi dừng, tôi sẽ xác nhận kết quả bằng cách nào?”

**TL chịu trách nhiệm chuyên môn cho hướng xử lý**, trong khi **người thực thi chịu trách nhiệm thao tác chính xác và báo cáo kết quả thực tế**. Hai người có thể là cùng một cá nhân trong sự cố nhỏ, nhưng vẫn phải phân biệt hai loại quyết định. Nếu chính sách yêu cầu phê duyệt độc lập hoặc kiểm tra hai người, không được bỏ qua chỉ vì một người đang kiêm nhiều vai.

| Vai trò | Trọng tâm trách nhiệm | Điều không tự động đi kèm |
| --- | --- | --- |
| **Incident Commander (IC)** | Nhịp điều phối, phân vai, ưu tiên công việc, escalations, trạng thái sự cố và truyền thông tổng thể. | Không tự có thẩm quyền chuyên môn cho mọi thay đổi, không tự có quyền production. |
| **Technical Lead (TL)** | Đánh giá dữ liệu, tổ chức điều tra, so sánh phương án giảm thiểu, đưa ra khuyến nghị và tiêu chí xác minh. | Không tự được miễn chính sách change management, kiểm soát quyền hoặc quy trình bảo mật. |
| **Change Executor / Operator** | Chuẩn bị, xác minh điều kiện, thực thi thay đổi được giao, theo dõi tín hiệu an toàn, dừng/rollback theo quy trình và ghi bằng chứng. | Không tự được mở rộng phạm vi, thay đổi mục tiêu hoặc tiếp tục khi điều kiện an toàn không còn đúng. |
| **Approver / chủ hệ thống / người chịu trách nhiệm rủi ro** | Phê duyệt những thay đổi mà quy trình yêu cầu, nhất là thao tác ảnh hưởng lớn hoặc có thể mất dữ liệu. | Không mặc nhiên trực tiếp thực thi hay thay thế điều phối của IC. |
| **Communications Lead / Scribe** | Thông tin có kiểm chứng cho stakeholder; ghi timeline, người quyết định, hành động, kết quả và liên kết chứng cứ. | Không tự diễn giải giả thuyết thành nguyên nhân đã xác nhận. |

Quyền **khuyến nghị**, **phê duyệt**, **thực thi** và **xác nhận hiệu quả** cần được phân biệt. Tổ chức có thể gộp một số vai trong tình huống ít người, nhưng không nên gộp các kiểm soát độc lập bắt buộc.

## 2. Trưởng nhóm kỹ thuật: dẫn dắt điều tra và giảm thiểu

TL là đầu mối kỹ thuật giúp IC đưa ra quyết định điều phối dựa trên bằng chứng. Điều này bao gồm tổ chức chuyên gia của các thành phần liên quan, phân công giả thuyết, đánh giá phương án và định nghĩa cách nhận biết hệ thống đã phục hồi. TL không nhất thiết là người có thâm niên hoặc cấp bậc cao nhất; điều quan trọng là đủ hiểu kiến trúc, biết cách tìm chuyên gia đúng và có khả năng tổng hợp thông tin dưới áp lực.

### 2.1. Tạo bức tranh kỹ thuật chung

Trong vài phút đầu, TL nên tóm tắt:

| Câu hỏi | Ví dụ câu trả lời có ích |
| --- | --- |
| **Tác động quan sát được?** | 18% yêu cầu checkout trả 5xx; p95 latency tăng từ 450 ms lên 4,2 giây. |
| **Phạm vi?** | Chỉ phiên bản API mới tại vùng A; vùng B chưa thấy cùng triệu chứng. |
| **Thời điểm?** | Triệu chứng bắt đầu lúc 14:06, khoảng ba phút sau thay đổi cấu hình. |
| **Nguồn dữ liệu?** | Dashboard tỷ lệ lỗi theo phiên bản, trace request, log không chứa bí mật, báo cáo hỗ trợ khách hàng. |
| **Điều chưa rõ?** | Cấu hình mới có phải nguyên nhân hay chỉ trùng thời điểm? Có giao dịch nào xử lý lặp không? |
| **Mục tiêu trước mắt?** | Đưa checkout về trạng thái có thể giao dịch ổn định, chưa yêu cầu xác định root cause. |

Sự tương quan thời gian **không đủ chứng minh quan hệ nhân quả**. TL nên nói rõ điều gì đã được đo, điều gì còn là giả thuyết và bằng chứng nào có thể loại trừ giả thuyết đó.

### 2.2. Chia điều tra thành các nhánh độc lập

Ví dụ khi checkout lỗi:

- **Nhánh ứng dụng:** so sánh phiên bản đang chạy, cấu hình, log và trace của request lỗi.
- **Nhánh phụ thuộc:** trạng thái cơ sở dữ liệu, dịch vụ thanh toán, DNS, hàng đợi hoặc mạng.
- **Nhánh trải nghiệm người dùng:** tỷ lệ thành công thực tế, số đơn đang treo, hành vi retry và tác động theo nhóm khách hàng.

Mỗi nhánh có **một owner**, câu hỏi cần trả lời, nguồn bằng chứng và thời điểm báo cáo. Nếu hai nhánh cần cùng thay đổi một tài nguyên, TL phải phối hợp để tránh một nhánh làm mất tín hiệu của nhánh kia.

TL cũng cần định kỳ thu hẹp ưu tiên: nếu xác suất cao đã có biện pháp giảm thiểu an toàn, việc điều tra sâu nên được giao cho một phần nhóm, tránh kéo dài sự cố để “tìm đúng lỗi” trước khi bảo vệ người dùng.

### 2.3. So sánh các phương án giảm thiểu

Trong incident, **mitigation** nhằm giảm tác động hiện tại; **permanent fix** nhằm loại bỏ nguyên nhân lâu dài. Chúng có thể trùng nhau nhưng không bắt buộc. TL cần so sánh các lựa chọn theo:

1. **Tác động dự kiến:** giảm bao nhiêu lỗi, khôi phục chức năng nào, còn nhóm người dùng nào bị ảnh hưởng?
2. **Thời gian thực hiện và kiểm chứng:** có thể thử trong bao lâu, cần bao lâu để metric phản ánh?
3. **Blast radius:** chỉ một instance, một availability zone, một vùng hay toàn bộ hệ thống?
4. **Khả năng hoàn tác:** rollback được bằng thao tác rõ ràng hay có bước mất dữ liệu/không thể đảo ngược?
5. **Rủi ro dữ liệu và bảo mật:** giao dịch lặp, mất sự kiện, sai lệch trạng thái, rò rỉ dữ liệu, mất nhật ký kiểm toán?
6. **Điều kiện tiên quyết:** quyền truy cập, sự phụ thuộc giữa dịch vụ, trạng thái migration, phê duyệt change khẩn cấp?
7. **Tín hiệu kiểm chứng:** biểu đồ, log, trace, health check, synthetic transaction hay xác nhận từ người dùng?

| Phương án ví dụ | Lợi ích có thể có | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Tắt **feature flag** cho chức năng mới | Giảm nhanh phạm vi tác động nếu flag được thiết kế đúng. | Flag có ảnh hưởng giao dịch đang dở, dữ liệu đã được ghi hay đường dẫn cũ không? |
| **Rollback** release | Trở lại phiên bản trước đã hoạt động ổn định. | Schema, migration, message format, cache và dữ liệu có tương thích ngược không? |
| Chuyển/giảm **lưu lượng** | Cô lập vùng hoặc phiên bản lỗi. | Vùng dự phòng có đủ năng lực, độ trễ dữ liệu, giới hạn quota và cơ chế session không? |
| **Tăng số replica** | Có thể giảm quá tải ứng dụng. | Nếu nghẽn ở database hoặc API phụ thuộc, tăng replica có thể làm nghẽn nặng hơn. |
| **Restart** thành phần | Có thể giải phóng trạng thái lỗi tạm thời. | Mất bằng chứng điều tra, gây thundering herd, làm mất kết nối hoặc gia tăng tải. |
| **Failover** dữ liệu | Có thể phục hồi khi thành phần chính không sẵn sàng. | RPO/RTO, replication lag, split-brain, tính nhất quán và thẩm quyền phê duyệt. |

Không có “rollback luôn an toàn” hoặc “restart luôn nhanh”. TL phải đánh giá dựa trên kiến trúc và trạng thái thực tế.

## 3. Người thực thi: bảo đảm thay đổi đúng, có kiểm soát và có vết

Người thực thi là người có quyền và kỹ năng thao tác trên hệ thống liên quan: SRE/on-call, kỹ sư ứng dụng, database operator, network operator hoặc người quản trị nền tảng. Trong sự cố, người thực thi không chỉ “chạy lệnh”, mà phải xác nhận đầu vào an toàn, làm đúng phạm vi đã thống nhất, quan sát hậu quả và báo cáo kết quả.

### 3.1. Trước thay đổi: readback kế hoạch

Người thực thi cần biết tối thiểu:

- **Incident và mục tiêu:** thay đổi nhằm giảm tác động nào, mã sự cố và kênh phối hợp là gì?
- **Đích thay đổi:** môi trường, cluster, account, region, namespace, service, version, số lượng instance và phạm vi lưu lượng?
- **Thao tác cụ thể:** runbook nào, phiên bản/cấu hình nguồn và đích, thứ tự từng bước?
- **Quyền và phê duyệt:** ai là người cho phép thao tác, cần approver độc lập không, quyền truy cập còn hợp lệ không?
- **Rủi ro và ranh giới:** thao tác có thể gây mất dữ liệu, xử lý trùng, cache inconsistency hay downtime bổ sung không?
- **Điều kiện dừng:** metric nào xấu đi thì dừng mở rộng hoặc hoàn tác; ai có quyền ra lệnh dừng?
- **Cách xác minh và rollback:** ai đo, đo ở đâu, thời điểm đánh giá lại, làm sao quay về trạng thái trước?

Ví dụ xác nhận lặp lại (*readback*) trước thao tác:

> “Tôi sẽ rollback riêng deployment \`checkout-api\` tại vùng A từ release r42 về r41 theo runbook đã liên kết. Không thay đổi vùng B. Đã xác nhận migration tương thích và phê duyệt từ change approver. Tôi sẽ kiểm tra rollout status, 5xx, p95, giao dịch thử nghiệm, và dừng nếu tỷ lệ lỗi hoặc số giao dịch lỗi tăng thêm. TL xác nhận phạm vi chứ?”

Readback giúp phát hiện nhầm cluster, region, release hoặc mục tiêu. Nó đặc biệt hữu ích khi cuộc gọi nhiều người và các thao tác có tên gần giống nhau.

### 3.2. Trong thay đổi: một owner điều khiển mỗi tài nguyên

Nguyên tắc vận hành:

1. **Ghi trạng thái trước thay đổi:** revision/config hiện tại, metric baseline, link change, thời điểm thao tác.
2. **Xác nhận đúng môi trường:** đặc biệt khi terminal có nhiều context, cluster, account hoặc namespace.
3. **Giới hạn phạm vi:** ưu tiên canary, một vùng hoặc một phân đoạn lưu lượng khi kiến trúc hỗ trợ; không đồng thời thay mọi thành phần.
4. **Thông báo bắt đầu và kết thúc từng bước:** không để các nhóm khác thao tác chồng lên cùng resource.
5. **Đọc kết quả thực:** kiểm tra exit status, trạng thái rollout/health, telemetry và lỗi nghiệp vụ; lệnh chạy xong chưa chắc dịch vụ đã khỏe.
6. **Dừng đúng ngưỡng:** nếu kết quả bất ngờ, phạm vi sai hoặc vượt quyền, dừng thay đổi kế tiếp và báo ngay cho TL/IC.
7. **Lưu vết:** người, thời điểm, bản thay đổi, yêu cầu phê duyệt, kết quả, dashboard và rollback nếu có.

Với thay đổi nguy cơ cao, áp dụng kiểm tra chéo (peer check/two-person verification) nếu quy trình yêu cầu; đặc biệt với quyền xóa, thay đổi dữ liệu, failover hoặc thao tác vượt một vùng.

### 3.3. Sau thay đổi: kiểm chứng độc lập với trạng thái lệnh

Một thông báo kiểu “deploy successful” chỉ chứng minh công cụ đã hoàn thành thao tác được yêu cầu. Nhóm còn phải xác nhận:

- **Hạ tầng:** pod/instance ready, health check, connection, tài nguyên, lỗi restart.
- **Sức khỏe dịch vụ:** error rate, latency (p95/p99), throughput, queue lag, saturation.
- **Hành trình nghiệp vụ:** đăng nhập, thanh toán, đặt hàng, ghi/đọc dữ liệu, khả năng hoàn tất giao dịch mới.
- **Tác động phụ:** backlog tích tụ, giao dịch treo, duplicate, retry storm, dữ liệu chưa đồng bộ, ảnh hưởng vùng khác.
- **Độ bền phục hồi:** các chỉ số ổn định trong khoảng quan sát phù hợp với service và tiêu chí đóng incident.

Người thực thi báo cáo **điều đã làm và quan sát được**; TL diễn giải liệu bằng chứng có đủ để khuyến nghị IC chuyển trạng thái hay chưa.

## 4. Luồng phối hợp từ khuyến nghị đến thay đổi

~~~mermaid
sequenceDiagram
    participant IC as Incident Commander
    participant TL as Technical Lead
    participant AP as Approver (nếu yêu cầu)
    participant OP as Change Executor
    participant MO as Monitoring/Validation
    IC->>TL: Đặt mục tiêu giảm tác động và mốc checkpoint
    TL->>TL: Phân tích triệu chứng, giả thuyết, phương án
    TL->>IC: Khuyến nghị + tác động + rủi ro + thời gian xác minh
    IC->>AP: Điều phối xin phê duyệt theo chính sách
    AP-->>IC: Phê duyệt/từ chối hoặc yêu cầu bổ sung
    IC->>OP: Xác nhận ưu tiên thực hiện và phạm vi đã được duyệt
    TL->>OP: Kế hoạch kỹ thuật, điều kiện dừng, rollback
    OP-->>TL: Readback đích, phiên bản, quyền và điều kiện an toàn
    TL-->>OP: Xác nhận kỹ thuật
    OP->>OP: Thực thi thay đổi có ghi vết
    OP->>MO: Kiểm tra rollout và metric
    MO-->>TL: Kết quả quan sát + rủi ro tồn dư
    TL-->>IC: Khuyến nghị tiếp tục/hoàn tác/theo dõi
    IC->>IC: Cập nhật trạng thái và truyền thông
~~~

Đây là ví dụ cấu trúc trách nhiệm, không phải một chuỗi chờ bắt buộc cho mọi mức SEV. Trong một số tổ chức, TL có thể trực tiếp điều phối thao tác đã được ủy quyền và IC chỉ nắm quyết định lớn. Ngược lại, thay đổi rủi ro cao có thể phải xin cấp chấp thuận chuyên trách. Điều cốt lõi là **không bỏ qua quyền hạn và không để người thực thi phải đoán ý định**.

### Mẫu quyết định thay đổi (ghi trong incident record)

~~~yaml
incident: INC-042
observed_impact: "Checkout 5xx 18%, p95 4.2s tại region-a"
hypothesis: "Sự cố có tương quan với release r42; chưa kết luận root cause"
goal: "Giảm lỗi checkout và xác nhận giao dịch hoạt động"
proposal: "Rollback checkout-api region-a từ r42 về r41"
technical_lead: "TL phụ trách ứng dụng"
executor: "On-call có quyền triển khai region-a"
approval: "Change approver theo quy trình khẩn cấp"
preconditions:
  - "Xác nhận region, namespace, revision r42/r41"
  - "Xác minh schema và dữ liệu tương thích với r41"
  - "Đã ghi baseline và chuẩn bị rollback của thao tác"
guardrails:
  - "Không chạm vào region-b"
  - "Dừng mở rộng nếu lỗi/tác động tăng"
  - "Không thực hiện migration dữ liệu trong bước này"
success_criteria:
  - "5xx và p95 trở lại ngưỡng vận hành đã thống nhất"
  - "Giao dịch thử nghiệm mới hoàn tất đúng"
verification_time: "14:25"
fallback: "Dừng thay đổi, báo IC/TL và đánh giá phương án khác"
evidence: "Liên kết dashboard, change ticket, timeline"
~~~

Đây là **mẫu ghi chép minh họa**, không phải cấu hình triển khai dùng trực tiếp. Không nên lưu mật khẩu, access token, dữ liệu khách hàng hay chuỗi kết nối bí mật trong incident record.

## 5. Quy trình thay đổi an toàn trong ứng cứu

Có thể diễn đạt quy trình bằng chuỗi: **quan sát → lựa chọn → kiểm tra trước → phê duyệt → thực hiện → xác minh → tiếp tục, hoàn tác hoặc chuyển hướng**.

~~~mermaid
flowchart TD
    A["TL đề xuất thay đổi và bằng chứng"] --> B{"Đủ phạm vi, quyền, rủi ro và phương án kiểm chứng?"}
    B -- "Chưa" --> C["Bổ sung dữ kiện hoặc chuyển cấp"]
    C --> B
    B -- "Đủ" --> D{"Phê duyệt theo chính sách đã có?"}
    D -- "Chưa" --> E["Chờ/phối hợp approver hoặc chọn phương án trong quyền"]
    E --> D
    D -- "Có" --> F["Executor readback, ghi baseline, kiểm tra đích"]
    F --> G["Thao tác theo phạm vi giới hạn"]
    G --> H{"Kết quả đúng và guardrail vẫn đạt?"}
    H -- "Không" --> I["Dừng/hoàn tác theo runbook, báo TL và IC"]
    I --> A
    H -- "Có" --> J["Xác minh metric và luồng nghiệp vụ"]
    J --> K{"Đủ tiêu chí khôi phục?"}
    K -- "Chưa" --> A
    K -- "Rồi" --> L["TL báo bằng chứng, IC tổ chức giai đoạn theo dõi"]
~~~

### 5.1. Kiểm tra trước thay đổi (*preflight*)

Một preflight tốt phải đủ cụ thể để người thực thi có thể đọc lại trong 30–60 giây:

| Kiểm tra | Câu hỏi cần xác nhận |
| --- | --- |
| **Target** | Đúng production account, cluster, region, namespace, service, resource, version? |
| **Change scope** | Thay đổi những gì? Những thành phần nào tuyệt đối không chạm đến? |
| **Concurrent changes** | Có ai khác đang sửa cùng hệ thống hoặc đang rollout không? Có freeze hoặc lock theo quy trình chưa? |
| **Compatibility** | Version cũ có tương thích schema, protocol, message và dữ liệu đang phát sinh không? |
| **Authority** | Operator có quyền? Approver, ticket, emergency change record đã đủ chưa? |
| **Risk/abort** | Nguy cơ và ngưỡng dừng là gì? Nếu thao tác bị gián đoạn giữa chừng thì xử lý ra sao? |
| **Fallback** | Có bản cấu hình trước, đường rollback và khả năng khôi phục dữ liệu cần thiết không? |
| **Evidence** | Dashboard, alert, synthetic check nào sẽ chứng minh kết quả? Ai quan sát? |

Nếu không rõ preflight với thao tác có khả năng gây mất dữ liệu, đổi định tuyến toàn hệ thống hoặc cắt nguồn dữ liệu, **không thể lấy lý do “đang khẩn cấp” để tự bỏ qua bước đánh giá rủi ro**. TL cần tìm chuyên gia và người phê duyệt có thẩm quyền để quyết định hành động an toàn.

### 5.2. Thực thi thay đổi theo lô nhỏ

Nếu hệ thống hỗ trợ, hãy chọn mức thay đổi nhỏ nhất có thể tạo ra tín hiệu kiểm chứng. Ví dụ khôi phục cấu hình cho một nhóm instance trước khi thay toàn bộ cluster, hoặc chuyển một phần lưu lượng trước khi chuyển cả vùng. Việc chia nhỏ có thể không phù hợp với mọi sự cố: failover cần tính nhất quán hoặc sự cố liên quan dữ liệu có thể đòi hỏi quy trình nguyên tử riêng. TL quyết định thiết kế kỹ thuật; Operator tuân thủ phạm vi đã thống nhất.

Để tránh hai người sửa cùng một đối tượng:

- Chỉ định **một operator chính cho mỗi tài nguyên đang đổi**; operator khác có thể hỗ trợ quan sát hoặc chuẩn bị.
- Ghi rõ khi bắt đầu, kết thúc và khi thao tác thất bại.
- Không tự mở rộng sang resource khác chỉ vì thấy cùng lỗi.
- Không “thử lệnh thứ hai” nếu lệnh thứ nhất có thể vẫn đang xử lý bất đồng bộ; phải kiểm tra trạng thái trước.
- Không chạy lặp thao tác khi chưa biết nó có tính **idempotent** (thực hiện lặp không gây tác dụng phụ) hay không.

### 5.3. Tiêu chí dừng/hoàn tác

Điều kiện dừng nên định nghĩa **trước khi thao tác**, ví dụ:

- Lỗi hoặc độ trễ tăng vượt ngưỡng đã thống nhất sau từng bước.
- Xuất hiện lỗi ghi dữ liệu, nhân đôi giao dịch, replication lag hoặc tín hiệu mất tính nhất quán.
- Kết quả khác hẳn dự kiến, thao tác tác động sai vùng hoặc quyền/phê duyệt không còn hợp lệ.
- Công cụ báo lỗi giữa chừng, trạng thái cuối không xác định hoặc mất khả năng quan sát.

Lúc đó, người thực thi phải **ngừng mở rộng thay đổi**, báo cho TL/IC và thực hiện bước dừng/hoàn tác đã được cho phép. Trong tình huống rollback cũng có thể nguy hiểm, phải chuyển cấp để chọn hướng an toàn; “thấy lỗi thì rollback ngay” không phải nguyên tắc phổ quát.

## 6. Đặc biệt thận trọng với thay đổi dữ liệu, failover và bảo mật

Không phải mọi thao tác ứng cứu đều có mức rủi ro như nhau. TL và người thực thi cần nhận biết các trường hợp đòi hỏi kiểm soát đặc biệt:

**Database và migration.** Rollback ứng dụng chưa chắc rollback được schema; cấu trúc dữ liệu do version mới ghi có thể không đọc được bởi version cũ. Xóa dữ liệu, sửa trực tiếp bảng production hoặc replay sự kiện có thể tạo sai lệch nghiệp vụ. Cần DBA/data owner, bản sao lưu hoặc kế hoạch recovery đã được kiểm chứng, và quy trình phê duyệt tương ứng. Mục tiêu khôi phục nhanh không được tự động cho phép chấp nhận mất dữ liệu.

**Failover và chuyển lưu lượng.** Phải biết nguồn dữ liệu nào là authoritative, replication lag, RPO/RTO, read/write routing và nguy cơ split-brain. Chuyển sang vùng dự phòng khi chưa bảo đảm tính nhất quán có thể làm tình trạng nặng hơn. Những thuật ngữ và ngưỡng này phải có giá trị đã được đội xác lập.

**Hàng đợi và retry.** Khi dịch vụ hồi phục, backlog dồn lại có thể gây quá tải thứ cấp. Reprocess message cần tính đến at-least-once delivery, deduplication, idempotency key và khả năng tạo giao dịch trùng.

**Bảo mật và quyền truy cập.** Nếu phát hiện dấu hiệu bị xâm nhập hoặc rò rỉ dữ liệu, TL cần phối hợp đầu mối Security Incident Response. Operator sử dụng cơ chế truy cập khẩn cấp có ghi vết nếu được cấp; không chia sẻ tài khoản, bỏ audit log hoặc đưa secret vào kênh chat. Không xóa bằng chứng điều tra nếu chưa được đầu mối phù hợp đánh giá.

**Giao tiếp với nhà cung cấp.** Một sự cố ở hệ thống bên ngoài có thể cần escalation với vendor. TL xác nhận dữ kiện và giới hạn phụ thuộc; IC điều phối quyền ưu tiên, liên hệ và cập nhật stakeholder. Không hứa thời gian khôi phục dựa trên suy đoán.

## 7. Hợp tác và cập nhật trong kênh chỉ huy

TL nên cập nhật cho IC theo nhịp đã thống nhất, ngắn nhưng đủ để ra quyết định. Một khuôn mẫu hữu ích:

~~~text
TÁC ĐỘNG: 18% checkout trả 5xx ở region-a, các vùng khác ổn định.
QUAN SÁT: lỗi xuất hiện cùng thời điểm release r42, trace chỉ timeout DB.
GIẢ THUYẾT: cấu hình connection pool mới có thể gây bão kết nối; chưa xác minh.
LỰA CHỌN: rollback r42 -> r41 tại region-a, dự kiến thấy tín hiệu sau rollout.
RỦI RO: cần xác nhận r41 tương thích dữ liệu/schema.
QUYỀN/PHÊ DUYỆT: change approver [vai trò] cần xác nhận trước thực thi.
OWNER: TL kiểm chứng tương thích; Operator thực thi và báo rollout;
       người theo dõi metric kiểm tra 5xx/p95 và giao dịch thực.
CHECKPOINT: 14:25.
YÊU CẦU IC: xác nhận ưu tiên rollback và phối hợp approver.
~~~

Các vai trò phản hồi theo **closed-loop communication**: người phát chỉ thị nêu phạm vi và mục tiêu; người nhận **nhắc lại** (readback); người giao việc **xác nhận**; sau đó người thực hiện thông báo kết quả thực tế. Phương pháp này giảm nhầm lẫn khi nhiều người nói cùng lúc.

### Ví dụ hội thoại

~~~text
IC: Ưu tiên giảm lỗi thanh toán. TL, phương án ít rủi ro nhất hiện là gì?
TL: Dữ liệu cho thấy region-a sau release r42 lỗi cao. Tôi đề xuất rollback
    đúng region-a, trước tiên xác nhận tương thích schema và approval.
IC: Đồng ý ưu tiên đánh giá phương án đó. Ai là người thực thi?
Operator: Tôi có quyền triển khai region-a. Tôi sẽ kiểm tra revision hiện tại,
          approval và runbook; chỉ thao tác sau khi TL xác nhận preflight.
TL: Đúng, không đổi region-b. Metric cần theo dõi là 5xx, p95,
    đơn hàng hoàn tất và sai lệch giao dịch.
Operator: Đã rõ, tôi sẽ công bố thời điểm bắt đầu và kết quả sau từng bước.
IC: Communications cập nhật mức ảnh hưởng hiện tại, chưa nêu nguyên nhân gốc.
~~~

Nếu operator phát hiện phạm vi sai hoặc plan không khả thi, họ cần **nói rõ blocker**, không im lặng thực hiện một thao tác khác. TL có trách nhiệm điều chỉnh phương án và thông báo IC nếu điều đó thay đổi ưu tiên hoặc thời gian khôi phục.

## 8. Tình huống minh họa: rollback có kiểm soát cho checkout API

*Tình huống giả định nhằm luyện vai trò; số liệu, nhân sự, thời gian và tiêu chí chỉ mang tính minh họa, không thay thế ngưỡng thực tế.*

### Bối cảnh

Lúc **14:06**, tỷ lệ HTTP 5xx tại endpoint checkout của vùng A tăng từ **0,3% lên 18%**; p95 latency tăng từ **450 ms lên 4,2 giây**. Một bản release \`r42\` có thay đổi connection pool vừa triển khai lúc 14:03. Vùng B và các API đọc chưa thấy lỗi tương tự. Hệ thống xử lý thanh toán có yêu cầu tránh giao dịch lặp.

IC đã tuyên bố sự cố, thiết lập kênh ứng cứu, chọn mục tiêu *khôi phục khả năng checkout của vùng A* và chỉ định TL, Operator, người theo dõi metric, Communications/Scribe.

| Mốc | TL quyết định/đánh giá | Operator thực hiện/ghi nhận | Ý nghĩa |
| --- | --- | --- | --- |
| **14:09** | Thu thập dashboard theo phiên bản, vùng, trace timeout; giao một nhánh xem dependency DB. | Chỉ kiểm tra read-only: revision, số replica, rollout status, recent changes. | Tách dữ kiện khỏi giả thuyết. |
| **14:12** | Đề xuất rollback riêng vùng A về r41; yêu cầu kiểm chứng khả năng tương thích schema và giao dịch. | Kiểm tra runbook, quyền, namespace, phiên bản đích, cách quan sát và kế hoạch dừng. | Có phạm vi và điều kiện an toàn. |
| **14:15** | Tổng hợp rủi ro cho IC, làm rõ điều gì vẫn chưa biết; approver phê duyệt theo quy trình. | Readback kế hoạch, chờ phê duyệt được ghi nhận; ghi baseline metric. | Phân biệt quyết định kỹ thuật, quyền phê duyệt, thao tác. |
| **14:17** | Xác nhận điều kiện bắt đầu, giao theo dõi 5xx/p95 và success rate. | Thực hiện rollback đúng vùng A, ghi thời gian, change ticket và trạng thái rollout. | Một owner thay đổi, có timeline. |
| **14:23** | So sánh trước/sau: 5xx còn 0,8%, p95 600 ms; yêu cầu kiểm tra giao dịch thực. | Báo rollout hoàn tất, cung cấp link log/metric, không tự tuyên bố incident resolved. | Command success khác với service recovery. |
| **14:30** | Nhận kết quả giao dịch thử nghiệm thành công và không phát hiện duplicate trong phạm vi kiểm tra; đề xuất theo dõi thêm. | Giữ trạng thái ổn định, hỗ trợ kiểm tra backlog/queue và vùng B. | Cần quan sát tác động phụ. |
| **14:42** | Xác nhận tín hiệu phục hồi ổn định theo tiêu chí đã thỏa thuận; báo IC có thể chuyển resolved khi đủ điều kiện. | Lưu bằng chứng change, phiên bản hiện tại, vấn đề còn lại và handoff. | IC đóng incident dựa trên bằng chứng tổng hợp. |

Sau khi phục hồi, nhóm **chưa được kết luận chắc chắn** connection pool là root cause chỉ vì rollback có ích. Postmortem cần kiểm tra diff của r42, saturation ở DB, cơ chế retry, trace và thử nghiệm có kiểm soát.

### Nếu phương án không có hiệu quả

Giả sử 14:23 tỷ lệ lỗi **vẫn 18%** hoặc xấu hơn:

1. Operator báo nguyên văn kết quả, xác nhận vùng/phiên bản và không triển khai tiếp sang vùng khác.
2. TL kiểm tra rollback có thực sự đưa toàn bộ phiên bản mục tiêu về r41 chưa và có tác dụng trễ do connection draining/cache không.
3. TL đánh giá lại giả thuyết, chuyển nhánh ưu tiên sang DB, payment provider hoặc traffic bất thường; tránh lặp cùng thao tác không có cơ sở.
4. IC điều phối người và deadline mới, thông báo stakeholder đúng nhịp; các thao tác khác cần phạm vi và phê duyệt mới nếu kế hoạch thay đổi đáng kể.

Một thay đổi thất bại vẫn cung cấp thông tin có ích nếu được thực thi có giới hạn và quan sát đầy đủ. Nó không phải lý do để đổ lỗi cho operator.

## 9. Ma trận tình huống và quyết định trách nhiệm

Các trường hợp sau giúp phân biệt ai nên làm gì. Chúng là quy tắc tham khảo; chính sách chính thức của tổ chức có ưu tiên cao hơn.

| Tình huống | TL | Operator | IC / approver |
| --- | --- | --- | --- |
| Alert tăng nhưng chưa rõ phạm vi | Xác định dấu hiệu cần điều tra, chỉ số và độ tin cậy. | Lấy dữ liệu read-only, xác nhận trạng thái hiện tại. | IC phân cấp tác động và triệu tập người cần thiết. |
| Hai giả thuyết cạnh tranh | Chia nhánh, đặt phép kiểm tra có thể phân biệt giả thuyết. | Thu thập bằng chứng theo yêu cầu, tránh thay đổi không phối hợp. | IC quyết định nhịp, ưu tiên và escalations. |
| Rollback được đề xuất | Xác minh tương thích và tác động dự kiến, tiêu chí thành công. | Preflight, readback, thao tác đúng đích, theo dõi. | IC điều phối ưu tiên; approver cho phép nếu cần. |
| Operator thấy nhầm production target | Đánh giá lại hướng thay đổi và phạm vi. | **Dừng trước khi chạy**, thông báo sai lệch. | IC cập nhật kế hoạch nếu ảnh hưởng thời gian. |
| Metric xấu hơn sau change | Phân tích, khuyến nghị dừng/hoàn tác/chuyển hướng. | Dừng mở rộng, thực hiện fallback đã được phê duyệt nếu an toàn. | IC quyết định điều phối, chuyển cấp khi cần. |
| Cần sửa trực tiếp dữ liệu production | Mời DBA/data owner; đánh giá mất dữ liệu, khả năng khôi phục. | Không tự chạy script chưa được duyệt; ghi tính chính xác và vết thao tác. | Người có thẩm quyền chấp nhận rủi ro/phê duyệt; IC phối hợp. |
| Dịch vụ có vẻ phục hồi | Xác nhận bằng kỹ thuật và nghiệp vụ, rà soát tác động tồn dư. | Cung cấp trạng thái cuối, bằng chứng và các thay đổi cần dọn dẹp. | IC xác nhận trạng thái ứng cứu và truyền thông. |

## 10. Bàn giao ca và bảo toàn ngữ cảnh kỹ thuật

Khi TL hoặc Operator thay ca, **bàn giao phải nói rõ cả trạng thái thao tác đang diễn ra**, tránh trường hợp người mới “chạy lại cho chắc” một hành động chưa biết đã hoàn tất hay chưa.

**TL bàn giao:** triệu chứng đã xác minh, tác động, giả thuyết và bằng chứng ủng hộ/bác bỏ, nhánh điều tra, mục tiêu ưu tiên, quyết định pending, rủi ro tồn dư, metric/tiêu chí khôi phục và mốc cập nhật kế tiếp.

**Operator bàn giao:** môi trường/đích, revision và cấu hình trước/sau, thao tác đã phát lệnh, tiến độ bất đồng bộ, kết quả, approval, lock/change freeze, fallback sẵn có, vấn đề chưa xác định và người đang theo dõi.

Mẫu ngắn dùng trong kênh:

~~~text
INCIDENT: [ID] | SEV hiện tại: [...] | IC: [...]
TL cũ -> TL mới: [...]
Operator cũ -> Operator mới: [...]
TÁC ĐỘNG HIỆN TẠI: [...]
ĐÃ XÁC MINH / GIẢ THUYẾT: [...]
THAY ĐỔI ĐÃ THỰC THI: [target, version, time, ticket, result]
THAO TÁC ĐANG CHẠY: [ai điều khiển, trạng thái, chờ gì]
PHÊ DUYỆT CÒN HIỆU LỰC: [...]
GUARDRAILS / RỦI RO / FALLBACK: [...]
CHỈ SỐ XÁC NHẬN / CHECKPOINT KẾ TIẾP: [...]
LIÊN KẾT DASHBOARD, LOG VÀ TIMELINE: [...]
XÁC NHẬN: "Tôi nhận vai TL/Operator từ [thời gian]".
~~~

IC cần biết rõ ai đã nhận vai, ai còn nắm thao tác và khi nào các đường điều phối được nối lại. Không bàn giao quyền thao tác production bằng cách gửi token hoặc dùng chung tài khoản.

## 11. Sau sự cố: dữ liệu kỹ thuật cho postmortem không đổ lỗi

Khi dịch vụ đã ổn định, TL và Operator cung cấp bằng chứng để nhóm tìm **điều kiện hệ thống** dẫn đến sự cố và cơ hội phòng ngừa, không tìm cá nhân để quy trách nhiệm:

- **Timeline có timestamp:** thời gian phát hiện, giả thuyết, thay đổi, phê duyệt, tác động, thời điểm metric đổi và lúc xác nhận phục hồi.
- **Bằng chứng:** dashboard, trace/log được bảo vệ dữ liệu nhạy cảm, revision, diff cấu hình, event liên quan và kết quả giao dịch thử nghiệm.
- **Những quyết định dưới bất định:** vì sao chọn rollback/flag/failover; dữ liệu nào có, dữ liệu nào thiếu; điều kiện nào buộc nhóm chuyển hướng.
- **Rào cản ứng cứu:** permission thiếu, runbook lỗi thời, deployment chưa có safe rollback, dashboard mù, thiếu test giao dịch, tài nguyên phụ thuộc không có người trực.
- **Hành động cải tiến có thể kiểm chứng:** bổ sung guardrails, canary, circuit breaker, auto-detection, script kiểm tra target, đường phê duyệt khẩn cấp, game day/drill và cập nhật runbook.

Ví dụ thay câu “Operator rollback chậm” bằng câu hỏi “Quy trình khẩn cấp yêu cầu những xác nhận nào và tại sao chúng mất 10 phút; có thể chuẩn bị preflight trước và tự động hóa kiểm tra target không?”. Cách mô tả này tạo tiền đề cải thiện hệ thống và giảm thời gian phục hồi lần sau.

## 12. Các lỗi vận hành phổ biến

| Lỗi thường gặp | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| TL vừa debug mọi thành phần, vừa tự điều phối tất cả người thực thi | Bỏ sót bất đồng, tăng tắc nghẽn và thiếu bằng chứng tổng hợp. | Chia nhánh điều tra, có owner và checkpoint; TL tập trung tổng hợp. |
| Operator chạy lệnh theo một câu “rollback đi” | Không rõ đích, version, approval, guardrail và rollback plan. | Readback một kế hoạch thay đổi cụ thể trước thao tác. |
| Nhiều người đồng thời sửa cùng resource | Tín hiệu quan sát nhiễu, thay đổi xung đột, khó hoàn tác. | Một operator điều khiển mỗi resource; công khai thao tác trên kênh. |
| Thấy release mới nên khẳng định ngay root cause | Anchoring bias, bỏ qua phụ thuộc hoặc lỗi đồng thời. | Ghi rõ giả thuyết và bằng chứng loại trừ; cập nhật khi giả thuyết sai. |
| Tăng replica khi nút cổ chai ở DB | Có thể tăng kết nối, làm tình trạng phụ thuộc tệ hơn. | Kiểm tra saturation và giới hạn phụ thuộc trước khi scale. |
| Rollback khi schema không tương thích | Dịch vụ cũ không đọc/ghi đúng dữ liệu mới. | TL/DBA xác nhận tương thích và cách khôi phục trước khi thao tác. |
| Chạy lại lệnh có thể không idempotent | Tạo đơn/giao dịch lặp hoặc làm lệch cấu hình. | Xác nhận trạng thái thực và đặc tính idempotency trước khi retry. |
| Kết luận “đã xong” từ exit code 0 | Bỏ sót tác động người dùng, queue và lỗi nền. | Xác minh metric và luồng nghiệp vụ trong khoảng theo dõi. |
| Thiếu timeline và approval | Không tái dựng được quá trình, khó học từ sự cố. | Ghi incident ID, owner, change, approver, timestamp, bằng chứng. |
| Cố tiếp tục khi phát hiện nhầm cluster hoặc mất quyền | Mở rộng tác động và vi phạm ranh giới kiểm soát. | Dừng thao tác, báo rõ blocker và chuyển cấp. |

## 13. Checklist thực hành

### Dành cho Technical Lead

- [ ] Tôi đã phân biệt **quan sát**, **giả thuyết** và **kết luận được kiểm chứng**.
- [ ] Tôi biết tác động người dùng, phạm vi hệ thống và mục tiêu khôi phục trước mắt.
- [ ] Mỗi nhánh điều tra hoặc phương án có owner và thời gian checkpoint.
- [ ] Tôi đã so sánh lợi ích, blast radius, khả năng hoàn tác, tính nhất quán dữ liệu và rủi ro bảo mật.
- [ ] Kế hoạch thay đổi có đích, version, preconditions, guardrails, fallback và tín hiệu thành công.
- [ ] Tôi đã chỉ ra approval cần thiết và hỗ trợ IC chuyển cấp nếu vượt phạm vi.
- [ ] Người thực thi đã readback đúng kế hoạch và có nguồn quan sát riêng.
- [ ] Tôi đã đánh giá kết quả bằng metric và kiểm thử nghiệp vụ, kể cả tác động phụ.
- [ ] Tôi đã cung cấp cho IC khuyến nghị có mức chắc chắn và mốc cập nhật.
- [ ] Tôi đã lưu chứng cứ và bàn giao các việc chưa giải quyết.

### Dành cho Change Executor / Operator

- [ ] Tôi biết chính xác incident ID, môi trường, account, region, namespace, resource, version.
- [ ] Tôi đã kiểm tra quyền và phê duyệt cần thiết, không dùng chung credential.
- [ ] Tôi đã xem runbook, điều kiện tương thích, thứ tự thao tác, rollback/abort plan.
- [ ] Tôi đã thông báo và readback phạm vi trước khi chạy.
- [ ] Tôi biết ai đang thao tác cùng hệ thống để tránh thay đổi chồng chéo.
- [ ] Tôi đã ghi trạng thái trước, thời điểm bắt đầu, kết quả từng bước và link change.
- [ ] Tôi quan sát metric/health và dừng khi guardrail bị vi phạm.
- [ ] Tôi không tự mở rộng phạm vi hoặc lặp một lệnh khi chưa biết tác dụng phụ.
- [ ] Tôi đã báo TL/IC các kết quả thực tế, bất thường và rủi ro còn lại.
- [ ] Tôi đã chuẩn bị đủ trạng thái và chứng cứ cho bàn giao.

## 14. Bài tập tự kiểm tra trong buổi diễn tập

**Bài tập A — Ai quyết định?** Checkout lỗi sau release, IC yêu cầu khôi phục nhanh, TL cho rằng cần rollback, operator phát hiện release cũ không tương thích migration vừa áp dụng. Operator có nên rollback ngay không?

*Gợi ý đáp án:* Không. Operator báo blocker và dừng; TL cùng chủ dữ liệu đánh giá rủi ro và phương án khác, IC điều phối mức ưu tiên và người phê duyệt. Khẩn cấp không làm mất yêu cầu an toàn dữ liệu.

**Bài tập B — Hết lỗi nhưng chưa khôi phục?** Rollback thành công, 5xx về 0,2%, nhưng hàng đợi xử lý đơn tăng liên tục. TL nên báo gì?

*Gợi ý đáp án:* Dịch vụ có tín hiệu cải thiện nhưng chưa đủ bằng chứng phục hồi nghiệp vụ. Cần kiểm tra queue lag, đơn chưa xử lý, tỷ lệ thành công, duplicate và khoảng ổn định; thông báo IC giữ trạng thái phù hợp đến khi thỏa tiêu chí.

**Bài tập C — Hai operator cùng thao tác.** Một người đang chạy failover, người khác định restart kết nối để “tăng tốc”. Phải làm gì?

*Gợi ý đáp án:* Làm rõ owner duy nhất, dừng thao tác thứ hai cho đến khi biết trạng thái failover và nguy cơ ảnh hưởng tính nhất quán. TL điều phối kỹ thuật, IC cập nhật ưu tiên và escalations.

Sau diễn tập, nhóm nên ghi lại thời gian readback, xác nhận phê duyệt, phát hiện sai target, độ trễ telemetry và khả năng bàn giao; dùng các phát hiện này để cập nhật runbook và công cụ an toàn.

## Ghi nhớ

**TL biến dữ liệu và giả thuyết thành một phương án kỹ thuật có thể kiểm chứng. Người thực thi biến phương án đã được phép thành thao tác đúng, có giới hạn và có bằng chứng. IC giữ nhịp điều phối và quyết định ưu tiên ứng cứu.** Tách rõ ba trách nhiệm này giúp nhóm khôi phục nhanh hơn trong phạm vi kiểm soát được, giảm rủi ro của thay đổi khẩn cấp và để lại timeline đáng tin cậy cho postmortem không đổ lỗi.
