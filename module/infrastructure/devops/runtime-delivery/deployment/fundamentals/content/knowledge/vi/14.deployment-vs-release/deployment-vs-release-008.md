# Tách triển khai và phát hành

## Dọn cờ hết hạn và mã nhánh sau khi phát hành ổn định

Feature flag giúp nhóm triển khai mã mới trước, sau đó bật tính năng cho một nhóm người dùng hoặc toàn bộ hệ thống theo thời điểm phù hợp. Cách làm này giảm sự phụ thuộc giữa việc đưa artifact lên môi trường và việc cung cấp tính năng cho người dùng. Tuy nhiên, sau khi phát hành ổn định, các cờ tạm thời và những nhánh điều kiện trong mã nguồn cần được xem xét dọn dẹp.

Nếu giữ mọi feature flag vô thời hạn, mã nguồn dần tích lũy nhiều đường chạy cũ và mới, số tổ hợp kiểm thử tăng lên, cấu hình trở nên khó hiểu và nhóm có thể vô tình bật lại một hành vi đã lỗi thời. Các Git feature branch đã được tích hợp và phát hành cũng cần được đóng, xóa theo chính sách để repository dễ quản lý.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, dọn cờ và mã nhánh là công việc sau phát hành. Nó khép lại vòng đời của một thay đổi: xác nhận tính năng đã ổn định, chọn hành vi chính thức, loại bỏ đường chạy không còn cần thiết, cập nhật cấu hình và kiểm thử, rồi ghi nhận trạng thái hoàn tất.

### 1. Phân biệt triển khai, phát hành và dọn dẹp sau phát hành

Ba hoạt động liên quan nhưng có mục tiêu khác nhau:

- **Triển khai (deployment):** đưa artifact và cấu hình vào môi trường chạy. Mã có thể đã tồn tại trong production nhưng tính năng vẫn chưa được bật.
- **Phát hành (release):** quyết định cung cấp một tính năng hoặc thay đổi cho người dùng, có thể qua feature flag, cohort, lịch hoặc điều kiện nghiệp vụ.
- **Dọn dẹp sau phát hành:** loại bỏ cờ tạm thời, mã cũ, nhánh điều kiện, cấu hình và Git branch không còn cần sau khi hành vi mới đã được xác nhận ổn định.

Ví dụ, phiên bản `orders-api 2.8.0` được triển khai lên production nhưng tính năng tính phí vận chuyển mới chỉ bật cho 5% tenant. Sau khi canary đạt guardrail, nhóm mở rộng lên 100%. Khi đã qua cửa sổ quan sát và không còn nhu cầu quay lại cách tính cũ, nhóm có thể bỏ feature flag, xóa nhánh mã cũ và cập nhật các kiểm thử liên quan.

Việc bật cờ lên 100% chưa tự động có nghĩa là có thể xóa cờ ngay. Nhóm cần kiểm tra client cũ, các môi trường, tác vụ nền, khả năng rollback, dữ liệu và phụ thuộc khác trước khi xóa đường chạy cũ.

### 2. Feature flag có vòng đời

Feature flag là một điều kiện cấu hình hoặc quyết định runtime dùng để chọn hành vi của ứng dụng. Cờ có thể được quản lý trong mã nguồn, hệ thống remote configuration, dịch vụ feature management hoặc nền tảng triển khai.

Một vòng đời thường gồm:

1. **Tạo cờ:** khai báo mục đích, chủ sở hữu, loại cờ, giá trị mặc định và ngày dự kiến xem xét.
2. **Triển khai mã:** đưa cả đường chạy mới và cũ vào artifact; mặc định thường giữ hành vi an toàn hoặc chưa mở tính năng.
3. **Kiểm thử:** xác minh cả trạng thái cờ bật và tắt, cùng các môi trường liên quan.
4. **Phát hành có kiểm soát:** bật cho nội bộ, cohort nhỏ, tỷ lệ traffic tăng dần hoặc nhóm tenant đã chọn.
5. **Mở rộng:** tăng phạm vi khi guardrail kỹ thuật và nghiệp vụ đạt yêu cầu.
6. **Ổn định:** xác nhận tính năng đã đạt mục tiêu, không còn cần điều khiển rollout bằng cờ.
7. **Dọn cờ:** chọn hành vi chính thức, loại bỏ điều kiện và mã cũ, cập nhật test/configuration.
8. **Đóng hồ sơ:** xóa cờ khỏi hệ thống quản lý nếu không còn consumer, ghi nhận thay đổi và theo dõi sau cleanup.

