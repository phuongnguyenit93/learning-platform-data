# Chi phí tạm tăng khi thay thế hoặc duy trì hai thế hệ tài nguyên

Một thay đổi Infrastructure as Code (IaC) có thể cần tạo tài nguyên mới trước khi xóa tài nguyên cũ. Cách làm này giúp giảm downtime, cho phép kiểm thử đích mới và tạo khoảng thời gian để chuyển traffic hoặc dữ liệu. Tuy nhiên, trong thời gian hai thế hệ cùng tồn tại, tổ chức có thể phải trả tiền cho cả hai: máy chủ cũ và mới, database nguồn và đích, hai bộ load balancer, dung lượng lưu trữ nhân đôi, bản sao dữ liệu, snapshot, địa chỉ IP và lưu lượng truyền giữa các vùng.

Chi phí overlap (chi phí chồng lấn) là khoản chi phát sinh trong khoảng chuyển tiếp khi tài nguyên cũ chưa được dừng hoặc xóa nhưng tài nguyên thay thế đã bắt đầu tính phí. Đây thường là chi phí có chủ đích để giảm rủi ro vận hành. Mục tiêu quản lý không phải loại bỏ mọi thời gian chồng lấn, mà là dự báo đúng, giới hạn thời gian/phạm vi, theo dõi mức sử dụng và chỉ cleanup khi các tiêu chí an toàn đã đạt.

## 1. Vì sao thay thế tài nguyên làm chi phí tạm tăng?

Khi thay đổi một resource, provider có thể cập nhật tại chỗ hoặc yêu cầu tạo resource mới. Nếu cần duy trì dịch vụ liên tục, nhóm thường phải giữ resource cũ trong lúc tạo và xác minh resource mới.

Các tình huống phổ biến:

- **Create-before-destroy:** tạo instance hoặc database mới trước khi xóa bản cũ.
- **Blue-green deployment:** duy trì môi trường blue đang phục vụ và môi trường green mới để kiểm tra, sau đó chuyển traffic.
- **Rolling replacement:** thay từng nhóm máy, trong một khoảng thời gian có cả node cũ và node mới.
- **Database migration:** chạy database đích song song với nguồn trong thời gian đồng bộ và kiểm tra dữ liệu.
- **Storage migration:** tạo volume/bucket mới, sao chép dữ liệu và giữ bản cũ cho đến khi xác minh.
- **Disaster recovery test:** dựng môi trường dự phòng để diễn tập nhưng chưa thể xóa ngay sau khi kiểm tra.

Ví dụ, một dịch vụ đang chạy 4 instance. Nhóm triển khai 4 instance mới, kiểm tra health, chuyển traffic rồi mới xóa 4 instance cũ. Nếu hai nhóm chạy đồng thời trong 45 phút, chi phí compute trong khoảng đó gần như gấp đôi phần compute của dịch vụ, chưa kể load balancer, disk, log và network.

## 2. Những thành phần có thể bị tính phí đồng thời

Không chỉ compute tạo ra overlap. Cần kiểm tra toàn bộ tài nguyên liên quan đến vòng đời cũ và mới.

| Thành phần | Chi phí có thể chồng lấn | Điểm cần kiểm tra |
|---|---|---|
| Compute | VM, instance, node, container capacity hoặc managed node | Số lượng, loại máy, thời gian chạy, license và phí nền tảng |
| Database | Instance, read replica, cluster, provisioned IOPS | Engine/edition, storage, backup, replica và thời gian đồng bộ |
| Storage | Volume, bucket, file system, snapshot và bản sao | Dung lượng cũ/mới, versioning, retention và phí request |
| Load balancing | Load balancer, listener, target group, gateway | Giờ hoạt động, capacity unit, số rule và dữ liệu xử lý |
| Network | NAT gateway, public IP, cross-zone/cross-region transfer | Byte truyền, số giờ gateway/IP và đường copy dữ liệu |
| Observability | Log group, metric, trace, dashboard và alert | Ingestion, retention, truy vấn và dữ liệu trùng lặp |
| Backup/DR | Snapshot, vault, replica và bản backup bổ sung | Dung lượng lưu, copy giữa vùng, retrieval và retention |
| Security/key services | KMS key, secret, certificate hoặc license | Request, key usage, số lượng và thời gian tồn tại |
| SaaS/third-party | License theo node, agent, endpoint hoặc seat | Cơ chế tính phí theo số lượng đồng thời hoặc kỳ thanh toán |

