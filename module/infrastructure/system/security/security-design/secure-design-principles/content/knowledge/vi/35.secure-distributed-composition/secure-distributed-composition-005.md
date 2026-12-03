# Consistency của security policy

## 1. Vì sao nhất quán chính sách là yêu cầu bảo mật?

Một hệ thống phân tán thường thực thi cùng một mục tiêu bảo mật tại nhiều nơi: API gateway, dịch vụ ứng dụng, policy decision point (PDP), hàng đợi, worker, vùng địa lý và các instance độc lập. Nếu các thành phần đó đang dùng **phiên bản policy hoặc trạng thái quyền khác nhau**, cùng một yêu cầu có thể bị từ chối ở nơi này nhưng được cho phép ở nơi khác.

Giả sử nhân viên vận hành bị thu hồi quyền **invoice:export** lúc 10:00. Vùng A lập tức áp dụng thay đổi; vùng B vẫn giữ policy cũ trong cache đến 10:08. Trong tám phút đó, người dùng có thể đi qua vùng B và xuất hóa đơn dù quyền đã bị thu hồi. Mỗi thành phần có thể xử lý yêu cầu “đúng theo cấu hình của mình”, nhưng **toàn hệ thống đã vi phạm yêu cầu thu hồi quyền**.

Vấn đề này được gọi là **consistency của security policy**: xác định và duy trì mức nhất quán cần thiết giữa chính sách được phê duyệt, dữ liệu thuộc tính/ủy quyền và các quyết định tại mọi điểm thực thi. Nó bao gồm câu hỏi về *độ mới*, *thứ tự thay đổi*, *tính nguyên tử*, *phạm vi hiệu lực*, *thời điểm quyết định* và *hành vi khi không liên lạc được với nguồn tin cậy*.

Trong module **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES**, nhất quán policy liên hệ trực tiếp với các nguyên tắc:

- **Đặc quyền tối thiểu:** quyền đã thu hồi không tiếp tục được chấp nhận ở node có cache cũ.
- **Mặc định an toàn:** khi không xác định được một policy đáng tin còn hiệu lực, thao tác nhạy cảm phải đi theo đường từ chối an toàn.
- **Phòng vệ chiều sâu:** ràng buộc chính sách ở nhiều lớp nhưng tránh để các lớp dùng ngữ nghĩa mâu thuẫn.
- **Xử lý lỗi theo hướng bảo vệ:** mất registry, timeout evaluator, mất kết nối identity store hay phân vùng mạng không tự chuyển thành cho phép.
- **Ranh giới tin cậy:** yêu cầu không được bỏ qua kiểm soát bằng cách đi qua service hoặc vùng khác.
- **Giảm bề mặt tấn công:** hạn chế đường chỉnh policy, số bản sao không quản lý và các fallback dễ bị lạm dụng.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **consistency của phân phối policy** với **consistency của dữ liệu quyết định và quyền người dùng**.
2. Chọn mức nhất quán dựa trên mức tác động: thu hồi quyền nhạy cảm, mở rộng quyền có kiểm soát, policy ít rủi ro.
3. Thiết kế policy version, epoch, lease, cache, propagation và cơ chế từ chối an toàn.
4. Kiểm tra các bất biến xuyên tenant, xuyên dịch vụ và xuyên vùng, kể cả khi mất mạng.
5. Tổ chức rollout, rollback, audit và cảnh báo về độ lệch policy.
6. Kiểm thử khả năng khôi phục và tác động nghiệp vụ mà vẫn giữ ranh giới tin cậy.

## 2. Xác định đúng đối tượng cần nhất quán

Một quyết định phân quyền thực tế có thể được mô hình hóa:

~~~text
Decision = Evaluate(
    PolicyArtifact,
    SubjectAttributes,
    ResourceAttributes,
    Action,
    RequestContext,
    EngineSemantics
)
~~~

Nếu chỉ đồng bộ tệp policy mà không đồng bộ trạng thái quyền của subject, trạng thái tài nguyên hoặc ngữ nghĩa evaluator thì kết quả **allow/deny** vẫn có thể khác nhau.

| Thành phần | Nội dung có thể thay đổi | Dấu hiệu lệch |
| --- | --- | --- |
| **Policy** | Quy tắc allow/deny, điều kiện bắt buộc, ngoại lệ | Vùng A dùng bản 18, vùng B dùng bản 17 |
| **Entitlements** | Vai trò, nhóm, scope, quyền tạm thời | Quyền đã thu hồi nhưng token/cache vẫn chứa scope |
| **Resource attributes** | Tenant chủ sở hữu, classification, trạng thái khóa | Node dùng dữ liệu tài nguyên cũ để cho phép truy cập |
| **Identity assurance** | Session, xác minh bổ sung, trạng thái khóa tài khoản | Session đã bị thu hồi vẫn được chấp nhận |
| **Policy engine** | Cách diễn giải operator, input thiếu và lỗi | Cùng policy nhưng evaluator cho kết quả khác |
| **Clock / expiry** | Thời gian hết hạn, TTL, epoch hiệu lực | Một node áp dụng ngoại lệ quá thời hạn |
| **Enforcement** | Vị trí chặn request trước khi thực hiện hành động | Gateway deny nhưng worker vẫn xử lý đường nội bộ |

### 2.1. Ba tầng nhất quán trong kiến trúc

~~~text
Control plane:        policy authoring -> approval -> registry -> release
                              |                   |
                              v                   v
Distribution plane:      stream/poll -> verified bundle -> cache
                              |                   |
                              v                   v
Data plane:          PEP -> PDP/decision -> resource operation
                              |
                              v
Audit plane:        decision, policy digest, epoch, freshness evidence
~~~

**Control plane** quyết định phiên bản nào được phép hoạt động. **Distribution plane** vận chuyển phiên bản đó tới các node. **Data plane** đánh giá và chặn thao tác thực sự. **Audit plane** lưu đủ bằng chứng để biết mỗi quyết định đã dùng dữ liệu và policy nào. Cả bốn đều phải được quản trị; chỉ có “registry luôn là mới nhất” chưa chứng minh các điểm thực thi đã cập nhật.

### 2.2. PDP và PEP không phải lúc nào cùng một nơi

- **Policy Administration Point (PAP):** nơi quản lý và phê duyệt quy tắc.
- **Policy Decision Point (PDP):** nơi đánh giá yêu cầu và quyết định allow/deny.
- **Policy Enforcement Point (PEP):** nơi thực thi quyết định, chặn hoặc cho phép hành động.
- **Policy Information Point (PIP):** nguồn cung cấp thuộc tính đáng tin cho PDP.

Ví dụ, API gateway là PEP đầu tiên, PDP đặt ở một service tập trung, còn invoice service kiểm tra quyền sở hữu hóa đơn trước khi truy xuất database. Cần biết **điểm nào thực sự có khả năng ngăn tác động**: nếu gateway bỏ qua được bằng một đường nội bộ, nhất quán ở gateway chưa bảo đảm tài nguyên an toàn.

## 3. Mức nhất quán và cách lựa chọn theo rủi ro

Các hệ phân tán không thể giả định mọi bản sao luôn cập nhật tức thì dưới mọi sự cố. Yêu cầu kiến trúc phải nói rõ **mức cũ chấp nhận được** và **điều kiện từ chối khi không đáp ứng**.

| Mô hình | Cam kết cốt lõi | Ứng dụng phù hợp | Rủi ro cần xét |
| --- | --- | --- | --- |
| **Strong/linearizable** tại nguồn quyết định | Các thao tác được sắp thứ tự nhất quán với thời gian thực trong phạm vi đã định | Thu hồi quyền nhạy cảm, thay đổi bất biến toàn cục | Phân vùng có thể buộc từ chối yêu cầu hoặc giảm availability |
| **Bounded staleness** | Bản sao có độ cũ tối đa được quy định và giám sát | Quyền có tác động vừa, cache có lease/TTL | Khoảng cũ vẫn có thể cho phép quyết định đã hết hiệu lực |
| **Eventual consistency** | Nếu ngừng cập nhật và có kết nối trở lại, bản sao cuối cùng có thể hội tụ | Thông tin hiển thị, rule không bảo mật trọng yếu | Không có giới hạn thời gian cụ thể để revocation đạt mọi node |
| **Causal/ordered updates** | Các thay đổi phụ thuộc nhau được quan sát đúng thứ tự trong phạm vi thiết kế | “Thu hồi role” phải tới trước “xóa exception” | Không tự bảo đảm một node luôn thấy bản mới nhất |
| **Snapshot consistency** | Một request đánh giá trên một bộ policy/thuộc tính nhất quán trong phạm vi | Tránh trộn hai nửa cấu hình trong cùng quyết định | Snapshot vẫn có thể cũ so với bản vừa được phát hành |