Nên coi cờ là tài sản có chủ sở hữu và thời hạn xem xét. Một cờ không có owner, mục đích hoặc ngày xem xét dễ trở thành technical debt.

### 3. Phân loại cờ trước khi dọn

Không phải cờ nào cũng có cùng thời hạn sử dụng. Cần xác định loại cờ để biết có thể xóa hay phải giữ lại và quản lý như một cấu hình vận hành lâu dài.

| Loại cờ | Mục đích | Cách xử lý sau khi phát hành |
|---|---|---|
| Release flag | Ẩn tính năng mới trong lúc triển khai và rollout | Thường xóa sau khi tính năng ổn định và cửa sổ rollback kết thúc |
| Experiment flag | Chia cohort để so sánh biến thể | Kết thúc thử nghiệm, lưu kết quả, chọn biến thể chính thức rồi xóa logic thử nghiệm |
| Ops/kill switch | Tắt nhanh một chức năng khi có sự cố | Có thể cần giữ lại lâu dài; phải có owner, runbook, kiểm thử và đánh giá định kỳ |
| Permission/entitlement flag | Quyết định người dùng hoặc tenant có quyền dùng chức năng | Không xóa như cờ rollout; cần chuyển sang hệ thống authorization/entitlement có nguồn dữ liệu chuẩn |
| Migration flag | Điều khiển việc đọc/ghi hoặc chuyển dữ liệu giữa hai cơ chế | Xóa sau khi migration và xác minh hoàn tất, không còn consumer cũ |
| Configuration flag | Chọn hành vi hoặc tham số vận hành | Xem xét chuyển thành cấu hình chính thức nếu giá trị còn cần điều chỉnh |

Một cờ tạm thời có thể trở thành cờ vận hành lâu dài nếu chức năng cần cơ chế tắt khẩn cấp. Khi đó, không nên xóa chỉ vì tính năng đã phát hành; cần đổi chủ sở hữu, mục đích, tài liệu, kiểm thử và quy trình vận hành cho đúng loại cờ.

Không dùng feature flag thay thế authorization. Nếu người dùng không có quyền truy cập, backend phải kiểm tra quyền ở mọi request liên quan. Một cờ rollout chỉ nên quyết định tính năng đã được cung cấp hay chưa, không phải cơ chế duy nhất bảo vệ dữ liệu hoặc hành động nhạy cảm.

### 4. Metadata cần có để quản lý cờ

Mỗi cờ nên có thông tin đủ để người khác hiểu tại sao nó tồn tại và khi nào cần xử lý:

- Tên cờ ổn định, dễ tìm trong mã và hệ thống quản lý.
- Mục đích và hành vi mà cờ điều khiển.
- Loại cờ: release, experiment, ops, permission, migration hoặc configuration.
- Chủ sở hữu kỹ thuật và nhóm chịu trách nhiệm.
- Ngày tạo, ngày dự kiến hết hạn hoặc ngày review tiếp theo.
- Giá trị mặc định và hành vi khi hệ thống quản lý cờ không truy cập được.
- Môi trường, tenant, cohort hoặc client đang sử dụng.
- Phụ thuộc: service, repository, mobile/web client, job hoặc dashboard.
- Trạng thái hiện tại: planned, active, rollout, stable, cleanup hoặc retired.

Ví dụ metadata khái niệm:

~~~yaml
flag:
  key: orders.new_shipping_calculation
  type: release
  owner: orders-platform
  purpose: Enable the new shipping fee calculation
  created_at: 2026-10-15
  review_by: 2026-12-15
  default: false
  status: stable
  cleanup_issue: DEP-4821
~~~

Đây là ví dụ minh họa, không phải schema bắt buộc của một nhà cung cấp feature management. Ngày và trạng thái cần được cập nhật theo quy trình thực tế. Với cờ điều khiển hành vi quan trọng, nên có liên kết đến quyết định phát hành, dashboard và kế hoạch rollback.

### 5. Điều kiện xác nhận phát hành đã ổn định

Trước khi dọn release flag, nhóm cần có bằng chứng rằng tính năng mới đã trở thành hành vi chính thức và không còn cần rollout có kiểm soát.

Các điều kiện thường cần xác nhận:

- Tính năng đã được bật cho toàn bộ cohort hoặc phạm vi người dùng dự kiến.
- Tất cả region, cluster, tenant và môi trường production liên quan đã được cập nhật.
- Không còn một nhóm client hoặc phiên bản ứng dụng được hỗ trợ cần hành vi cũ.
- Các chỉ số lỗi, latency, saturation và nghiệp vụ đạt guardrail trong cửa sổ quan sát phù hợp.
- Không còn incident hoặc vấn đề mở yêu cầu quay lại hành vi cũ.
- Cửa sổ rollback hoặc thời hạn hỗ trợ phiên bản cũ đã kết thúc, hoặc người chịu trách nhiệm đã chấp nhận rõ rủi ro.
- Dữ liệu, schema, message và API tương thích với việc loại bỏ nhánh cũ.
- Chủ sở hữu cờ và release owner đã thống nhất hành vi mặc định cuối cùng.

Một tính năng có thể ổn định ở web nhưng chưa ổn định ở mobile do client cũ vẫn được hỗ trợ. Một region có thể chưa nhận release vì lịch bảo trì khác. Không nên xóa cờ chỉ dựa trên dashboard của một nhóm người dùng hoặc một cụm triển khai.

Nếu không đủ bằng chứng, giữ cờ ở trạng thái cần xem xét, đặt owner và hạn xử lý mới. Trạng thái không rõ ràng không phải lý do để xóa cờ theo lịch tự động.

### 6. Xác định nhánh mã cũ cần loại bỏ

Trong mã ứng dụng, feature flag thường tạo ra nhánh điều kiện:

~~~typescript
if (flags.newShippingCalculation) {
  return calculateShippingV2(order);
}

return calculateShippingV1(order);
~~~

Sau khi phát hành ổn định, nhóm cần xác nhận phiên bản nào là hành vi chính thức. Nếu V2 được chọn, mã có thể được đơn giản hóa:

~~~typescript
return calculateShippingV2(order);
~~~

Việc dọn dẹp cần tìm toàn bộ nơi tham chiếu đến cờ, không chỉ đoạn if/else đầu tiên:

- Backend service và thư viện dùng chung.
- Web/mobile client và các phiên bản được hỗ trợ.
- Worker, scheduled job, consumer và batch process.
- API gateway, routing policy và remote configuration.
- Test fixture, snapshot, mock, integration test và contract test.
- Dashboard, alert, analytics event và báo cáo có phân nhóm theo cờ.
- Documentation, runbook, feature catalog và hướng dẫn hỗ trợ khách hàng.

Nếu cờ được đọc từ remote configuration, cần xác định ứng dụng còn truy cập key đó ở runtime hay không. Xóa key khỏi dashboard trước khi xóa consumer có thể khiến ứng dụng rơi về default ngoài dự kiến.

### 7. Quy trình dọn feature flag an toàn

Một quy trình có kiểm soát nên thực hiện theo thứ tự:

1. **Kiểm kê cờ:** tìm key, loại cờ, owner, trạng thái, ngày review và mọi nơi tham chiếu.
2. **Xác minh phạm vi:** kiểm tra production, staging, region, tenant, web/mobile version và tác vụ nền.
3. **Xác nhận hành vi đích:** quyết định nhánh nào sẽ trở thành hành vi duy nhất; ghi nhận quyết định và người chịu trách nhiệm.
4. **Đánh giá rollback:** xác định có còn cần giữ đường chạy cũ, thời hạn rollback và các điều kiện dữ liệu/API liên quan.
5. **Loại bỏ điều kiện trong mã:** thay logic hai nhánh bằng hành vi chính thức, xóa hàm hoặc dependency chỉ phục vụ nhánh cũ.
6. **Cập nhật kiểm thử:** xóa test cho hành vi đã bỏ, giữ hoặc bổ sung test cho hành vi chính thức và các trường hợp biên.
7. **Cập nhật cấu hình:** loại key khỏi manifest, environment, remote config và default code sau khi tất cả consumer đã được cập nhật.
8. **Phát hành bản cleanup:** triển khai artifact đã loại cờ theo quy trình bình thường, theo dõi metric và lỗi.
9. **Xóa metadata cờ:** khi không còn consumer và bản cleanup ổn định, archive hoặc xóa cờ khỏi hệ thống quản lý theo chính sách.
10. **Ghi nhận hoàn tất:** cập nhật issue, owner, ngày xóa, release version và bằng chứng xác minh.