Một số dịch vụ tính phí theo giờ, giây, dung lượng, request hoặc dữ liệu truyền. Vì vậy, chỉ so sánh số lượng instance có thể bỏ sót khoản tăng đáng kể từ storage, replication, log ingestion hoặc network egress.

## 3. Phân biệt chi phí nền, chi phí overlap và chi phí cleanup

Để lập ngân sách, tách tổng chi phí thay đổi thành ba phần:

1. **Chi phí nền:** tài nguyên đang phục vụ trước thay đổi và sẽ tiếp tục tồn tại sau khi migration hoàn tất.
2. **Chi phí overlap:** tài nguyên cũ và mới cùng tồn tại trong khoảng chuyển tiếp.
3. **Chi phí cleanup/retention:** snapshot cuối, backup giữ lại, log bổ sung, phí xóa/khôi phục hoặc thời gian duy trì bản cũ theo chính sách.

Ví dụ, trước migration có 4 VM và một volume 500 GB. Trong giai đoạn chuyển đổi, nhóm tạo thêm 4 VM và một volume 500 GB mới, đồng bộ dữ liệu trong 2 giờ rồi giữ volume cũ thêm 24 giờ để có thể rollback. Phần chi phí tăng không chỉ là 4 VM mới trong 2 giờ; volume cũ vẫn được tính phí trong 24 giờ và volume mới bắt đầu tính phí từ lúc tạo.

Một mô hình tính gần đúng cho phần overlap:

\[
C_{overlap} = C_{compute} + C_{database} + C_{storage} + C_{network} + C_{observability} + C_{other}
\]

Trong đó, mỗi thành phần cần tính theo đơn giá và thời gian tồn tại thực tế. Với tài nguyên tính phí theo giờ:

\[
C_i \approx Quantity_i \times Rate_i \times Duration_i
\]

Với storage tính theo GB-tháng, cần quy đổi thời gian sử dụng sang phần của tháng theo quy tắc billing của nhà cung cấp. Với dữ liệu truyền, cần ước lượng dung lượng sao chép và tuyến mạng vì phí cross-region hoặc egress có thể khác phí truyền nội vùng.

Đây là mô hình ước lượng, không phải hóa đơn chính xác. Cần dùng pricing calculator, bảng giá và billing export của nền tảng để tính theo đơn vị, vùng và mô hình mua thực tế.

## 4. Ví dụ ước lượng chi phí cho blue-green deployment

Giả sử một dịch vụ có 4 instance giống nhau, mỗi instance có đơn giá giả định 0,10 USD/giờ. Trong migration, nhóm tạo 4 instance mới và duy trì cả hai thế hệ trong 3 giờ. Load balancer và storage chưa tính trong ví dụ.

Chi phí compute bổ sung ước tính:

\[
4 \times 0.10 \times 3 = 1.20\ USD
\]

Nếu nhóm duy trì bản cũ thêm 12 giờ sau cutover để có thời gian rollback, chi phí của thế hệ cũ trong thời gian đó là:

\[
4 \times 0.10 \times 12 = 4.80\ USD
\]

Tổng chi phí compute chồng lấn theo ví dụ là 6,00 USD. Chi phí này cần được cộng với disk, load balancer, log, network transfer, database và các thành phần khác. Đơn giá trên chỉ là số giả định để minh họa phép tính; không dùng làm giá thị trường hoặc dự toán cho một cloud cụ thể.

| Khoản | Số lượng | Đơn giá giả định | Thời gian | Chi phí |
|---|---:|---:|---:|---:|
| Thế hệ mới trong cutover | 4 instance | 0,10 USD/giờ | 3 giờ | 1,20 USD |
| Thế hệ cũ giữ để rollback | 4 instance | 0,10 USD/giờ | 12 giờ | 4,80 USD |
| **Tổng compute overlap** | | | | **6,00 USD** |

Khi lập kế hoạch thực tế, nên tạo một bảng theo từng resource group với thời điểm tạo, thời điểm chuyển traffic, thời điểm được phép xóa và thời điểm hết retention. Nhờ vậy, nhóm nhìn thấy chi phí overlap tối đa nếu migration kéo dài hoặc phải rollback.