**Tính nguyên tử của một snapshot khác với độ mới của snapshot đó.** Node có thể đánh giá ổn định và đồng nhất trên bản v15, nhưng bản này vẫn không an toàn nếu quyền đã bị thu hồi ở v16.

### 3.1. Consistency gắn với yêu cầu hành động

| Tình huống | Mục tiêu nhất quán đề xuất | Khi không đạt |
| --- | --- | --- |
| Thu hồi quyền đọc dữ liệu nhạy cảm | Không cho phép thao tác sau điểm hiệu lực đã xác nhận theo hợp đồng | Từ chối hoặc bắt buộc kiểm tra nguồn quyền hiện hành |
| Khóa tài khoản bị nghi chiếm quyền | Thu hồi có kiểm soát độ trễ, ngưỡng rất chặt cho hành động rủi ro cao | Chặn hành động cần bảo vệ khi không có bằng chứng trạng thái hiện hành |
| Bật tính năng ít nhạy cảm | Cho phép rollout theo giai đoạn đã định | Có thể dùng bản cũ nếu không vi phạm invariant |
| Đổi tên hoặc nội dung mô tả policy | Có thể hội tụ dần | Tiếp tục phục vụ nếu quyết định bảo mật không đổi |
| Nâng schema thuộc tính quyền | Phải tương thích và nguyên tử theo từng quyết định | Không suy đoán giá trị mặc định để allow |
| Gỡ một ngoại lệ bảo mật khẩn cấp | Bảo đảm mọi đường thực thi chịu kiểm soát mới | Chặn đường chưa cập nhật hoặc giữ guardrail trung tâm |

Không chọn strong consistency cho mọi loại dữ liệu theo phản xạ: độ trễ và sự cố mạng có thể làm hệ thống kém sẵn sàng. Ngược lại, không dùng eventual consistency cho một hành động cần thu hồi quyền ngay mà không có cơ chế bù trừ.

### 3.2. Xác định thời điểm có hiệu lực

Yêu cầu “thu hồi quyền ngay” chưa đủ cụ thể. Một hợp đồng khả kiểm thử cần nói rõ:

- **Revocation commit:** thay đổi được nguồn quản lý quyền ghi nhận tại thời điểm nào?
- **Effective point:** từ mốc nào các quyết định mới bắt buộc quan sát quyền đã thu hồi?
- **In-flight request:** request đã được phép trước effective point nhưng đang xử lý sẽ hoàn tất hay bị chặn lại?
- **Phạm vi:** toàn bộ vùng, worker, API, consumer hàng đợi và batch job nào?
- **Tình huống mất liên lạc:** node không lấy được bằng chứng hiện hành phải làm gì?
- **Thời hạn tối đa:** nếu chấp nhận stale trong một thời gian, giới hạn cụ thể và cách đo là gì?

Ví dụ, “sau khi thao tác thu hồi thành công, mọi thao tác xuất mới phải kiểm tra entitlement đã cập nhật” là một hợp đồng mạnh; đòi hỏi nguồn quyết định nhất quán hoặc cơ chế chặn tương đương. “Đồng bộ đến tất cả node trong 30 giây” chỉ là giới hạn truyền bản cập nhật, **không tự bảo đảm** mọi request trong 30 giây đó đều bị chặn.

## 4. Bất biến bảo mật trong hệ thống phân tán

**Invariant** là điều kiện phải đúng dù traffic được route vào node, vùng hoặc đường thực thi nào.

Với dịch vụ hóa đơn đa tenant, có thể định nghĩa:

1. Request không bao giờ được đọc tài nguyên của tenant khác nếu không có quyền truy cập xuyên tenant được cấp theo quy trình riêng.
2. Một quyết định allow chỉ hợp lệ khi có bằng chứng subject, resource, action và policy phù hợp.
3. Thiếu thuộc tính tenant hoặc quyền bắt buộc thì kết quả là **deny**, không mặc định thuộc tenant “public”.
4. Khi quyền bị thu hồi theo cơ chế yêu cầu hiệu lực tức thì, không có đường xử lý mới được tiếp tục sử dụng bản quyền cũ.
5. Cùng một lần đánh giá phải dùng policy và schema tương thích, không trộn các nhánh khác revision.
6. Node không được chấp nhận artifact policy đã bị thu hồi hoặc bị hạ cấp trái phép.
7. Quyền khẩn cấp phải có phạm vi, người chịu trách nhiệm, thời hạn hiệu lực và audit.

### 4.1. An toàn đơn điệu khi thu hồi

Trong một số cơ chế thu hồi, cần ràng buộc: **một khi hệ thống đã xác nhận quyền X bị thu hồi, bản cập nhật cũ hơn không thể làm X được cấp lại**. Điều này có thể thực hiện bằng epoch hoặc version tăng đơn điệu tại nguồn có quyền phát hành, kết hợp kiểm tra anti-rollback và trạng thái thu hồi.

Tuy nhiên, quy tắc “deny luôn thắng” giữa mọi policy chưa chắc đúng. Có thể có ngoại lệ hợp lệ, thứ tự ưu tiên nghiệp vụ hoặc quyền mới được phê duyệt. An toàn phải dựa trên **ngữ nghĩa kết hợp policy được định nghĩa chính thức**; không thay phép tổng hợp quyền bằng một quy tắc tự phát.

### 4.2. Quyết định không được vượt quá thời điểm kiểm tra

Một request có thể được allow ở T1, nhưng tại T2 quyền bị thu hồi trước khi ghi dữ liệu ở T3. Đây là khoảng **time-of-check to time-of-use (TOCTOU)**. Với hành động nhạy cảm kéo dài, cần xác định cách kiểm tra quyền sát thao tác, thời hạn hiệu lực của quyết định hoặc cơ chế transaction/lease có bảo đảm phù hợp.

**Ví dụ:** không nên dùng duy nhất một quyết định allow lúc bắt đầu upload để cho phép một job xuất dữ liệu kéo dài hàng giờ. Có thể cần xác minh lại ở lúc job thực thi, trước khi đọc từng phân đoạn nhạy cảm hoặc tại mốc checkpoint đã định. Kiểm tra lại phải dựa vào nguồn có độ mới phù hợp.

## 5. Mô hình đe dọa: policy cũ là đường tấn công

Trong hệ thống nhiều vùng, attacker có thể tìm đường tới nơi kiểm soát yếu hơn dù toàn hệ thống có cùng mục tiêu bảo mật.

| Tình huống | Tác động | Điểm cần kiểm soát |
| --- | --- | --- |
| Route đến node có policy cũ | Quyền đã thu hồi vẫn được chấp nhận | Chặn version cũ ở PEP hoặc kiểm tra trực tuyến |
| Cache entitlement vượt TTL | Role cũ còn hiệu lực | Lease/expiry, kiểm tra epoch hoặc introspection |
| Replay gói policy đã ký nhưng cũ | Hạ cấp về rule dễ bị khai thác | Anti-rollback và danh sách revision bị thu hồi |
| Chỉ gateway cập nhật, worker chưa cập nhật | Đường nội bộ vẫn thực thi quyền cũ | Enforcement tại điểm thao tác và định danh workload |
| Hai vùng cùng sửa policy | Conflict hoặc split brain | Nguồn quyền phát hành rõ ràng, thứ tự commit có kiểm soát |
| Engine hiểu schema khác nhau | Allow/deny không nhất quán | Compatibility checks và activation nguyên tử |
| Thuộc tính tài nguyên stale | Cho phép vì tenant/status trước đây | Version/snapshot tài nguyên hoặc read gần nguồn |
| Lỗi nhận bản mới bị coi là “không thay đổi” | Node tiếp tục bản lỗi thời vô hạn | Giới hạn tuổi bản và cảnh báo freshness |
| Audit thiếu policy digest | Không tái hiện được quyết định | Log ngữ cảnh phiên bản đáng tin |