Không nên xóa cờ trong control plane trước rồi mới tìm consumer. Trình tự đó có thể khiến một số instance hoặc client cũ đọc giá trị mặc định khác với hành vi đã kiểm thử.

### 8. Chọn giá trị mặc định cuối cùng

Khi bỏ cờ, nhóm cần chuyển hành vi được chọn thành đường chạy mặc định. Không chỉ xóa điều kiện mà quên xử lý default ở nơi khác.

Ví dụ, trước cleanup:

~~~typescript
const enabled = flagClient.getBoolean(
  "orders.new_shipping_calculation",
  false
);

const fee = enabled
  ? calculateShippingV2(order)
  : calculateShippingV1(order);
~~~

Sau khi xác nhận V2 là hành vi chính thức:

~~~typescript
const fee = calculateShippingV2(order);
~~~

Trong quá trình dọn, cần xem xét:

- Giá trị fallback khi SDK không truy cập được flag service.
- Giá trị mặc định trong test và local development.
- Cấu hình ở từng môi trường.
- Logic cache hoặc snapshot của flag SDK.
- Các consumer chạy phiên bản cũ trong thời gian rollout.
- Hành vi của client offline hoặc thiết bị chưa cập nhật remote config.

Nếu default cũ là false nhưng hành vi chính thức là V2, việc xóa key khỏi hệ thống quản lý mà không xóa consumer có thể khiến một số instance quay lại V1. Vì vậy, cần cập nhật consumer và triển khai đồng bộ trước khi xóa key.

### 9. Cập nhật test và giảm tổ hợp trạng thái

Mỗi feature flag tạo thêm các tổ hợp hành vi cần kiểm thử. Với nhiều cờ độc lập, số tổ hợp có thể tăng nhanh. Ví dụ, 8 cờ Boolean có thể tạo tối đa (2^8 = 256) tổ hợp trạng thái, chưa tính môi trường, tenant và phiên bản client.

Sau khi một release flag hết vòng đời:

- Xóa test chỉ kiểm tra nhánh cũ đã bị loại.
- Giữ test cho hành vi mới ở các trường hợp hợp lệ và biên.
- Cập nhật fixture, snapshot và mock để không còn giá trị cờ cũ.
- Cập nhật integration/contract test nếu API hoặc message schema thay đổi.
- Xóa test setup hoặc helper chỉ phục vụ flag.
- Kiểm tra coverage không bị giảm ở logic nghiệp vụ quan trọng.
- Chạy test theo ma trận môi trường và phiên bản client còn được hỗ trợ.

Không nên xóa cả hai nhánh test chỉ vì cờ không còn tồn tại. Hành vi được chọn vẫn cần test như logic thông thường, không còn phụ thuộc vào cơ chế rollout.

### 10. Cẩn trọng với mobile client và hệ thống cập nhật chậm

Web service có thể được triển khai đồng bộ, nhưng mobile app, desktop agent, thiết bị IoT hoặc phần mềm khách hàng có thể tồn tại nhiều phiên bản trong thời gian dài.

Trước khi xóa một flag được đọc ở client:

- Xác định phiên bản tối thiểu còn được hỗ trợ.
- Kiểm tra tỷ lệ adoption và số client vẫn dùng phiên bản cũ.
- Xác định remote config có được cache offline hay không.
- Kiểm tra client cũ có thể gửi request hoặc dữ liệu theo contract cũ không.
- Đánh giá thời gian cần duy trì API compatibility.
- Có kế hoạch ngừng hỗ trợ phiên bản cũ nếu cần.

Nếu client cũ vẫn cần cờ để chọn hành vi, có thể giữ server-side compatibility hoặc giữ key trong một khoảng thời gian có chủ đích. Khi loại bỏ, cần phối hợp thông báo, forced upgrade hoặc sunset policy theo cách sản phẩm hỗ trợ.

Đặc biệt, không nên xóa một API field hoặc schema cũ chỉ vì server đã xóa feature flag. Client cũ có thể vẫn gửi field đó hoặc mong đợi response cũ. Cleanup flag và breaking change API là hai quyết định riêng.

### 11. Xử lý cờ migration và thay đổi dữ liệu

Migration flag thường điều khiển đọc/ghi giữa schema, bảng, storage hoặc dịch vụ cũ và mới. Loại cờ này có thể ảnh hưởng đến tính nhất quán dữ liệu, do đó cần quy trình riêng.

