# Triển khai theo từng nhóm để giới hạn phạm vi ảnh hưởng

Một ứng dụng chạy tại nhiều địa điểm có thể phục vụ người dùng qua nhiều region, site, cluster, data center hoặc cell. Khi phát hành phiên bản mới đồng thời đến tất cả địa điểm, một lỗi trong artifact, cấu hình, migration hoặc dependency có thể ảnh hưởng diện rộng. Triển khai theo từng nhóm (phased rollout) giảm rủi ro bằng cách đưa thay đổi đến một phạm vi nhỏ trước, quan sát kết quả, rồi mới mở rộng theo các nhóm đã xác định.

Triển khai theo nhóm không chỉ là chia danh sách máy thành nhiều batch. Nhóm cần hiểu topology, luồng traffic, dữ liệu, dependency và mức độ độc lập giữa các địa điểm. Một site có thể dùng chung database hoặc control plane với các site khác; vì vậy, giới hạn số instance được nâng cấp chưa chắc đã giới hạn được blast radius. Thứ tự rollout phải xét cả khả năng cô lập lỗi lẫn khả năng phục hồi.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, nội dung này kết nối chiến lược rollout với kiến trúc nhiều địa điểm, điều phối traffic, kiểm tra sức khỏe và rollback. Mục tiêu là phát hành có kiểm soát, xác minh mỗi nhóm trước khi mở rộng, giữ đủ capacity trong lúc chuyển đổi và dừng tự động khi chỉ báo vượt guardrail.

## 1. Vì sao cần triển khai theo từng nhóm?

Nếu mọi site nhận cùng một phiên bản cùng lúc, một lỗi chung có thể lan ra toàn hệ thống trước khi nhóm vận hành kịp phát hiện. Phased rollout tạo các điểm quan sát và quyết định giữa các bước.

Lợi ích chính:

- Giới hạn số site, region hoặc người dùng chịu ảnh hưởng khi có lỗi.
- Phát hiện vấn đề về cấu hình, dependency, dữ liệu hoặc hiệu năng trên phạm vi nhỏ.
- Xác minh artifact và quy trình deploy trong điều kiện thực tế.
- Có thời gian đánh giá metric kỹ thuật và nghiệp vụ trước khi mở rộng.
- Giữ các nhóm chưa nâng cấp làm nguồn capacity hoặc phương án phục hồi.
- Dừng rollout tại ranh giới nhóm đã xác định thay vì phải xử lý toàn bộ fleet.

Triển khai theo nhóm không loại bỏ rủi ro. Nếu mọi site dùng chung một database schema, control plane hoặc dịch vụ xác thực, một thay đổi ở thành phần dùng chung vẫn có thể ảnh hưởng tất cả. Cần lập bản đồ dependency và xác định blast radius thực tế trước khi chọn nhóm.

## 2. Phân biệt site, region, cell và rollout group

Các thuật ngữ có thể được dùng khác nhau giữa tổ chức. Nên định nghĩa rõ trong tài liệu kiến trúc:

- **Site:** một địa điểm triển khai hoặc vận hành, ví dụ data center, chi nhánh hoặc cụm hạ tầng tại một địa điểm.
- **Region:** vùng địa lý hoặc vùng cloud có ranh giới hạ tầng và vận hành riêng.
- **Cell:** một phân vùng tương đối độc lập gồm compute, dữ liệu và dependency cần thiết để phục vụ một tập người dùng hoặc tenant.
- **Rollout group:** tập site, region, cell hoặc instance được nâng cấp cùng một đợt theo kế hoạch phát hành.

Một rollout group có thể gồm một site, một cell hoặc một phần replica của nhiều site. Cách phân nhóm phải phù hợp với ranh giới sự cố. Nếu các site phụ thuộc cùng một database writer, chia chúng thành các nhóm riêng vẫn có thể không cô lập được lỗi ghi dữ liệu.

## 3. Thiết kế nhóm dựa trên blast radius

Blast radius là phạm vi người dùng, dữ liệu và thành phần có thể bị ảnh hưởng bởi một lỗi. Khi chia nhóm, cần xét:

- Số người dùng hoặc tenant được phục vụ.
- Tỷ lệ traffic và transaction của nhóm.
- Mức độ quan trọng của chức năng tại site.
- Mức độc lập của compute, storage, network và control plane.
- Dependency dùng chung với nhóm khác.
- Khả năng chuyển traffic sang địa điểm khác.
- Khả năng khôi phục dữ liệu và xử lý backlog.
- Thời gian cần để phát hiện lỗi và dừng rollout.