### 5.1. Không coi chữ ký hợp lệ là quyền sử dụng hiện hành

Chữ ký có thể xác minh rằng artifact từng được phát hành bởi nguồn đáng tin. Nó không chứng minh artifact **vẫn được phép dùng**: một bundle đã ký có thể bị thu hồi vì lỗ hổng. Runtime cần kiểm tra cả digest, phạm vi triển khai, epoch và chính sách chống hạ cấp.

### 5.2. Không tin nhãn phiên bản do client cung cấp

Client không được chọn “policy v1” để nhận kết quả dễ dãi hơn. Trường yêu cầu như **requested_policy_version** nếu có chỉ được dùng cho mục đích hợp lệ có xác minh, không được tự quyết bản policy được thực thi. Cả policy và nguồn thuộc tính nhạy cảm phải được lựa chọn từ control plane có danh tính và quyền được kiểm soát.

## 6. Kiến trúc phân phối policy nhất quán theo phạm vi

Một mô hình tham chiếu có thể gồm policy registry bất biến, bộ quản lý phát hành (release controller), kênh cập nhật được xác thực và PEP/PDP tại mỗi service:

~~~text
 [Policy authors] -> [Review / tests / approval]
                            |
                            v
                  [Immutable registry]
                    digest + signature
                            |
                            v
            [Authorized release controller]
                    epoch / revocation
                     /          \
                    v            v
             [Region A]      [Region B]
              PDP/PEP          PDP/PEP
                 |                |
             [Service A]      [Service B]
                    \           /
                     v         v
               [Protected resources]

    Decision audit: digest + epoch + freshness + boundary
~~~

**Một registry tập trung không đồng nghĩa mọi vùng thực thi cùng version tại mọi thời điểm.** Tính nhất quán thực tế phụ thuộc cơ chế commit, cách phân phối, điều kiện kích hoạt, cache, mạng và nơi chặn thao tác.

### 6.1. Tách artifact, activation và hiệu lực

Ba bước khác nhau:

1. **Publish:** artifact được build, ký, lưu bất biến; chưa chắc được dùng ở production.
2. **Activate:** release controller cấp phép một digest cho môi trường/nhóm node cụ thể.
3. **Enforce:** PEP/PDP thực sự ra quyết định theo artifact đó, với ngữ cảnh và freshness hợp lệ.

Khi rollback, không sửa bytes artifact đã phát hành; tạo **lệnh chuyển assignment** có audit và epoch mới. Artifact cũ chỉ có thể được chọn nếu còn an toàn và được phép. Điều này ngăn attacker đơn giản phát lại một cấu hình cũ để mở quyền.

### 6.2. Bundle nguyên tử

Một policy phức tạp có thể gồm:

- Rule allow/deny và guardrail bắt buộc.
- Lược đồ subject, resource, action, context.
- Bảng mapping role/scope.
- Danh sách ngoại lệ được phê duyệt, thời hạn và owner.
- Metadata engine compatibility và revision.

Nếu runtime tải từng mảnh ở thời điểm khác nhau, nó có thể dùng rule mới với mapping quyền cũ. Nên đóng gói thành **snapshot nhất quán** hoặc thiết kế cơ chế version group rõ ràng; chỉ kích hoạt sau khi tải, xác minh và compile tất cả thành phần thành công.

### 6.3. Nguồn sự thật và quyền phát hành

Các chỉnh sửa policy phải đi qua điểm quản trị có danh tính, phân quyền và lịch sử phát hành. Nếu nhiều admin portal có thể sửa trực tiếp các vùng, có nguy cơ **xung đột phiên bản hoặc vượt qua review**. Cần xác định hệ thống nào có thẩm quyền cho từng loại chính sách; tránh dùng “last writer wins” cho việc mở rộng quyền khi các cập nhật độc lập mâu thuẫn.

## 7. Version, epoch, digest và freshness

Để kiểm soát đồng bộ, các định danh phục vụ những nhiệm vụ khác nhau:

| Trường | Vai trò | Ví dụ minh họa |
| --- | --- | --- |
| **policy_id** | Định danh logic của rule | billing.invoice.read |
| **artifact_digest** | Xác định đúng bytes của gói | sha256:... |
| **release_id** | Nhóm phát hành đã được phê duyệt | rel-2026-12-03-r3 |
| **policy_epoch** | Số thế hệ được tăng tại nguồn có thẩm quyền | 42 |
| **min_allowed_epoch** | Mức thấp nhất một điểm thực thi còn được chấp nhận | 42 |
| **schema_version** | Hợp đồng input/output | 2 |
| **engine_version** | Ngữ nghĩa evaluator | 1.8.2 |
| **lease_expiry** | Hạn bằng chứng trạng thái còn đủ mới | 10:03 UTC |

**Digest** xác định nội dung; **epoch** giúp nhận biết thứ tự thay đổi theo phạm vi mà nguồn phát hành quy định; **lease** giới hạn thời gian một node được phép dựa trên một bản trạng thái. Epoch chỉ có ý nghĩa khi được cấp bởi một nguồn có thẩm quyền và được lưu theo cách ngăn quay lùi trái phép. Nếu có nhiều nguồn cấp epoch không phối hợp, các số tăng riêng lẻ không tạo thứ tự chung.

### 7.1. Ví dụ một release descriptor

Giả định control plane phát hành descriptor được xác thực cho môi trường production:

~~~json
{
  "release_id": "billing-authz-r43",
  "policy_id": "billing.invoice.read",
  "artifact_digest": "sha256:EXAMPLE_DIGEST",
  "policy_epoch": 43,
  "min_allowed_epoch": 43,
  "schema_version": 2,
  "engine_version_range": ">=1.8 <2.0",
  "environment": "production",
  "scope": ["invoice-api", "invoice-export-worker"],
  "issued_at": "2026-12-03T10:00:00Z",
  "lease_expires_at": "2026-12-03T10:02:00Z",
  "reason": "revoke-export-privilege"
}
~~~

ID, digest và thời gian trong ví dụ là giả định. Descriptor phải được **ký/xác thực bằng cơ chế đáng tin**, kiểm tra audience/scope và không do request của người dùng tự cấp. Trường **lease_expires_at** không thể tự bảo đảm yêu cầu thu hồi tức thì: trong thời gian lease còn hạn, một node có thể chưa biết bản thu hồi mới. Chỉ dùng lease cho mức stale đã được chấp nhận hoặc phối hợp với kiểm tra trực tuyến/guardrail.

### 7.2. Version vector khi có nhiều nguồn thuộc tính

Một quyết định có thể dựa vào policy epoch 43, entitlement revision 128 và resource revision 918. Ghi từng revision riêng hữu ích cho điều tra; một con số version policy không đại diện cho tất cả.

~~~text
Decision context:
  policy_epoch:         43
  entitlement_revision: 128
  resource_revision:    918
  engine_version:       1.8.2
~~~

Không ghép ba revision độc lập rồi tự kết luận đó là snapshot nguyên tử. Nếu cần **snapshot nhất quán xuyên nhiều kho**, phải có cơ chế đồng bộ/transaction hoặc bảo đảm ứng dụng cụ thể; nếu không, xác định rõ các cửa sổ sai lệch và kiểm tra lại tại nơi thực thi.

## 8. Push, pull, đồng bộ và xác nhận triển khai

Một policy có thể được chuyển đến các node qua:

- **Push/watch:** control plane thông báo có release mới; node nhận và xác minh. Ưu điểm là cập nhật nhanh; cần xử lý mất kết nối, thông báo đến trễ và reconnect.
- **Pull/poll:** node định kỳ hỏi release controller. Dễ triển khai nhưng tạo khoảng stale theo chu kỳ poll và backoff.
- **Hybrid:** nhận thông báo push để cập nhật sớm, kết hợp pull định kỳ đối chiếu trạng thái và phục hồi khi miss event.
- **Authoritative decision service:** quyết định nhạy cảm yêu cầu hỏi trực tiếp PDP có bảo đảm nhất quán; đánh đổi latency và khả dụng khi mạng lỗi.
- **Guardrail đồng bộ:** một lớp chặn quyền quan trọng được thực thi ở tất cả đường truy cập, trong khi rule nghiệp vụ ít rủi ro có thể triển khai dần.