Ví dụ một lần chuyển từ bảng `orders_v1` sang `orders_v2` có thể có các giai đoạn:

1. Thêm schema mới nhưng vẫn giữ schema cũ.
2. Ghi song song hoặc đồng bộ dữ liệu theo quy trình idempotent.
3. Đọc từ nguồn mới cho một cohort và so sánh kết quả.
4. Chuyển toàn bộ traffic đọc sang nguồn mới.
5. Xác minh số lượng, checksum, invariant và độ trễ đồng bộ.
6. Ngừng ghi vào nguồn cũ.
7. Chờ hết thời hạn rollback và xác nhận không còn consumer.
8. Xóa code đọc/ghi cũ, sau đó mới thu hẹp schema hoặc xóa dữ liệu theo chính sách.

Không nên xóa nhánh đọc cũ ngay khi cờ đã chuyển sang V2 nếu dữ liệu chưa được xác minh hoặc backup/restore chưa sẵn sàng. Rollback code có thể không khôi phục được dữ liệu đã chuyển hoặc ghi theo định dạng mới.

Với migration flag, điều kiện cleanup cần có bằng chứng ở cấp dữ liệu, không chỉ dựa trên tỷ lệ traffic hoặc metric HTTP.

### 12. Dọn cờ vận hành và kill switch

Ops flag hoặc kill switch có thể vẫn cần sau khi release ổn định để tắt một tính năng khi xảy ra sự cố. Không nên xóa chúng cùng nhóm với release flag tạm thời.

Một cờ vận hành được giữ lại cần:

- Có owner và nhóm trực chịu trách nhiệm.
- Có runbook giải thích khi nào được bật/tắt.
- Có default an toàn khi flag service không truy cập được.
- Có quyền truy cập giới hạn và audit cho thao tác thay đổi.
- Có test xác minh trạng thái bật/tắt.
- Có cảnh báo nếu cờ bị thay đổi bất thường.
- Được review định kỳ để xác nhận còn cần thiết.

Nếu cờ không còn cần thiết, hãy đánh giá xem chức năng có thể được quản lý bằng circuit breaker, rate limit, cấu hình vận hành hoặc cơ chế phục hồi khác hay không. Xóa cờ sau khi xác nhận không còn quy trình nào phụ thuộc vào nó.

### 13. Dọn Git feature branch sau khi phát hành

Ngoài nhánh điều kiện trong mã nguồn, nhóm cũng cần đóng các Git feature branch đã hoàn thành. Hai khái niệm này khác nhau:

- **Code branch/conditional branch:** nhánh logic trong mã như `if (flag)` chọn giữa hai hành vi.
- **Git branch:** tham chiếu trong repository trỏ đến một commit, ví dụ `feature/new-shipping`.

Sau khi pull request đã được merge và release ổn định, feature branch thường không còn cần cho phát triển tiếp. Dọn branch giúp giảm danh sách branch cũ, tránh người khác tiếp tục commit nhầm vào nhánh đã kết thúc và làm rõ nhánh nào còn hoạt động.

Trước khi xóa Git branch, xác nhận:

- Pull request đã được merge hoặc thay đổi đã được tích hợp theo quy trình chính thức.
- Commit cần phát hành có trong branch đích hoặc đã được xác nhận bằng release tag/commit.
- Không còn pull request, cherry-pick, hotfix hoặc công việc đang phụ thuộc branch.
- Không phải release branch, maintenance branch hoặc branch được chính sách yêu cầu giữ lại.
- Các bản build và bằng chứng release cần thiết đã được lưu.
- Owner hoặc automation có quyền xóa branch theo chính sách repository.

Sau khi xác nhận, có thể xóa branch local và remote theo quy trình của nhóm. Ví dụ Git:

~~~bash
# Liệt kê các branch local đã được merge vào branch hiện tại
git branch --merged

# Xóa local feature branch đã xác nhận hoàn tất
git branch -d feature/new-shipping

# Xóa remote feature branch sau khi xác nhận PR/release
git push origin --delete feature/new-shipping
~~~

Lệnh `git branch -d` từ chối xóa local branch chưa được Git nhận diện là đã merge vào branch hiện tại. Tuy nhiên, với pull request được merge bằng squash hoặc rebase, phép kiểm tra ancestry có thể không nhận ra branch đã được tích hợp. Khi đó, cần xác minh trạng thái pull request và nội dung commit đã được đưa vào branch đích trước khi xóa. Không dùng `-D` chỉ để bỏ qua cảnh báo khi chưa hiểu nguyên nhân.