## 5. Tác động của chiến lược thay thế đến chi phí

Các chiến lược deployment tạo ra hình dạng chi phí khác nhau:

| Chiến lược | Cách sử dụng tài nguyên | Đặc điểm chi phí |
|---|---|---|
| In-place update | Tái sử dụng resource hiện có | Ít overlap hơn, nhưng có thể cần downtime và rủi ro rollback cao hơn |
| Rolling replacement | Thay từng nhóm node | Overlap theo từng batch; mức tăng phụ thuộc batch size và capacity dự phòng |
| Blue-green | Duy trì gần như toàn bộ môi trường cũ và mới | Overlap lớn nhưng cutover/rollback có thể nhanh hơn |
| Canary | Chạy một phần phiên bản mới song song với phiên bản cũ | Overlap nhỏ hơn blue-green, nhưng cần kiểm soát traffic và telemetry |
| Database side-by-side | Hai database cùng chạy trong lúc copy/replication | Có thể phát sinh chi phí instance, storage, IOPS, backup và data transfer đáng kể |

Không nên chọn chiến lược chỉ theo chi phí. In-place update có thể rẻ hơn nhưng không phù hợp nếu thuộc tính không thể thay đổi an toàn hoặc dịch vụ cần rollback nhanh. Blue-green tốn hơn trong một khoảng thời gian nhưng giảm rủi ro khi chuyển traffic. Quyết định nên cân bằng RTO, khả năng mất dữ liệu, SLO, độ phức tạp và chi phí.

## 6. Terraform lifecycle có thể làm overlap thay đổi như thế nào?

Terraform hỗ trợ `create_before_destroy` để yêu cầu tạo resource mới trước khi xóa resource cũ khi một thay đổi cần replacement.

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
```

Khi provider yêu cầu thay thế, resource mới có thể được tạo trước, sau đó Terraform mới xóa resource cũ theo dependency graph. Khoảng thời gian tồn tại đồng thời tạo ra chi phí overlap.

Trước khi bật lifecycle này, cần xác minh:

- Resource có cho phép hai bản cùng tồn tại không?
- Tên, IP, volume hoặc định danh có yêu cầu duy nhất không?
- Quota có đủ cho cả hai thế hệ không?
- Có đủ capacity và giới hạn dịch vụ để giữ cả hai không?
- Resource mới có thể được health check trước khi chuyển traffic không?
- Dependency nào sẽ được tạo hoặc xóa theo thứ tự nào?

`create_before_destroy` không tự động thực hiện blue-green cutover, đồng bộ dữ liệu hay giữ resource cũ trong thời gian rollback do nhóm lựa chọn. Terraform vẫn có thể xóa resource cũ sau khi các dependency cho phép. Nếu cần một khoảng giữ có kiểm soát, hãy chia migration thành các giai đoạn và quản lý cleanup riêng thay vì giả định lifecycle sẽ giữ tài nguyên vô thời hạn.

## 7. Lập timeline overlap và điểm cleanup

Mỗi migration nên có timeline thể hiện lúc nào từng thế hệ bắt đầu và kết thúc tính phí.

Ví dụ:

```mermaid
gantt
    title Timeline migration blue-green minh họa
    dateFormat HH:mm
    axisFormat %H:%M
    section Thế hệ cũ
    Phục vụ traffic       :active, old1, 09:00, 2h
    Giữ để rollback       :old2, after old1, 3h
    Cleanup                :milestone, old3, 14:00, 0m
    section Thế hệ mới
    Provision và kiểm thử :new1, 10:00, 1h
    Cutover và phục vụ    :active, new2, 11:00, 3h