### 8.1. Trạng thái của một node

Mỗi node nên có các trạng thái có thể quan sát:

~~~text
Discovered -> Downloading -> Verified -> Compiled -> Staged
                                                   |
                                                   v
                                                Active
                                                   |
                                    +--------------+-------------+
                                    |                            |
                                 Expired                     Revoked
                                    |                            |
                                    +------------+---------------+
                                                 |
                                        Deny / Restricted
~~~

Không chuyển thẳng từ **Downloading** sang **Active**. Node chỉ dùng gói đã kiểm tra đúng digest, chữ ký, schema, engine, scope và điều kiện an toàn. Một gói lỗi phải được ghi nhận và có phương án tiếp tục phục vụ hoặc từ chối theo phân loại rủi ro được thiết kế trước.

### 8.2. Xác nhận triển khai khác với cam kết mọi request đều an toàn

Một release controller có thể theo dõi:

~~~text
target_nodes = 200
downloaded   = 200
verified     = 200
activated    = 198
unknown      =   2
~~~

Thống kê “198/200 active” giúp phát hiện lệch phiên bản nhưng **không bảo đảm** hai node còn lại không thể xử lý request. Khi policy mới thu hồi quyền nhạy cảm, hệ thống cần **loại node cũ khỏi đường phục vụ hoặc áp guardrail kiểm tra hiện hành** trước khi tuyên bố yêu cầu revocation đã có hiệu lực đầy đủ.

Đừng dựa vào mỗi heartbeat nếu node có thể mất kết nối điều phối nhưng vẫn nhận traffic. Cần liên hệ giữa trạng thái thực thi, load balancer, worker queue và đường truy cập tài nguyên.

### 8.3. Quorum có ích ở đâu?

Một control plane có thể dùng đồng thuận phân tán/quorum để sắp thứ tự các thao tác phát hành. Điều đó giúp tránh hai nguồn cùng công bố “phiên bản hiện hành” trái nhau trong phạm vi thỏa thuận. Tuy nhiên:

> **Control plane commit theo quorum không tự khiến mọi PEP đã áp dụng policy mới.**

Nếu yêu cầu bảo mật đòi tất cả request mới nhìn thấy revocation, data plane phải kiểm tra phiên bản đủ mới ở lúc thực thi hoặc chặn những node chưa đủ bằng chứng. Trong phân vùng mạng, hệ thống phải lựa chọn có chủ đích giữa tiếp tục phục vụ và giữ điều kiện bảo mật; không thể đồng thời hứa vẫn luôn sẵn sàng và có dữ liệu hiện hành ở mọi vùng không liên lạc.

## 9. Cache, JWT, quyền theo phiên và thu hồi

Độ trễ của policy không chỉ đến từ bản phân phối. **Entitlement cache** và token tự chứa cũng có thể duy trì quyền cũ.

### 9.1. Token còn hiệu lực về mặt chữ ký chưa chắc quyền còn hiệu lực

Một JWT có chữ ký hợp lệ, hạn dùng đến 11:00 và chứa scope **invoice:export** được cấp lúc 09:00. Đến 10:00, admin thu hồi quyền export. Nếu một API chỉ kiểm tra chữ ký và thời hạn JWT mà không kiểm tra thay đổi quyền, API có thể tiếp tục allow đến 11:00.

Các chiến lược:

| Cơ chế | Lợi ích | Giới hạn |
| --- | --- | --- |
| Access token sống ngắn | Giảm khoảng tiếp tục dùng quyền cũ | Vẫn có cửa sổ cho tới khi token hết hạn |
| Token introspection tại nguồn có thẩm quyền | Có thể biết trạng thái thu hồi gần thời điểm quyết định | Tăng phụ thuộc mạng, cần bảo đảm nguồn thực sự nhất quán |
| Session/entitlement epoch | Từ chối token hoặc cache có revision quá cũ | Phải biết revision tối thiểu đủ mới từ nguồn tin cậy |
| Revocation list/push invalidation | Giảm thời gian hội tụ | Nếu mất thông báo, node vẫn cần giới hạn stale và kiểm tra lại |
| Central PDP cho thao tác nhạy cảm | Đơn giản hóa kiểm soát quyết định hiện hành | PDP trở thành thành phần trọng yếu về latency/availability |
| Policy lease có hạn | Chặn dùng cache quá lâu khi mất kết nối | Không chặn ngay được revocation phát sinh trong lease còn hạn |

**Không dùng mỗi JWT expiration hoặc chữ ký để hứa “thu hồi tức thì”.** Muốn bảo đảm mạnh hơn phải kiểm tra một nguồn quyền có tính nhất quán tương ứng hoặc thiết kế cơ chế chặn có hiệu lực tại mọi điểm dùng token.

### 9.2. Cache key và scope chính xác

Nếu cache quyết định allow/deny, khóa cache cần phản ánh đủ các biến ảnh hưởng, chẳng hạn:

~~~text
cache_key = (
  trusted_subject_ref,
  resource_ref,
  action,
  tenant_ref,
  policy_digest,
  entitlement_revision,
  relevant_resource_revision
)
~~~

Đây là sơ đồ ý tưởng, **không phải thuật toán cache hoàn chỉnh**. Context như thời gian, vùng địa lý, device assurance hoặc trạng thái tài nguyên cũng có thể ảnh hưởng. Nếu cache key thiếu một biến quan trọng, kết quả allow của ngữ cảnh A có thể bị tái dùng cho ngữ cảnh B.

Không lưu token, email, nội dung nhạy cảm trong key hiện rõ ở logs/metrics. Dùng định danh nội bộ có quyền phù hợp và TTL cho cache. Trong hệ thống có yêu cầu thu hồi mạnh, có thể **không cache allow** ở đường quan trọng, hoặc chỉ cache theo cơ chế có bằng chứng trạng thái hiện hành và invalidation đáng tin.

### 9.3. Fail closed cần có định nghĩa về phạm vi

“Fail closed” là **từ chối thao tác cần được ủy quyền khi không xác minh được điều kiện**, không phải mặc định tắt toàn bộ mọi dịch vụ trong mọi sự cố.

Ví dụ:

- Chặn **export dữ liệu nhạy cảm** nếu PDP hoặc nguồn revocation cần thiết không truy cập được.
- Vẫn cho phép đọc **thông tin công khai** không cần quyền nhạy cảm nếu hệ thống có đường xử lý độc lập.
- Có thể dùng trang thông báo trạng thái hoặc chế độ read-only đã được phân loại an toàn.
- Không cho phép lỗi nội bộ tự rơi sang nhánh **allow all** để “giữ uptime”.

Thiết kế nên ghi rõ hành động nào bắt buộc kiểm tra online, hành động nào được dùng lease, timeout cho phép và kênh báo sự cố.

## 10. Ví dụ thiết kế điểm ra quyết định có kiểm tra độ mới

Đoạn pseudocode dưới đây thể hiện nguyên tắc, không gắn với thư viện hay giao thức cụ thể. **TrustedFreshnessProof** là kết quả kiểm chứng từ nguồn quản lý được ủy quyền, không nhận từ client và không tự thay thế bảo đảm nhất quán của nguồn đó.

~~~typescript
type Effect = "allow" | "deny";

type Request = {
  subjectRef: string;
  resourceRef: string;
  tenantRef: string;
  action: string;
  highRisk: boolean;
};

type ActivePolicy = {
  digest: string;
  epoch: number;
  schemaVersion: number;
  verified: boolean;
  revoked: boolean;
  scopeMatches: boolean;
};

type TrustedFreshnessProof = {
  authenticated: boolean;
  minRequiredEpoch: number;
  validUntilMs: number;
  scopeMatches: boolean;
  // Nguồn cấp bằng chứng phải đáp ứng consistency contract đã chọn.
};