Xóa remote branch không xóa commit đã nằm trong branch đích hoặc release tag. Tag phát hành và branch bảo trì có chính sách lưu giữ riêng; không xóa chúng như feature branch thông thường. `git fetch --prune` chỉ dọn remote-tracking reference đã biến mất trên máy local, không phải lệnh xóa branch trên server.

### 14. Dọn cấu hình và tài nguyên phụ trợ

Khi code không còn đọc cờ, cần tìm và xử lý các cấu hình liên quan:

- Key trong feature management service hoặc remote config.
- Biến môi trường, manifest, Helm values hoặc deployment template.
- Default value và fallback trong SDK wrapper.
- Rule cohort, percentage rollout và targeting condition.
- Dashboard, alert và query có filter theo flag.
- Analytics event hoặc experiment assignment.
- Test data, mock server, fixture và snapshot.
- Documentation, runbook và support playbook.
- Quyền hoặc secret chỉ được cấp cho hệ thống cũ, nếu có.

Thứ tự an toàn là xác nhận consumer đã được cập nhật, triển khai code cleanup, quan sát sau release, rồi mới archive/xóa cấu hình trung tâm. Với dashboard và dữ liệu phân tích, có thể giữ lại lịch sử kết quả experiment theo chính sách thay vì xóa dữ liệu lịch sử.

### 15. Quy trình cleanup end-to-end

Một đợt cleanup sau phát hành có thể được quản lý như một công việc nhỏ có đầu vào, quyết định và bằng chứng hoàn tất:

1. **Mở cleanup task:** liên kết với release, cờ, owner và ngày hết hạn.
2. **Kiểm kê references:** tìm tất cả consumer trong source, config, test, client, job và hệ thống quan sát.
3. **Xác nhận ổn định:** kiểm tra rollout 100%, guardrail, cohort, môi trường và rollback window.
4. **Chọn hành vi chính thức:** ghi rõ nhánh nào được giữ lại và nhánh nào bị loại.
5. **Review tương thích:** xác minh API, schema, message, client cũ và side effect.
6. **Sửa mã và test:** bỏ điều kiện, xóa dead code, cập nhật test và tài liệu.
7. **Review diff:** xác nhận không vô tình xóa logic nghiệp vụ, quyền truy cập hoặc fallback còn cần.
8. **Phát hành cleanup:** triển khai artifact mới theo quy trình chuẩn và theo dõi.
9. **Dọn cấu hình và Git branch:** xóa flag key sau khi không còn consumer; xóa feature branch đã merge và đủ điều kiện.
10. **Đóng task:** lưu release, commit, ngày xóa, kết quả kiểm tra và owner xác nhận.

Luồng khái niệm:

~~~mermaid
flowchart TD
    A["Release ổn định"] --> B["Kiểm kê feature flag và Git branch"]
    B --> C["Xác minh mọi môi trường và client"]
    C --> D{"Đủ điều kiện cleanup?"}
    D -->|Chưa| E["Giữ cờ, ghi owner và hạn review"]
    D -->|Đủ| F["Chọn hành vi chính thức"]
    F --> G["Xóa nhánh điều kiện và dead code"]
    G --> H["Cập nhật test, config và tài liệu"]
    H --> I["Review và triển khai bản cleanup"]
    I --> J["Theo dõi và xác minh không còn consumer"]
    J --> K["Archive/xóa flag và Git feature branch"]
    K --> L["Ghi nhận hoàn tất"]
~~~

Không phải mọi bước cleanup phải diễn ra trong cùng một pull request. Với hệ thống nhiều repository hoặc client phát hành chậm, có thể chia thành nhiều task nhưng cần giữ liên kết và owner rõ ràng.

### 16. Kiểm tra sau khi xóa cờ

Sau khi triển khai bản cleanup, cần xác nhận:

- Ứng dụng khởi động và readiness đạt.
- Các luồng nghiệp vụ trước đây phụ thuộc cờ vẫn hoạt động.
- Không còn request hoặc log cho thấy ứng dụng đọc key cũ.
- Không có client hoặc job đang dựa vào nhánh đã xóa.
- Metric, alert và dashboard không còn filter sai hoặc mất tín hiệu quan trọng.
- Error rate, latency và kết quả nghiệp vụ không suy giảm.
- Không còn lỗi cấu hình do key bị xóa hoặc default thay đổi.
- Các tác vụ nền và consumer tiếp tục xử lý đúng.
- Git branch đã xóa đúng repository và không ảnh hưởng release/maintenance branch.