Nhóm đầu tiên nên đủ nhỏ để giới hạn tác động nhưng đủ đại diện để phát hiện lỗi. Nếu chỉ chọn một site nội bộ có traffic thấp và dữ liệu đơn giản, kết quả có thể không phản ánh hành vi của site có tải cao hoặc cấu hình đặc biệt.

Có thể phân loại site theo mức rủi ro: site thử nghiệm, site nội bộ, site có traffic trung bình, site có traffic lớn và site quan trọng. Không nên mặc định site nhỏ nhất luôn là canary tốt nhất; cần chọn site có telemetry, workload và dependency đại diện.

## 4. Các chiều phân nhóm thường dùng

Có nhiều cách chia rollout group:

| Chiều phân nhóm | Ví dụ | Khi hữu ích |
|---|---|---|
| Địa lý | Region A rồi Region B | Khác biệt về mạng, pháp lý hoặc latency |
| Hạ tầng | Cluster hoặc data center | Mỗi cụm có failure domain riêng |
| Cell | Cell 1, Cell 2, Cell 3 | Workload và dữ liệu được phân vùng độc lập |
| Tenant | Một nhóm khách hàng nội bộ rồi nhóm rộng hơn | Muốn giới hạn ảnh hưởng theo khách hàng |
| Traffic share | 1%, 5%, 20%, 50%, 100% | Điều chỉnh lượng request đi đến revision mới |
| Mức quan trọng | Internal, standard, critical | Có tiêu chí kiểm soát khác nhau |
| Phiên bản phụ thuộc | Site đã nâng cấp dependency trước | Cần tuân thủ thứ tự tương thích |

Một nhóm có thể được xác định bằng nhiều chiều cùng lúc. Ví dụ, rollout đầu tiên đến một cell tại một region và chỉ phục vụ traffic nội bộ. Điều quan trọng là có thể xác định chính xác ai và tài nguyên nào thuộc nhóm, tránh chọn nhóm động không kiểm soát.

## 5. Lập rollout ring từ nhỏ đến rộng

Rollout ring là các vòng phát hành theo mức độ mở rộng và rủi ro. Một cấu trúc minh họa:

1. **Ring 0 — kiểm thử nội bộ:** môi trường test hoặc site do nhóm phát triển kiểm soát.
2. **Ring 1 — canary:** một site/cell nhỏ nhưng đại diện, traffic giới hạn.
3. **Ring 2 — nhóm sớm:** một số site hoặc region với workload khác nhau.
4. **Ring 3 — phần lớn hệ thống:** mở rộng khi các guardrail đã ổn định.
5. **Ring 4 — toàn bộ fleet:** hoàn tất sau khi xác minh nhóm cuối cùng.

Số ring và tỷ lệ traffic phải dựa trên kiến trúc, không có con số cố định cho mọi hệ thống. Một hệ thống có ba region độc lập có thể dùng một region làm canary; một hệ thống có hàng trăm cell có thể triển khai theo batch nhỏ hơn.

Mỗi ring cần có điều kiện vào, điều kiện tiếp tục, điều kiện dừng, người chịu trách nhiệm và thời gian quan sát. Không chuyển sang ring tiếp theo chỉ vì bước deploy đã kết thúc; phải xác minh dịch vụ thực sự hoạt động đúng.

## 6. Chọn thứ tự rollout

Thứ tự site ảnh hưởng khả năng phát hiện và phạm vi sự cố. Có thể ưu tiên:

- Site nội bộ hoặc staging tương đương production.
- Site có khả năng quan sát tốt và owner trực tại chỗ.
- Site có traffic đại diện nhưng blast radius nhỏ.
- Site có dependency tương thích với phiên bản mới.
- Nhóm có khả năng chuyển traffic hoặc failover dễ dàng.

Sau khi canary đạt, mở rộng sang nhóm có workload hoặc topology khác để phát hiện vấn đề đặc thù. Nếu tất cả nhóm tiếp theo giống hệt nhóm đầu, rollout có thể không kiểm tra được các khác biệt về network, storage, locale, dữ liệu hoặc tải.

Tránh chọn site đầu tiên chỉ vì nó thuận tiện nếu site đó có cấu hình quá khác production. Một canary cần vừa an toàn vừa có khả năng đại diện cho môi trường mục tiêu.