function deny(reason: string): { effect: Effect; reason: string } {
  return { effect: "deny", reason };
}

async function authorize(
  request: Request,
  policy: ActivePolicy,
  nowMs: number
): Promise<{ effect: Effect; reason: string }> {
  if (!policy.verified || policy.revoked || !policy.scopeMatches) {
    return deny("UNTRUSTED_OR_REVOKED_POLICY");
  }

  // Với hành động có yêu cầu thu hồi chặt, nguồn này phải được
  // truy vấn/kiểm tra theo consistency contract mạnh tương ứng.
  const freshness: TrustedFreshnessProof | null =
    await getTrustedFreshnessProof(request);

  if (!freshness || !freshness.authenticated ||
      !freshness.scopeMatches || nowMs >= freshness.validUntilMs) {
    return deny("FRESHNESS_NOT_VERIFIED");
  }

  if (policy.epoch < freshness.minRequiredEpoch) {
    return deny("POLICY_TOO_OLD");
  }

  // Attributes phải lấy từ các nguồn được xác minh và có độ mới
  // phù hợp với loại thao tác, không lấy trực tiếp từ request do client gửi.
  const trustedInput = await loadTrustedAttributes(request);
  if (!trustedInput || !trustedInput.isFreshEnough) {
    return deny("ATTRIBUTES_NOT_VERIFIED");
  }

  try {
    return evaluatePolicy(policy, trustedInput, request);
  } catch {
    return deny("EVALUATOR_ERROR");
  }
}
~~~

Các hàm **getTrustedFreshnessProof**, **loadTrustedAttributes** và **evaluatePolicy** là interface minh họa. Để bảo đảm thu hồi có hiệu lực tức thì, việc xác nhận epoch cần tương ứng với **nguồn có consistency mạnh** tại thời điểm quyết định, hoặc có guardrail ràng buộc ở điểm thực thi. Nếu getTrustedFreshnessProof chỉ trả lease được cấp vài phút trước, đoạn code trên **chỉ bảo đảm bounded staleness theo lease**, không phải thu hồi tức thì.

Ngoài ra, đây mới là kiểm tra **trước** thao tác. Với ghi dữ liệu hoặc job dài, cần ràng buộc thời điểm đánh giá với thời điểm thực thi: transaction, kiểm tra lại gần thao tác hoặc cơ chế phiên quyền có thời hạn và tính nhất quán đủ mạnh.

### 10.1. Những lỗi cần tránh trong ví dụ

~~~typescript
// Sai: lỗi lấy phiên bản mới bị coi là được phép.
if (!policyServiceAvailable) return { effect: "allow" };

// Sai: version do client yêu cầu quyết định policy nào được dùng.
const policy = registry.get(req.headers["x-policy-version"]);

// Sai: nhầm "không tìm thấy deny" với "đã có bằng chứng allow".
if (denyRules.length === 0) return { effect: "allow" };
~~~

Trong kiến trúc an toàn, **allow** phải là kết quả từ điều kiện cấp quyền đã được xác minh, sử dụng chính sách và dữ liệu có độ mới tương ứng. Thiếu dữ liệu, lỗi evaluator hoặc không xác minh được phạm vi phải có đường xử lý lỗi rõ ràng.

## 11. Rollout và rollback khi nhiều phiên bản cùng tồn tại

Rolling deployment hoặc canary thường làm hai phiên bản policy tồn tại đồng thời. Điều này có thể chấp nhận cho thay đổi ít rủi ro, nhưng cần kiểm soát đối với **thay đổi mở rộng hoặc thu hồi quyền**.

### 11.1. Bốn loại thay đổi và mức độ thận trọng

| Thay đổi | Ảnh hưởng có thể có | Phương án |
| --- | --- | --- |
| Sửa metadata không đổi quyết định | Không đổi allow/deny | Rollout thông thường kèm verify |
| Thu hẹp quyền theo yêu cầu phòng vệ | Policy cũ có thể quá rộng | Bảo vệ mọi đường trước hoặc song song, giới hạn node cũ |
| Mở rộng quyền đã phê duyệt | Policy mới có thêm các trường hợp allow | Test semantic diff, canary có điều kiện, audit |
| Thay schema/engine hoặc nghĩa của input | Kết quả có thể khác do tương thích | Bundle nguyên tử, compatibility matrix, kiểm thử mixed versions |

### 11.2. Shadow evaluation

Ở chế độ shadow, hai phiên bản cùng đánh giá một yêu cầu nhưng chỉ **stable policy** quyết định hành động thật:

~~~text
Trusted request -> Stable PDP ----> Enforced decision
               \ 
                -> Candidate PDP -> Shadow-only decision
                                      |
                                      v
                            Compare allow/deny/errors
~~~

Quan sát quan trọng:

- **Deny → Allow:** quyền được mở rộng; cần liên kết với danh sách thay đổi đã phê duyệt.
- **Allow → Deny:** quyền bị thu hẹp; cần kiểm tra ảnh hưởng người dùng hợp lệ.
- **Error → Allow:** có thể cho thấy lỗi parse/input trước đây bị chuyển thành allow, cần điều tra kỹ.
- **Kết quả không đổi:** vẫn phải test ca hiếm, input đối kháng và hiệu lực revocation.

Shadow không được tạo tác dụng phụ thật hoặc làm lộ dữ liệu nhạy cảm qua hệ thống so sánh. Đánh giá candidate bằng dữ liệu lịch sử cũng không đảm bảo đã bao phủ mọi đường tấn công.

### 11.3. Canary không được duy trì đường yếu đã biết

Giả sử v17 cho phép đọc hóa đơn khác tenant do lỗi; v18 sửa lỗi. Triển khai v18 cho 5% traffic và để 95% còn v17 **không phải** cách vá an toàn nếu attacker vẫn có thể chọn hoặc đi đến v17. Trong trường hợp này, cần chặn đường lỗi ở PEP/guardrail trên toàn bộ phạm vi, hạn chế hoặc loại node yếu khỏi traffic rồi mới hoàn thiện rollout.

Các mức 5%/25%/100% chỉ thích hợp khi điều kiện an toàn cho phép coexistence; không có tỷ lệ canary chuẩn cho mọi policy.

### 11.4. Rollback không đồng nghĩa quay về policy cũ

Nếu v18 gây từ chối sai với người dùng hợp lệ nhưng v17 chứa lỗi bảo mật, rollback về v17 sẽ mở lại lỗ hổng. Các lựa chọn an toàn hơn:

1. Giữ rule chặn ranh giới tenant ở điểm thực thi.
2. Tạm hạn chế chức năng cần quyền nhạy cảm nếu không thể quyết định đúng.
3. Phát hành v19 sửa lỗi nghiệp vụ nhưng vẫn giữ invariant.
4. Nếu thật sự dùng lại bytes của v17, phải có **release mới được phê duyệt** với epoch cao hơn và chứng minh nội dung vẫn an toàn trong phạm vi được phép.

Không cho node tự hạ cấp vì không tải được bản mới. Hành vi đó có thể trở thành đường tấn công replay/downgrade.

## 12. Split brain, phân vùng mạng và lựa chọn ưu tiên

Trong hệ nhiều vùng, có thể xảy ra phân vùng làm vùng A không thấy vùng B. Cùng lúc, một admin thu hồi quyền ở nguồn quản trị. Nếu B vẫn nhận request, hệ thống phải quyết định:

~~~text
                  [Authorized control plane]
                             |
                Network partition at 10:00
                          /       \
                         v         X
                    [Region A]  [Region B]
                      epoch 30    epoch 29
                         |           |
                        PEP         PEP
~~~

Với **hành động yêu cầu policy hiện hành**, Region B không có bằng chứng đầy đủ để tiếp tục allow và nên từ chối/chuyển request qua đường có thể kiểm tra phù hợp. Với **hành động được cho phép stale tối đa một thời gian**, B có thể dùng bản đã được xác minh **chỉ trong giới hạn lease/hợp đồng** rồi phải chuyển sang trạng thái hạn chế.

### 12.1. Không dùng đồng hồ địa phương làm nguồn chân lý duy nhất