```

Trong ví dụ, thế hệ mới bắt đầu tính phí từ lúc provision lúc 10:00. Thế hệ cũ tiếp tục tính phí đến lúc cleanup lúc 14:00. Khoảng 10:00–11:00 là giai đoạn kiểm thử song song; 11:00–14:00 là giai đoạn thế hệ mới phục vụ còn thế hệ cũ được giữ để rollback.

Timeline cần nêu rõ:

- Thời điểm tạo resource mới và thời điểm bắt đầu tính phí.
- Thời gian copy dữ liệu, replication và kiểm tra.
- Thời điểm chuyển traffic/quyền ghi.
- Thời gian quan sát sau cutover.
- Điều kiện được phép xóa resource cũ.
- Thời điểm hết retention hoặc snapshot có thể xóa theo chính sách.
- Người có trách nhiệm xác nhận cleanup.

Nếu cutover thất bại, timeline phải có nhánh rollback và dự toán chi phí kéo dài. Không đặt cleanup theo một giờ cố định nếu tiêu chí an toàn chưa đạt.

## 8. Kiểm soát thời gian tồn tại của tài nguyên tạm thời

Overlap chỉ nên kéo dài trong khoảng cần thiết. Các cách kiểm soát:

- Gắn tag `migration_id`, `temporary`, `owner` và `expires_at` cho tài nguyên tạm.
- Tạo ticket hoặc change record chứa thời hạn giữ resource cũ.
- Thiết lập lịch nhắc trước khi hết thời hạn rollback.
- Dùng automation để liệt kê resource quá hạn và yêu cầu owner xác nhận.
- Tạo cleanup job có dry-run, allowlist và phê duyệt đối với resource nhạy cảm.
- Kiểm tra attachment, traffic, snapshot, backup và consumer trước khi xóa.
- Ghi nhận bằng chứng sau cleanup để đối chiếu billing.

Không nên tự động xóa mọi resource có tag `temporary` khi đến ngày hết hạn. Một migration có thể bị kéo dài vì incident hoặc cần giữ backup theo chính sách. Automation nên cảnh báo và yêu cầu xác nhận; với resource có dữ liệu, cần policy riêng và cơ chế bảo vệ khỏi xóa nhầm.

## 9. Quan sát chi phí trong thời gian migration

Trước và trong migration, nhóm cần theo dõi cả chi phí và tín hiệu kỹ thuật. Billing data thường có độ trễ, vì vậy không thể chỉ dựa vào dashboard chi phí tức thời để quyết định cleanup.

Các chỉ số cần quan sát:

| Nhóm | Chỉ số | Mục đích |
|---|---|---|
| Compute | Instance count, vCPU-hours, node-hours | Xác nhận số lượng hai thế hệ và thời gian chạy |
| Database | Instance-hours, storage, IOPS, replica lag | Theo dõi chi phí và khả năng đồng bộ dữ liệu |
| Storage | GB-month, snapshot size, object versions | Nhận diện dung lượng nhân đôi và bản sao tồn đọng |
| Network | Bytes transferred, cross-zone/cross-region traffic | Ước lượng phí copy và egress |
| Load balancing | Capacity units, processed bytes, target count | Theo dõi chi phí trong giai đoạn hai pool cùng hoạt động |
| Logs/metrics | Ingestion volume, retention, query usage | Phát hiện log trùng hoặc tăng đột biến |
| Application | Error rate, latency, throughput, health | Xác nhận migration đạt tiêu chí vận hành |
| Data integrity | Replication lag, checksum, row count | Quyết định có thể chuyển traffic hoặc cleanup hay chưa |

Cost observability nên kết hợp billing export, cost allocation tags, cloud cost explorer và metric runtime. Billing cho biết khoản chi đã được ghi nhận; metric tài nguyên giải thích nguyên nhân và cho phép hành động sớm hơn.

## 10. Dự toán trước và so sánh với thực tế

Trước change window, ước lượng chi phí cho các kịch bản:

- **Kịch bản chuẩn:** migration hoàn tất theo timeline dự kiến.
- **Kịch bản kéo dài:** replication hoặc kiểm thử lâu hơn, hai thế hệ phải chạy thêm vài giờ/ngày.
- **Kịch bản rollback:** chuyển lại thế hệ cũ, giữ thế hệ mới để điều tra hoặc dọn theo kế hoạch.
- **Kịch bản cleanup trễ:** resource cũ, snapshot và log vẫn tồn tại lâu hơn dự kiến.

Sau migration, so sánh chi phí thực tế với dự toán theo migration ID, tag, account, project hoặc cost center. Tách phần tăng do overlap với tăng tải bình thường, thay đổi giá hoặc các thay đổi khác trong cùng kỳ.

Ví dụ bảng kiểm soát:

| Khoản | Dự toán | Thực tế | Chênh lệch | Giải thích/hành động |
|---|---:|---:|---:|---|
| Compute overlap | 6 giờ | 8 giờ | +2 giờ | Health check kéo dài; cập nhật thời lượng dự phòng |
| Storage overlap | 24 giờ | 48 giờ | +24 giờ | Volume cũ giữ để rollback; cần xác nhận cleanup |
| Data transfer | 200 GB | 310 GB | +110 GB | Đồng bộ lại nhiều lần; điều tra replication strategy |
| Snapshot retention | 7 ngày | 14 ngày | +7 ngày | Bản snapshot giữ theo yêu cầu incident |

Các số liệu chỉ minh họa. Điều quan trọng là mỗi khoản tăng phải có nguyên nhân, owner và quyết định: chấp nhận, tối ưu lần sau hay thực hiện cleanup.

## 11. Đặt ngân sách và guardrail cho chi phí tạm tăng

Một migration nên có giới hạn chi phí được phê duyệt. Guardrail có thể gồm:

- Ngân sách overlap tối đa theo migration hoặc change ticket.
- Số lượng resource tối đa có thể chạy song song.
- Thời gian tối đa giữ thế hệ cũ sau cutover.
- Ngưỡng chi phí theo giờ/ngày và cảnh báo khi vượt.
- Yêu cầu phê duyệt bổ sung nếu migration kéo dài hoặc tăng phạm vi.
- Quy tắc không tạo thêm replica/snapshot ngoài kế hoạch nếu chưa có owner xác nhận.

Budget alert không phải lúc nào cũng chặn được chi phí ngay lập tức vì dữ liệu billing có độ trễ. Do đó, cần kết hợp giới hạn ở tầng triển khai (quota, count, policy, expiry) với cảnh báo chi phí và kiểm tra vận hành.

Không nên đặt budget quá sát khiến nhóm phải cleanup trước khi xác minh an toàn. Dự toán cần có contingency cho retry, replication lag và rollback, đồng thời xác định ai có quyền chấp thuận vượt ngân sách.

## 12. Phân bổ trách nhiệm và gắn nhãn chi phí

Để biết chi phí overlap thuộc migration nào, tài nguyên mới và cũ cần có metadata nhất quán. Các tag/label hữu ích:

- `service`: dịch vụ hoặc ứng dụng.
- `environment`: dev, staging, production.
- `owner_team`: nhóm chịu trách nhiệm.
- `migration_id`: mã thay đổi hoặc migration.
- `generation`: blue/green, old/new hoặc phiên bản triển khai.
- `lifecycle`: active, temporary, retained, pending-cleanup.
- `expires_at`: thời điểm dự kiến rà soát hoặc hết hạn.
- `cost_center`: đơn vị phân bổ chi phí.

Không phải cloud provider nào cũng đưa mọi tag vào billing ngay hoặc hỗ trợ cùng cách phân bổ. Cần kích hoạt cost allocation tags/labels và kiểm tra dữ liệu đã xuất hiện trong báo cáo. Với tài nguyên không hỗ trợ tag, có thể dùng account, project, resource group hoặc mapping inventory.

Tag `generation=old` không có nghĩa được phép xóa. Nó chỉ hỗ trợ phân tích và quản lý; cleanup vẫn cần xác minh consumer, retention và phê duyệt.

## 13. Quy trình cleanup sau khi migration hoàn tất

Cleanup cần là một giai đoạn được thiết kế trước, có điều kiện và bằng chứng. Trình tự tham khảo:

1. Chủ dịch vụ xác nhận thế hệ mới đáp ứng health, SLO và tiêu chí nghiệp vụ.
2. Chủ dữ liệu xác nhận dữ liệu đã đồng bộ và điểm phục hồi đáp ứng yêu cầu.
3. Xác nhận traffic, DNS, scheduled job, webhook và consumer đã chuyển sang đích mới.
4. Kiểm tra thế hệ cũ không còn nhận traffic hoặc ghi dữ liệu.
5. Xác nhận thời hạn rollback đã kết thúc hoặc quyết định giữ lại theo ngoại lệ.
6. Kiểm tra snapshot, backup, legal hold và retention policy trước khi xóa.
7. Tạo Terraform plan riêng cho cleanup; review mọi hành động destroy.
8. Apply sau phê duyệt và kiểm tra resource cũ đã được loại bỏ đúng phạm vi.
9. Kiểm tra billing/asset inventory sau một khoảng thời gian phù hợp để phát hiện tài nguyên mồ côi.
10. Đóng migration record, lưu chi phí thực tế và cập nhật runbook.

Không nên gộp cleanup tài nguyên cũ vào cùng một plan với cutover nếu nhóm cần một khoảng quan sát hoặc rollback. Một plan cleanup riêng giúp người review nhìn rõ hành động phá hủy và thời điểm nó được cho phép.

## 14. Những lỗi thường gặp khi quản lý overlap cost

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ tính compute | Bỏ sót storage, backup, network và observability | Lập danh sách mọi resource liên quan |
| Không ghi thời điểm tạo/xóa | Không biết overlap kéo dài bao lâu | Dùng timeline và migration ID |
| Xóa thế hệ cũ ngay sau cutover | Mất đường rollback khi lỗi xuất hiện muộn | Giữ trong thời hạn quan sát đã duyệt |
| Giữ tài nguyên cũ vô thời hạn | Chi phí tăng liên tục và tạo orphan | Tag expiry, owner và cleanup review |
| Tự động xóa chỉ dựa vào tag | Có thể xóa nhầm backup hoặc resource còn dùng | Xác minh consumer, retention và approval |
| Bỏ qua data transfer | Hóa đơn tăng do copy giữa region/zone | Ước lượng byte và tuyến truyền |
| Dùng budget alert làm cơ chế chặn duy nhất | Billing delay khiến vượt ngân sách trước khi cảnh báo | Kết hợp quota, policy và expiry |
| Không gắn tag old/new | Khó phân bổ chi phí migration | Chuẩn hóa generation và migration ID |
| Coi `create_before_destroy` là chiến lược blue-green đầy đủ | Không có kiểm soát cutover/rollback | Tách provisioning, traffic shift, observation và cleanup |
| Không so sánh dự toán với thực tế | Không cải thiện được kế hoạch lần sau | Lưu variance, nguyên nhân và action item |

## 15. Danh sách kiểm tra trước và sau migration

**Trước khi triển khai**

- [ ] Đã xác định resource nào cần tồn tại đồng thời.
- [ ] Đã ước lượng compute, database, storage, backup, network và observability.
- [ ] Đã tính chi phí theo thời gian overlap và retention sau cutover.
- [ ] Đã có kịch bản chuẩn, kéo dài và rollback.
- [ ] Đã xác định budget, ngưỡng cảnh báo và người phê duyệt vượt ngưỡng.
- [ ] Tài nguyên cũ/mới có tag hoặc mapping để phân bổ chi phí.
- [ ] Đã xác minh quota và khả năng tạo hai thế hệ song song.
- [ ] Có timeline cutover, thời gian quan sát và điều kiện cleanup.

**Sau khi cutover**

- [ ] Health, SLO, dữ liệu và traffic của thế hệ mới đạt tiêu chí.
- [ ] Thế hệ cũ không còn consumer hoặc ghi dữ liệu ngoài dự kiến.
- [ ] Thời hạn rollback đã kết thúc hoặc được gia hạn có phê duyệt.
- [ ] Backup/snapshot được giữ theo retention và không bị xóa nhầm.
- [ ] Cleanup plan đã được review và apply riêng khi cần.
- [ ] Inventory và billing được kiểm tra để phát hiện tài nguyên tồn dư.
- [ ] Chi phí thực tế được so với dự toán và giải thích chênh lệch.
- [ ] Migration record, owner và runbook được cập nhật.

Chi phí tạm tăng là hệ quả có thể dự đoán khi thay thế hoặc duy trì hai thế hệ tài nguyên. Khi nhóm liệt kê đầy đủ thành phần tính phí, lập timeline overlap, đặt ngân sách và theo dõi cả billing lẫn telemetry, khoản tăng này trở thành một phần có kiểm soát của kế hoạch thay đổi. Chỉ cleanup khi dịch vụ và dữ liệu đã được xác minh, đồng thời giữ lại đúng những bản sao mà chính sách phục hồi yêu cầu.