## 7. Xác định điều kiện trước khi bắt đầu

Trước khi rollout, cần xác nhận:

- Artifact digest đã được xác minh và bất biến.
- Cấu hình cho từng site đã được validate.
- Schema và migration tương thích với các phiên bản cùng tồn tại.
- Dependency và network path cần thiết sẵn sàng.
- Capacity đủ để triển khai và duy trì tải khi một nhóm bị loại khỏi phục vụ.
- Health check, metrics, logs và traces hoạt động.
- Traffic routing có thể điều khiển và quan sát.
- Runbook pause, rollback hoặc roll-forward đã sẵn sàng.
- Backup hoặc data recovery plan phù hợp với thay đổi dữ liệu.
- Người trực và owner của từng site đã được xác định.

Nếu một điều kiện quan trọng chưa đạt, không nên dùng rollout production để thay thế cho kiểm thử thiếu hụt. Cần ghi nhận rõ điều kiện nào là blocker và ai có quyền chấp nhận rủi ro ngoại lệ.

## 8. Artifact giống nhau, cấu hình theo site được kiểm soát

Một chiến lược phát hành đáng tin cậy thường build một artifact bất biến rồi promote cùng digest qua các nhóm. Điều này giúp bảo đảm nhóm sau nhận đúng nội dung đã kiểm thử ở nhóm trước.

Cấu hình có thể khác theo site, nhưng cần được quản lý có kiểm soát:

- Endpoint và region của dependency.
- Resource limits và capacity profile.
- Feature flag và rollout percentage.
- Certificate, trust bundle và network policy.
- Locale, timezone hoặc policy theo địa điểm.
- Storage class hoặc endpoint nội bộ.
- Secret reference và workload identity.

Không đóng gói secret vào artifact. Không build một binary khác nhau cho từng site nếu khác biệt có thể được biểu diễn bằng cấu hình đã version và kiểm tra. Nếu buộc phải có artifact khác nhau, cần ghi rõ digest, nguồn build và quan hệ với release chung.

## 9. Điều phối traffic giữa các nhóm

Traffic có thể được điều phối theo nhiều cách:

- Load balancer weight.
- DNS routing hoặc geo routing.
- API gateway rule.
- Service mesh traffic split.
- Tenant routing hoặc shard mapping.
- Feature flag theo user cohort.
- Failover giữa site hoặc region.

Cần phân biệt rollout code với rollout traffic. Một site có thể đã được nâng cấp nhưng chưa nhận traffic; một site có thể nhận một phần traffic mới qua routing mà không thay đổi toàn bộ instance cùng lúc.

Trước khi tăng tỷ lệ traffic, xác minh route thực tế, không chỉ cấu hình khai báo. Cache DNS, sticky session, connection reuse hoặc policy ở gateway có thể khiến tỷ lệ thực tế khác tỷ lệ mong muốn.

Mọi thay đổi routing nên có release marker và audit record. Cần có cách đưa traffic về trạng thái trước đó và xác minh điều đó đã có hiệu lực.

## 10. Giữ capacity trong khi rollout

Khi một nhóm đang nâng cấp, một phần capacity có thể tạm thời không sẵn sàng. Nếu hệ thống chỉ có đủ tài nguyên cho tải bình thường, rollout có thể làm các site còn lại quá tải.

Cần tính:

- Capacity phục vụ hiện tại.
- Capacity bị rút khỏi traffic trong từng batch.
- Surge capacity cần cho rolling update.
- Tải có thể chuyển sang site khác.
- Giới hạn database connection, queue và dependency.
- Thời gian khởi động và warm-up của instance mới.
- Dung lượng dự phòng khi một site gặp sự cố đồng thời.

Ví dụ, nếu một region đang phục vụ 40% traffic và cần drain để nâng cấp, các region còn lại phải có đủ capacity để nhận traffic chuyển hướng. Nếu không, rollout có thể tạo ra sự cố thứ cấp dù phiên bản mới không có lỗi.

Không giả định failover sẽ thành công chỉ vì đã cấu hình. Cần kiểm thử khả năng tiếp nhận tải, DNS/routing convergence và dependency capacity.

## 11. Readiness và health checks theo site

Một instance Ready không đồng nghĩa toàn bộ site đã sẵn sàng. Có thể cần kiểm tra ở nhiều cấp:

- **Process health:** process còn sống và không crash.
- **Readiness:** instance có thể nhận request.
- **Dependency readiness:** database, cache, broker hoặc dịch vụ bắt buộc có thể truy cập.
- **Site health:** đủ replica, routing và network path trong site hoạt động.
- **Regional health:** các dịch vụ dùng chung trong region ổn định.
- **Business health:** giao dịch đại diện hoàn tất đúng.

Readiness probe nên phản ánh khả năng nhận traffic an toàn, không nhất thiết chờ mọi tác vụ warm-up không thiết yếu. Nếu probe quá nghiêm ngặt, instance có thể không bao giờ nhận traffic; nếu quá lỏng, request sẽ đi đến instance chưa đủ điều kiện.

Cần kiểm tra health theo site và revision. Metric tổng hợp toàn cầu có thể che giấu một site lỗi trong khi các site khác vẫn hoạt động tốt.

## 12. Guardrails để tiếp tục, tạm dừng hoặc rollback

Guardrail là điều kiện đo được quyết định rollout có được mở rộng hay không. Có thể gồm:

**Kỹ thuật:**

- Error rate theo site và revision.
- p95/p99 latency.
- CPU, memory, disk và network saturation.
- Restart, OOM và readiness failure.
- Queue lag, consumer error và database connection.
- Dependency timeout và retry rate.

**Nghiệp vụ:**

- Tỷ lệ giao dịch hoàn tất.
- Payment success hoặc order creation.
- Duplicate transaction.
- Fulfillment time.
- Số người dùng bị lỗi theo site.
- Tỷ lệ yêu cầu hỗ trợ.

Một guardrail cần có ngưỡng, cửa sổ quan sát, yêu cầu số mẫu và hành động khi vi phạm. Một lỗi nghiêm trọng như giao dịch trùng hoặc mất dữ liệu có thể cần dừng ngay mà không chờ đủ mẫu. Với metric nhiễu, cần thời gian duy trì hoặc so sánh baseline.

## 13. Cửa sổ quan sát giữa các nhóm

Sau khi một nhóm hoàn tất deploy, cần quan sát đủ lâu trước khi mở rộng. Thời gian này phụ thuộc:

- Tốc độ xuất hiện lỗi.
- Lưu lượng thực tế tại site.
- Thời gian xử lý một chu kỳ nghiệp vụ.
- Thời gian queue backlog thể hiện vấn đề.
- Tần suất batch job hoặc scheduled task.
- Độ trễ của telemetry và business event.
- Khả năng rollback và mức độ nghiêm trọng.

Một site có ít traffic có thể cần cửa sổ dài hơn để thu thập đủ request. Một hệ thống xử lý batch theo giờ cần đợi qua chu kỳ liên quan. Không lấy thời gian quan sát cố định ngắn cho mọi loại service.

Nếu metric kỹ thuật ổn định nhưng business event chưa đủ mẫu, có thể giữ rollout ở nhóm hiện tại cho đến khi có bằng chứng phù hợp. Nếu có lỗi nghiêm trọng, cần dừng ngay theo guardrail.

## 14. Quản lý dữ liệu và schema khi nhiều site chạy khác phiên bản

Trong phased rollout, site A có thể chạy phiên bản mới trong khi site B vẫn chạy phiên bản cũ. Nếu các site dùng chung database hoặc event stream, cả hai phiên bản có thể đọc và ghi dữ liệu trong cùng thời gian.

Cần bảo đảm:

- Schema mới tương thích với phiên bản cũ trong cửa sổ rollout.
- Producer mới không phát payload mà consumer cũ không đọc được.
- Migration được tách khỏi việc deploy từng site khi cần.
- Field mới có default hoặc fallback hợp lệ.
- Không xóa field cũ trước khi tất cả site và consumer đã chuyển đổi.
- Event replay và retention vẫn hỗ trợ phiên bản đang hoạt động.
- Rollback không làm code cũ đọc sai dữ liệu mới.

Ưu tiên expand-and-contract: mở rộng schema trước, triển khai reader tương thích, chuyển writer, quan sát, rồi mới loại bỏ cấu trúc cũ ở release sau. Với dữ liệu riêng từng site, cần xác định thứ tự migration và khả năng phục hồi độc lập.

## 15. Dependency và control plane dùng chung

Một hệ thống nhiều site thường có thành phần dùng chung:

- Identity provider.
- Configuration service.
- Artifact registry.
- Database hoặc global data store.
- Message broker.
- DNS và traffic manager.
- Deployment controller.
- Observability backend.
- Certificate authority hoặc secret manager.

Nếu một thay đổi được triển khai ở control plane dùng chung, nó có thể ảnh hưởng tất cả site cùng lúc. Cần xác định thành phần nào là global, thành phần nào được phân vùng và thành phần nào có thể fail independently.

Có thể cần rollout riêng cho control plane và data plane. Control plane có thể được nâng cấp trước với backward compatibility; sau đó data plane được nâng cấp theo nhóm. Nếu không có tương thích giữa các phiên bản, cần thiết kế thứ tự nâng cấp và khả năng rollback rõ ràng.

Không giả định các site độc lập chỉ vì chúng ở các region khác nhau. Kiểm tra dependency graph và failure domain trước khi coi một nhóm là canary.

## 16. Xử lý lỗi tại một nhóm

Nếu một site hoặc group vượt guardrail:

1. Pause rollout để không đưa phiên bản mới đến nhóm tiếp theo.
2. Xác định phạm vi: site, region, tenant, revision và loại request.
3. Kiểm tra traffic thực tế và dependency dùng chung.
4. Dừng job hoặc automation tiếp tục promotion.
5. Chuyển traffic khỏi nhóm lỗi nếu routing và capacity cho phép.
6. Rollback nhóm đó hoặc áp dụng forward-fix theo runbook.
7. Kiểm tra schema, dữ liệu và side effect đã phát sinh.
8. Xác minh nhóm còn lại không bị ảnh hưởng gián tiếp.
9. Thu thập log, metric, trace và release metadata.
10. Chỉ tiếp tục rollout khi nguyên nhân đã được hiểu và guardrail đạt.

Không tự động rollback tất cả site nếu lỗi chỉ giới hạn ở một nhóm và các site khác ổn định, trừ khi có bằng chứng thành phần dùng chung hoặc dữ liệu toàn cục bị ảnh hưởng. Ngược lại, không cô lập lỗi ở một site nếu nó thực sự bắt nguồn từ control plane hoặc database chung.

## 17. Rollback theo nhóm và khả năng phục hồi

Rollback theo nhóm có thể giảm tác động khi artifact mới chỉ được triển khai đến một phần fleet. Tuy nhiên, cần xác định:

- Site nào có thể rollback độc lập.
- Artifact cũ còn được lưu và có thể deploy không.
- Config cũ có tương thích với trạng thái hiện tại không.
- Traffic có thể chuyển về site khác không.
- Dữ liệu có được ghi theo schema mới không.
- Có worker hoặc message đang xử lý không.
- Rollback có tạo ra phiên bản hỗn hợp lâu dài không.

Nếu các site dùng chung database, rollback code ở một site vẫn phải tương thích với schema mới. Nếu một site đã ghi dữ liệu mới, code cũ cần đọc được dữ liệu đó. Khi không thể rollback an toàn, có thể pause rollout và phát hành forward-fix tương thích.

Nên lưu release manifest cho từng site: artifact digest, config version, schema level, deployment timestamp và trạng thái. Manifest giúp xác định chính xác nhóm nào cần rollback hoặc tiếp tục.

## 18. Phối hợp multi-site với blue-green và canary

Phased rollout là cách tổ chức thứ tự mở rộng; canary và blue-green là các kỹ thuật chuyển đổi phiên bản. Chúng có thể kết hợp:

- Canary theo site: một site nhận revision mới trước.
- Canary theo traffic trong site: một phần request đến revision mới.
- Blue-green trong từng region: chuẩn bị environment xanh, kiểm tra rồi chuyển traffic.
- Rolling theo cell: nâng cấp lần lượt từng cell.
- Hybrid: canary một site, sau đó blue-green ở các region còn lại.

Chọn kỹ thuật dựa trên khả năng cấp capacity, cách chia traffic, trạng thái dữ liệu và thời gian chuyển đổi. Blue-green có thể cần gấp đôi compute tạm thời; canary cần metric đủ chi tiết theo revision; rolling update cần kiểm soát surge và unavailable replicas.

## 19. Tự động hóa rollout có kiểm soát

Pipeline có thể tự động hóa từng giai đoạn:

1. Xác minh artifact digest và provenance.
2. Đọc danh sách rollout group từ release plan đã duyệt.
3. Kiểm tra preconditions của nhóm hiện tại.
4. Deploy đến nhóm.
5. Chờ readiness và smoke test.
6. Quan sát guardrail trong cửa sổ đã cấu hình.
7. Đánh giá tiếp tục, pause hoặc rollback.
8. Ghi release record và chuyển sang nhóm kế tiếp.

Automation cần có giới hạn rõ:

- Không tự mở rộng khi telemetry thiếu hoặc stale.
- Không bỏ qua approval của môi trường quan trọng.
- Có concurrency control để tránh hai release chạy chồng.
- Có timeout và retry có giới hạn.
- Retry phải idempotent.
- Có manual pause và emergency stop.
- Ghi lại ai hoặc workflow đã quyết định tiếp tục.
- Không coi metric không có dữ liệu là metric đạt.

Một rollout controller tốt có thể tự động dừng khi guardrail vi phạm, nhưng việc mở lại rollout sau incident nên cần đánh giá và phê duyệt theo policy.

## 20. Lịch triển khai, múi giờ và site ownership

Multi-site rollout có thể diễn ra qua nhiều múi giờ và đội vận hành. Kế hoạch cần nêu:

- Cửa sổ triển khai của từng site.
- Múi giờ chuẩn và giờ địa phương.
- Site owner và người trực.
- Thời gian quan sát tối thiểu.
- Maintenance window hoặc business blackout.
- Thứ tự site và dependency.
- Kênh liên lạc incident.
- Điều kiện dừng và người có quyền quyết định.

Không bắt đầu rollout tại site khi không có người chịu trách nhiệm hoặc không thể tiếp cận telemetry. Nếu deployment kéo dài qua nhiều ca trực, cần handoff rõ trạng thái từng nhóm, metric, quyết định và bước tiếp theo.

## 21. Ví dụ: rollout theo nhóm cho dịch vụ đa region

Giả sử một dịch vụ API chạy ở ba region: North, Central và South. Mỗi region có nhiều cell, traffic và dependency khác nhau. Một phiên bản mới thay đổi connection pooling và request routing.

Kế hoạch minh họa:

| Giai đoạn | Nhóm | Phạm vi | Điều kiện mở rộng |
|---|---|---|---|
| 0 | Internal | Một cell thử nghiệm | Smoke test, readiness và dependency đạt |
| 1 | Canary | Một cell tại North, traffic nhỏ | p95, error rate, DB connections và transaction success trong guardrail |
| 2 | Early sites | Các cell còn lại tại North | Không tăng queue/connection saturation |
| 3 | Region expansion | Central rồi South | Xác minh khác biệt network và workload |
| 4 | Fleet completion | Các cell còn lại | Tất cả site đạt và không còn revision cũ ngoài kế hoạch |

Trong mỗi giai đoạn:

1. Xác minh artifact digest và config version.
2. Kiểm tra capacity còn lại tại region.
3. Deploy một cell hoặc batch đã định.
4. Chờ instance Ready và chạy smoke test.
5. Chuyển traffic theo tỷ lệ đã duyệt.
6. Theo dõi latency, error, database connection, retry và business transaction.
7. Ghi quyết định continue hoặc pause.
8. Chỉ chuyển sang nhóm tiếp theo sau khi cửa sổ quan sát đạt.

Nếu North có connection saturation, pause rollout. Không tiếp tục Central và South chỉ vì hai region đó chưa deploy; cần kiểm tra database hoặc dependency có dùng chung hay không. Nếu lỗi chỉ thuộc cấu hình riêng của North, có thể rollback nhóm North và giữ các region khác ở phiên bản hiện tại trong khi điều tra.

## 22. Đo hiệu quả của phased rollout

Có thể đánh giá quy trình rollout bằng các chỉ số:

- Thời gian từ bắt đầu đến hoàn tất từng group.
- Thời gian phát hiện lỗi sau khi nhóm đầu nhận traffic.
- Thời gian từ phát hiện đến pause.
- Số site hoặc người dùng bị ảnh hưởng trước khi dừng.
- Tỷ lệ rollout phải pause hoặc rollback.
- Tỷ lệ deploy thành công theo site/region.
- Thời gian phục hồi của nhóm lỗi.
- Số lần cần thao tác thủ công.
- Số lỗi do cấu hình hoặc dependency khác biệt giữa site.
- Tỷ lệ rollout có đầy đủ telemetry và release metadata.