Node có thể lệch thời gian; lease có thể bị hiểu sai nếu đồng hồ nhảy lùi. Cần dùng clock và cơ chế đo thời gian phù hợp, xem xét clock skew, xác thực thời điểm cấp bằng chứng và giới hạn thời hạn. Với revocation nhạy cảm, không dựa đơn độc vào client timestamp hoặc một TTL được so với đồng hồ không đáng tin.

### 12.2. Hệ thống xử lý hàng đợi và batch job

Một job được tạo ở T1 theo quyền cũ nhưng chạy ở T2 sau khi đã bị thu hồi. Nếu worker chỉ tin “đã kiểm tra lúc enqueue”, job có thể thực thi quyền hết hiệu lực.

Kiểm soát cần có:

- Xác thực danh tính nguồn enqueue và tính toàn vẹn payload.
- Kiểm tra **quyền hiện hành tại thời điểm job thực thi**, theo hành động và tài nguyên.
- Không lấy version từ message do client chỉ định để chọn policy cũ.
- Gắn tenant, mục đích và phạm vi quyền vào request đáng tin.
- Kiểm tra lại khi job được retry, chuyển queue hoặc chạy sau thời hạn.
- Dùng idempotency và điều kiện ghi có kiểm soát để tránh nhân đôi tác động sau retry.

Nếu việc thực thi cần bảo đảm mạnh qua nhiều bước, phải thiết kế transaction/checkpoint phù hợp thay vì chỉ kiểm tra đầu job.

### 12.3. “Availability trước” chỉ đúng với phạm vi đã phân loại

Đối với endpoint public đọc nội dung công khai, lỗi phân phối policy có thể không yêu cầu chặn toàn bộ API. Với thao tác xuất hồ sơ khách hàng hoặc chuyển tiền, hệ thống có thể phải chấp nhận tạm gián đoạn để giữ invariant. Quyết định thuộc về **mô hình đe dọa và mức bảo đảm** được định nghĩa trước, không nên để fallback chung chọn theo sự tiện lợi của từng service.

## 13. Quan sát độ lệch chính sách và kiểm toán quyết định

Không thể vận hành consistency chỉ bằng niềm tin rằng “event đã gửi thành công”. Cần telemetry và điều kiện cảnh báo có chủ sở hữu.

| Nhóm giám sát | Tín hiệu nên đo | Ý nghĩa |
| --- | --- | --- |
| **Propagation** | Thời gian từ publish/activate đến từng node xác nhận | Biết độ trễ hội tụ |
| **Active version** | Số node theo policy digest/epoch | Tìm node stale hoặc bất thường |
| **Freshness** | Tuổi lease, số lần lấy proof thất bại | Phát hiện vượt giới hạn stale |
| **Decision mismatch** | Tỷ lệ allow/deny khác nhau giữa stable/candidate | Đánh giá thay đổi ngữ nghĩa |
| **Authorization failures** | Lỗi evaluator, input thiếu, policy invalid | Không biến lỗi thành allow |
| **Revocation** | Thời gian từ commit đến khi mọi đường cần thiết chặn quyền | Kiểm chứng SLA/contract |
| **Routing** | Request còn đến node chưa đủ phiên bản | Phát hiện lỗ hổng rollout |
| **Audit coverage** | Tỷ lệ quyết định có digest, epoch, reason, boundary | Khả năng điều tra |

### 13.1. Bản ghi quyết định tối thiểu

Ví dụ JSON với giá trị giả định:

~~~json
{
  "decision_id": "dec-5102",
  "timestamp": "2026-12-03T10:01:18Z",
  "service": "invoice-export-worker",
  "environment": "production",
  "region": "region-b",
  "boundary_id": "worker-to-sensitive-storage",
  "policy_id": "billing.invoice.export",
  "policy_digest": "sha256:EXAMPLE_DIGEST",
  "policy_epoch": 43,
  "entitlement_revision": 128,
  "schema_version": 2,
  "effect": "deny",
  "reason_code": "ENTITLEMENT_REVOKED",
  "freshness_proof": "verified-online"
}
~~~

Nên lưu đủ bằng chứng để biết **ai/quyền nào** được kiểm tra theo cách có kiểm soát; tránh đưa token, PII hoặc toàn bộ payload nhạy cảm vào log. Định danh subject/resource có thể được liên kết qua hệ thống điều tra RBAC, retention và audit riêng.

### 13.2. Alert khi mức độ stale vượt giới hạn

Ví dụ một alert phải nói:

> “P1 | production | invoice-export-worker | 3 worker ở Region B chưa xác nhận policy epoch 43 sau ngưỡng được phê duyệt; queue vẫn có 140 job chờ; hành động export đang bị từ chối an toàn. Owner: Identity + Invoice On-call. Runbook: kiểm tra release controller, tình trạng node và routing; chỉ mở lại khi xác nhận epoch/freshness.”

Thông điệp này phân biệt rõ **giảm khả dụng có kiểm soát** với **lỗ hổng cho phép trái phép**. Nếu phát hiện node cũ vẫn thực hiện export, mức độ có thể cao hơn do invariant đã bị vi phạm.

### 13.3. Alert không thay thế enforcement

Phát hiện stale sau 5 phút và gọi on-call không đủ nếu yêu cầu bảo mật không cho phép 5 phút dùng quyền cũ. Cảnh báo giúp phát hiện và ứng cứu; **điểm thực thi** vẫn cần kiểm tra phiên bản/độ mới hoặc chặn quyền trong khoảng thiếu dữ liệu.

## 14. Case study: thu hồi quyền xuất dữ liệu xuyên vùng

### 14.1. Bối cảnh và yêu cầu

Một nền tảng SaaS có hai vùng A và B. Nhân viên hỗ trợ được cấp quyền xuất bản kê khách hàng theo từng tenant, nhưng quyền đó có thể bị thu hồi khi phát hiện tài khoản bị xâm nhập. Dịch vụ nhận request tại API Gateway, xử lý qua Invoice API và có thể đẩy job đến export-worker.

Hệ thống hiện tại dùng JWT sống 60 phút, cache entitlement 10 phút và một event bus để cập nhật policy. Vùng B đôi khi mất kết nối 2–3 phút. Khi admin ấn “Revoke export”, giao diện báo thành công ngay sau khi database quyền được cập nhật.

**Bất biến cần đáp ứng:** sau khi thao tác thu hồi được xác nhận thành công theo hợp đồng, một hành động xuất dữ liệu nhạy cảm mới của chủ thể đó không thể được cho phép trên bất kỳ đường thực thi nào. Đây là yêu cầu mạnh, không thể chỉ thực hiện bằng cache 10 phút hoặc event bus eventual consistency.

### 14.2. Chuỗi sự kiện khi thiết kế chưa đầy đủ

| Thời điểm | Sự kiện | Rủi ro |
| --- | --- | --- |
| 09:58 | User được cấp JWT có scope export, hết hạn lúc 10:58 | Scope có thể được kiểm tra không kèm trạng thái hiện hành |
| 10:00 | Admin thu hồi quyền export ở nguồn danh tính | Nguồn đã biết trạng thái mới |
| 10:00:01 | Region A nhận event, làm mới cache | A bắt đầu deny |
| 10:00:05 | Region B bị phân vùng mạng, chưa nhận event | B vẫn có entitlement cũ |
| 10:01 | API B nhận request export có JWT còn hạn | Nếu chỉ đọc JWT/cache, B có thể allow |
| 10:03 | B reconnect và nhận bản cập nhật | Lỗ hổng đã tồn tại tới khi hội tụ |

Mặc dù event bus hoạt động đúng theo cơ chế eventual, hệ thống **không đạt bất biến**. Không thể giải quyết chỉ bằng cách đổi chu kỳ poll từ 10 phút xuống 30 giây: một phân vùng mạng vẫn có thể dài hơn ngưỡng.

### 14.3. Thiết kế lại có kiểm chứng

Đặt đường quyết định export ở một điểm thực thi không thể bỏ qua:

1. **Định nghĩa hợp đồng:** trạng thái “đã thu hồi thành công” chỉ được xác nhận khi cơ chế bảo vệ dành cho các request mới đã sẵn sàng; hệ thống phải nói rõ cách xử lý request đang chạy.
2. **Nguồn revocation đáng tin:** quản lý revision/epoch có thứ tự và kiểm tra danh tính quản trị, có audit cho mỗi thay đổi.
3. **Authoritative check ở đường export:** tại thời điểm thực thi, worker/API hỏi nguồn quyền hiện hành có bảo đảm mạnh tương ứng; token còn hạn không được tự quyết định quyền xuất.
4. **Chặn khi không xác minh được:** nếu Region B mất đường tới nguồn quyết định và không có cơ chế chứng minh hiệu lực tương đương, worker không thực hiện export; có thể giữ job trong queue với trạng thái chờ phù hợp.
5. **Không bỏ qua qua đường nội bộ:** mọi entry point xuất dữ liệu, bao gồm batch retry và admin tool, đều đi qua policy enforcement.
6. **Dữ liệu bất biến và transaction:** resource tenant được kiểm tra từ nguồn đáng tin; điều kiện quyền được gắn với thao tác truy cập/ghi cần thiết để tránh TOCTOU.
7. **Audit và recovery:** lưu revision/digest/reason của quyết định, đo số job bị chặn và xác minh quyền hiện hành trước khi retry.

Nếu kiến trúc bắt buộc phục vụ offline, cần **thay đổi hợp đồng thu hồi** thành một giới hạn stale chấp nhận được và công bố cửa sổ rủi ro. Không thể đồng thời hứa “thu hồi ngay sau commit” và “vùng mất mạng vẫn dùng cache allow bất kể trạng thái” nếu thiếu cơ chế khác bảo đảm an toàn.

### 14.4. Kết quả kỳ vọng khi mất vùng

| Thành phần | Region A | Region B |
| --- | --- | --- |
| Entitlement nguồn | Revoked | Không thể xác minh trạng thái mới |
| Yêu cầu export mới | Deny | Deny hoặc tạm hoãn, theo hợp đồng |
| Yêu cầu đọc dữ liệu public | Vẫn phục vụ | Có thể tiếp tục nếu độc lập với quyền nhạy cảm |
| Job đã enqueue trước khi revoke | Kiểm tra lại lúc thực thi | Chờ kiểm tra lại; không dựa vào quyền lúc enqueue |
| Audit | Có phiên bản và lý do deny | Có lý do FRESHNESS_UNAVAILABLE hoặc trạng thái tương đương |

Sau khi mạng phục hồi, hệ thống cần xác minh Region B đã lấy được trạng thái mới và xử lý job theo **quyền hiện tại**, thay vì tự phát lại hàng đợi với trạng thái allow được lưu từ trước.

### 14.5. Trường hợp khó: quyền đã allow trước thời điểm thu hồi

Một job xuất lớn đã bắt đầu ở 09:59 và đang ghi dữ liệu lúc 10:00. Để bảo đảm không có bản xuất tiếp tục sau khi revoke, hệ thống cần hỗ trợ hủy job/checkpoint hoặc xác minh lại quyền tại mốc phù hợp. Nếu nghiệp vụ cho phép job đã bắt đầu hoàn tất, phải ghi rõ đây là **ngoại lệ của hợp đồng hiệu lực**, với rủi ro và quy trình đã phê duyệt. Không ngầm coi thời điểm enqueue là ranh giới pháp lý hoặc bảo mật của mọi tác vụ dài.

## 15. Kiểm thử nhất quán policy bằng fault injection

Vì sai lệch chỉ thường xuất hiện khi có độ trễ, mất mạng hoặc nhiều bản chạy đồng thời, test một instance trong môi trường bình thường là chưa đủ.

### 15.1. Ma trận kiểm thử

| Kịch bản | Thao tác thử | Kết quả mong đợi |
| --- | --- | --- |
| Hai vùng cùng phiên bản | Gửi request hợp lệ và không hợp lệ tới từng vùng | Cùng áp dụng invariant và lý do quyết định có thể giải thích |
| Một vùng bị trễ cập nhật | Giữ node ở epoch cũ, revoke quyền ở nguồn | Hành động nhạy cảm không được allow trái hợp đồng |
| Event bị mất/lặp/đảo thứ tự | Bỏ một notification rồi gửi lại theo thứ tự khác | Node không kích hoạt bản bị thu hồi hoặc hạ cấp |
| Registry không truy cập được | Ngắt đường tải policy mới | Node không dùng gói chưa xác minh; áp chế độ an toàn theo hợp đồng |
| Chữ ký sai hoặc digest không khớp | Cung cấp artifact bị thay đổi | Từ chối kích hoạt và phát tín hiệu integrity |
| PDP timeout | Gửi request xuất nhạy cảm khi evaluator không phản hồi | Deny/tạm hoãn có lý do; không fallback allow |
| Attribute store stale | Thay đổi role/tenant rồi dùng cached claim cũ | Không allow trái bất biến |
| Clock skew | Cho một node lệch đồng hồ | Lease/expiry không được kéo dài trái giới hạn |
| Mixed engine versions | Cùng policy nhưng evaluator v1/v2 | Không hoạt động nếu chưa chứng minh tương thích; hoặc kết quả phù hợp contract |
| Queue retry sau revoke | Enqueue trước, xử lý sau khi thu hồi | Worker kiểm tra quyền tại thời điểm xử lý |
| Canary có bản yếu | Route cố ý vào nhóm cũ | Không có đường bypass bảo vệ đã bắt buộc |
| Rollback về bản cũ có lỗ hổng | Gửi yêu cầu downgrade | Release controller/runtime chặn hoặc giữ guardrail |
| Sự cố audit | Tắt một collector log | Phát hiện mất bằng chứng; không tự coi thiếu log là an toàn |

### 15.2. Thử một bất biến bằng mô hình trạng thái

Có thể mô hình hóa một thuộc tính cần giữ:

~~~text
For every sensitive export operation O:
    if revocation_effective(subject, O.action_time):
        O.must_not_be_authorized_by_stale_entitlement

For every decision D:
    D.allow implies policy_verified
                AND trusted_attributes_valid
                AND freshness_contract_satisfied
                AND tenant_boundary_respected
~~~

Đây là **đặc tả tính chất**, không phải cú pháp một công cụ kiểm thử cụ thể. Khi biến thành kiểm thử, cần mô phỏng commit, delay, partition, reconnect, retry và concurrent requests; đối chiếu trên **kết quả thao tác ở tài nguyên**, không chỉ log của PDP.

### 15.3. Kiểm tra ngưỡng hội tụ

Nếu một loại policy cho phép bounded staleness tối đa 60 giây, nên đo riêng:

- Thời điểm thay đổi được commit ở control plane.
- Thời điểm node biết có bản mới.
- Thời điểm node xác minh và kích hoạt bản.
- Thời điểm node ngừng chấp nhận bản cũ.
- Thời điểm điểm thực thi thực sự từ chối request trái policy.

Chỉ báo **P99 propagation 12 giây** không chứng minh **mọi node** đều hội tụ trong 60 giây: các node lỗi hiếm có thể không nằm trong phần trăm được đo. Nếu hợp đồng là **giới hạn tối đa**, phải có cơ chế chặn node không đạt sau hạn, cảnh báo và audit các trường hợp ngoại lệ.

## 16. Sai lầm phổ biến và cách sửa