Nếu hệ thống hỗ trợ audit hoặc flag usage report, dùng dữ liệu đó để xác nhận key không còn được đọc. Tuy nhiên, usage report có thể không thấy client offline hoặc phiên bản ít hoạt động; cần đối chiếu với chính sách hỗ trợ client và thời gian sống của cache.

### 17. Những nhầm lẫn thường gặp

**Cho rằng bật flag lên 100% là có thể xóa ngay.** Một số region, tenant, client cũ hoặc job định kỳ có thể chưa chuyển. Cần xác minh toàn bộ phạm vi và rollback window.

**Xóa key khỏi flag service trước khi xóa consumer.** Consumer có thể nhận default khác dự kiến và quay về nhánh cũ. Cập nhật code và triển khai trước, sau đó mới xóa key.

**Xóa mọi feature flag sau release.** Kill switch, entitlement hoặc cờ vận hành có thể vẫn cần. Phân loại cờ và chuyển ownership khi cần.

**Chỉ xóa if/else mà không tìm references khác.** Flag có thể còn trong mobile client, worker, test, manifest, dashboard hoặc remote config.

**Xóa nhánh cũ mà không kiểm tra tương thích dữ liệu.** Phiên bản cũ có thể vẫn cần đọc schema hoặc message đã được tạo bởi phiên bản mới. Xác minh migration và cửa sổ rollback.

**Xóa Git branch ngay sau khi tạo release.** Release branch, hotfix branch hoặc branch còn PR phụ thuộc có thể vẫn cần. Kiểm tra trạng thái tích hợp và chính sách giữ branch.

**Dùng force delete để dọn branch nhanh.** Force delete có thể xóa tham chiếu đến commit chưa được tích hợp. Chỉ dùng thao tác mạnh theo quy trình khôi phục đã hiểu rõ và có phê duyệt phù hợp.

**Giữ cờ tạm thời không có hạn review.** Cờ cũ làm tăng số tổ hợp kiểm thử và khiến người vận hành khó biết hành vi nào là chính thức. Mỗi cờ cần owner và ngày xem xét.

### 18. Danh sách kiểm tra dọn cờ và mã nhánh

Trước khi đóng cleanup task, nhóm nên xác nhận:

- [ ] Cờ đã được phân loại đúng và có owner.
- [ ] Tính năng đã ổn định trên toàn bộ môi trường, region và cohort liên quan.
- [ ] Rollback window và yêu cầu hỗ trợ client cũ đã được đánh giá.
- [ ] Hành vi chính thức được xác định và ghi nhận.
- [ ] Tất cả consumer của flag đã được tìm trong source, config, client, job và test.
- [ ] Nhánh điều kiện cũ và dead code đã được loại bỏ an toàn.
- [ ] Test, fixture, snapshot và contract đã được cập nhật.
- [ ] API, schema, message và dữ liệu vẫn tương thích với client/consumer được hỗ trợ.
- [ ] Manifest, environment, remote config và default đã được dọn đúng thứ tự.
- [ ] Ops flag/kill switch còn cần được giữ lại và có runbook phù hợp.
- [ ] Bản cleanup đã được review, build, test và triển khai.
- [ ] Metric sau cleanup không cho thấy suy giảm hoặc consumer còn đọc key cũ.
- [ ] Git feature branch đã được xác minh tích hợp trước khi xóa.
- [ ] Release tag, release/maintenance branch và lịch sử experiment được giữ theo chính sách.
- [ ] Cleanup issue lưu commit, release, ngày hoàn tất và người xác nhận.

### Kết luận

Dọn cờ hết hạn và mã nhánh là bước hoàn tất vòng đời của một release. Trước khi xóa, nhóm cần phân loại cờ, xác nhận tính năng ổn định trên mọi môi trường và client, chọn hành vi chính thức, kiểm tra tương thích dữ liệu rồi loại bỏ các nhánh điều kiện cùng dependency liên quan. Sau khi bản cleanup được triển khai và xác minh không còn consumer, có thể archive/xóa flag key và Git feature branch đã tích hợp theo chính sách. Quy trình này giảm technical debt, thu hẹp số tổ hợp kiểm thử và giúp mã nguồn thể hiện rõ hành vi đang được phát hành.