Mục tiêu không phải làm mọi rollout chậm nhất có thể. Một quy trình tốt giới hạn blast radius mà vẫn đạt tốc độ phát hành phù hợp. Có thể điều chỉnh batch size và observation window dựa trên lịch sử lỗi, độ độc lập của site và mức độ quan trọng.

## 23. Những lỗi thường gặp

**Chia nhóm theo số lượng máy mà không xét dependency:** các nhóm vẫn có thể cùng chịu ảnh hưởng từ database hoặc control plane dùng chung.

**Canary không đại diện:** site thử nghiệm có traffic và cấu hình khác production nên không phát hiện lỗi thực tế.

**Mở rộng chỉ dựa vào deploy success:** container chạy được nhưng transaction hoặc business outcome có thể sai.

**Không giữ capacity:** drain một region làm các region khác quá tải.

**Metric tổng hợp che lỗi site:** global dashboard ổn định trong khi một region lỗi nghiêm trọng.

**Schema không tương thích:** site mới ghi dữ liệu mà site cũ không đọc được.

**Routing chưa hội tụ:** traffic vẫn đến phiên bản lỗi qua cache, sticky session hoặc rule cũ.

**Automation tiếp tục khi telemetry lỗi:** metric không có dữ liệu bị hiểu nhầm là guardrail đạt.

**Rollback không độc lập:** thao tác rollback một site làm thay đổi database hoặc config dùng chung.

**Không có owner tại site:** không ai xác nhận readiness, traffic và tác động tại chỗ.

## 24. Checklist trước, trong và sau rollout

Trước rollout:

- [ ] Có bản đồ site, region, cell và dependency dùng chung.
- [ ] Rollout group phản ánh blast radius thực tế.
- [ ] Chọn canary đại diện và thứ tự mở rộng.
- [ ] Artifact digest và config version đã cố định.
- [ ] Schema/data tương thích trong thời gian phiên bản hỗn hợp.
- [ ] Capacity đủ khi một nhóm drain hoặc failover.
- [ ] Health checks, metrics, logs và traces có thể phân đoạn theo site/revision.
- [ ] Guardrails, observation window và stop conditions được định nghĩa.
- [ ] Runbook rollback/roll-forward và owner từng site đã sẵn sàng.

Trong rollout:

- [ ] Deploy đúng nhóm và đúng digest.
- [ ] Xác minh readiness ở instance, site và business level.
- [ ] Xác minh traffic thực tế sau mỗi lần chuyển.
- [ ] Theo dõi latency, error, saturation và business metrics theo site.
- [ ] Kiểm tra dependency dùng chung và queue backlog.
- [ ] Pause khi telemetry thiếu, stale hoặc guardrail vi phạm.
- [ ] Ghi quyết định, thời điểm và release state từng nhóm.

Sau rollout:

- [ ] Tất cả nhóm chạy đúng revision và config đã duyệt.
- [ ] Không còn traffic ngoài kế hoạch đến phiên bản cũ hoặc lỗi.
- [ ] Capacity và dependency ổn định ở mọi region.
- [ ] Queue, dữ liệu và giao dịch được đối soát.
- [ ] Tài nguyên rollout tạm được cleanup có kiểm soát.
- [ ] Release record và kết quả từng nhóm được lưu.
- [ ] Ngoại lệ và rủi ro còn mở có owner.

## Kết luận

Triển khai theo từng nhóm giới hạn blast radius bằng cách mở rộng thay đổi qua các site, region hoặc cell theo thứ tự đã định, với điểm kiểm tra giữa mỗi giai đoạn. Cách phân nhóm cần dựa trên topology, traffic, dữ liệu và dependency dùng chung; chia số lượng instance đơn thuần không bảo đảm cô lập lỗi.

Một phased rollout an toàn cần artifact bất biến, cấu hình theo site có kiểm soát, capacity dự phòng, routing có thể xác minh, schema tương thích và guardrail kỹ thuật lẫn nghiệp vụ. Pipeline chỉ mở rộng khi nhóm hiện tại đã đạt readiness và cửa sổ quan sát. Khi có lỗi, pause trước, xác định blast radius và chọn rollback hoặc forward-fix theo trạng thái dữ liệu. Release record theo từng nhóm giúp nhóm vận hành biết chính xác site nào đã nâng cấp, site nào đang phục vụ và cần hành động gì tiếp theo.