| Anti-pattern | Hậu quả | Thiết kế cải thiện |
| --- | --- | --- |
| “Đã ghi policy ở database nên toàn hệ thống đã cập nhật” | Bỏ qua độ trễ cache và điểm thực thi | Ghi rõ publish/activate/enforce, đo trạng thái từng node |
| Chỉ dùng JWT còn hạn để quyết định quyền | Revocation không có hiệu lực trước token expiry | Introspection/epoch/kiểm tra trực tuyến cho thao tác cần thiết |
| Dùng mỗi TTL để bảo đảm thu hồi ngay | Vẫn có cửa sổ stale | Cập nhật hợp đồng hoặc thêm enforcement mạnh |
| Dùng signed policy cũ vô thời hạn khi offline | Duy trì rule đã bị thu hồi | Giới hạn freshness, trạng thái deny/restricted và anti-rollback |
| Gateway deny nhưng worker không kiểm tra | Đường nội bộ bypass | Enforcement gần tài nguyên và trên đường async |
| Đồng bộ rule nhưng không đồng bộ role và resource | Kết quả phân quyền vẫn mâu thuẫn | Version/kiểm soát freshness ở mọi nguồn thuộc tính cần thiết |
| Xem quorum publish là mọi node đã cập nhật | Node ngoài quorum vẫn xử lý request | Theo dõi activation và chặn node chưa đủ điều kiện |
| Rollback khi mất registry mà không kiểm tra bản cũ | Mở lại lỗ hổng đã chặn | Chỉ dùng release được phép và có epoch/provenance |
| “Deny wins” cho mọi conflict mà không hiểu policy | Từ chối sai hoặc bỏ qua ngoại lệ hợp lệ | Ngữ nghĩa conflict rõ, version nguyên tử, review thay đổi |
| Canary sửa lỗ hổng cho 5% traffic | 95% còn đường tấn công | Guardrail toàn phạm vi hoặc chặn đường yếu trước rollout |
| Log chỉ có policy name | Không tái dựng được bản chính xác | Ghi digest, epoch, schema, engine và context an toàn |
| Thất bại lấy dữ liệu được coi là không có quyền đặc biệt | Có thể mất ngữ nghĩa điều tra và xử lý | Reason code rõ, deny an toàn, alert đúng mức |

## 17. Checklist kiến trúc và câu hỏi thực hành

### 17.1. Checklist trước khi phê duyệt thiết kế

- [ ] Đã xác định các bất biến bảo mật theo hành động, tenant, tài nguyên và môi trường.
- [ ] Đã liệt kê PEP/PDP/PIP, worker, queue và đường admin có thể thực thi hành động.
- [ ] Đã phân loại hành động cần strong/online check và hành động chấp nhận bounded/eventual consistency.
- [ ] Đã mô tả thời điểm có hiệu lực của thu hồi, phạm vi và cách xử lý request in-flight.
- [ ] Policy artifact có digest bất biến, nguồn phát hành đáng tin và phạm vi triển khai.
- [ ] Epoch/anti-rollback có nguồn cấp có thẩm quyền và quy tắc thu hồi rõ.
- [ ] Schema, engine và policy được kích hoạt nguyên tử hoặc có hợp đồng tương thích được kiểm thử.
- [ ] Trạng thái entitlement, resource và session có freshness theo yêu cầu.
- [ ] Cache/token không được dùng ngoài giới hạn hiệu lực đã phê duyệt.
- [ ] Mất PDP, registry hoặc mạng có đường deny/restricted phù hợp cho thao tác nhạy cảm.
- [ ] Node chưa cập nhật không thể được route vào đường gây vi phạm invariant.
- [ ] Có kiểm tra quyền tại thời điểm xử lý job và xử lý race/TOCTOU cho tác vụ dài.
- [ ] Rollback không tái kích hoạt bản policy hoặc quyền đã bị thu hồi.
- [ ] Audit có digest/epoch/freshness/reason, không chứa secrets hoặc dữ liệu cá nhân không cần thiết.
- [ ] Đã fault-inject partition, event loss, stale cache, mixed version và queue retry.
- [ ] Alert có owner, ngưỡng đo được, runbook và hành động giảm thiểu an toàn.

### 17.2. Bài tập A — Chọn mức nhất quán

Một ứng dụng có ba policy:

1. Người dùng chỉ được xem bài viết công khai khi một cờ hiển thị đã được bật.
2. Tài khoản bị khóa sau khi phát hiện chiếm quyền không được chuyển tiền.
3. Nhân viên chăm sóc khách hàng bị thu hồi quyền tải dữ liệu khách hàng.

Với từng policy, hãy xác định **mức staleness chấp nhận được**, **điểm ra quyết định**, **cơ chế đồng bộ**, **hành vi khi mất nguồn quyền** và **thử nghiệm khi phân vùng mạng**.

**Gợi ý:** (1) có thể chấp nhận hội tụ tùy yêu cầu sản phẩm; (2) và (3) liên quan rủi ro bảo mật lớn, cần kiểm soát quyền hiện hành hoặc chặn thao tác khi không xác minh được.

### 17.3. Bài tập B — Phân tích cache và token

Một JWT chứa role **report_admin**, hết hạn trong 45 phút; entitlement cache tại gateway có TTL 5 phút. Admin thu hồi role vào 14:00. Worker xuất báo cáo không kiểm tra lại quyền vì “gateway đã xác thực”.

Hãy trả lời:

- Khoảng thời gian nào quyền cũ có thể còn được chấp nhận trong thiết kế hiện tại?
- Vì sao token expiry không đủ để bảo đảm thu hồi tại 14:00?
- Nếu gateway đã cập nhật nhưng worker chạy job enqueue từ 13:59, điều gì vẫn có thể xảy ra?
- Cần bổ sung kiểm tra nào ở API, worker và nguồn revocation?
- Cần những trường audit nào để xác định có export sau thời điểm thu hồi?

### 17.4. Bài tập C — Thiết kế hành vi khi split brain

Hai vùng nhận request độc lập. Control plane chỉ đạt được Region A sau khi phát hành epoch 53 chặn truy cập một tài nguyên nhạy cảm. Region B vẫn ở epoch 52 và có thể tiếp tục phục vụ internet.

Thiết kế phương án thỏa invariant không cho phép truy cập tài nguyên đó. Cần mô tả:

1. Điểm nhận yêu cầu có biết bản tối thiểu phải dùng không?
2. Cơ chế nào ngăn B dùng policy cũ khi không nhận được epoch 53?
3. Có thể chặn/định tuyến traffic hoặc áp kiểm tra có tính nhất quán mạnh tại tài nguyên không?
4. Khi B reconnect, áp bản mới, xử lý queue và xác minh audit như thế nào?
5. Nếu chấp nhận giảm availability, trải nghiệm và thông báo lỗi cần được thiết kế ra sao?

**Tiêu chí đạt:** không suy rằng chỉ cần event push là B sẽ tự biết revocation, không biến timeout thành allow, và giải thích rõ ranh giới bảo đảm trong thời gian mất mạng.

### 17.5. Bài tập D — Review một rollout

Một đề xuất release ghi:

~~~text
Policy v12 -> v13
Rollout: 5% -> 25% -> 100%
Observation: HTTP 5xx không tăng
Rollback: luôn quay lại v12 nếu lỗi
Cache: 10 phút
Audit: chỉ ghi tên policy
~~~

Hãy chỉ ra ít nhất **sáu lỗ hổng trong kế hoạch đánh giá**, đề xuất semantic diff, bài test đối kháng, chỉ số độ lệch phiên bản, guardrail, điều kiện dừng và rollback an toàn. Phải phân biệt rõ trường hợp v13 **thu hẹp quyền để vá lỗ hổng** với trường hợp chỉ thay đổi tính năng thông thường.

## 18. Tổng kết

**Consistency của security policy** là khả năng bảo đảm các quyết định bảo mật trên nhiều service, vùng và luồng bất đồng bộ vẫn giữ đúng bất biến đã thỏa thuận. Muốn đạt mục tiêu này cần quản lý cùng lúc **phiên bản policy, độ mới của quyền và thuộc tính, trạng thái cache, thời điểm thực thi, lỗi mạng và bằng chứng vận hành**.

Một hệ thống có thể chọn eventual consistency cho một số cấu hình và consistency mạnh cho những quyền nhạy cảm. Điều quan trọng là ghi rõ **cửa sổ lệch được chấp nhận**, đo được chúng và bảo đảm request không thể dùng đường cũ để vượt trust boundary. Khi không thể xác minh điều kiện cấp quyền, thiết kế an toàn phải đưa ra hành vi có chủ đích, thay vì để mỗi dịch vụ tự quyết theo cách thuận tiện.

Trước khi phát hành một thay đổi policy, hãy luôn hỏi: **“Nếu một vùng, worker hoặc token vẫn giữ trạng thái cũ, chúng còn có thể thực hiện hành động mà chúng ta vừa thu hồi hay không?”** Câu trả lời cần được chứng minh bằng kiến trúc enforcement, thử nghiệm dưới sự cố và audit quyết định thực tế.
