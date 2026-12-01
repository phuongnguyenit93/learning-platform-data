# Kết hợp A/B testing với Canary hoặc feature flag đúng vai trò

## 1. Hai mục tiêu khác nhau cần được phối hợp

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, bạn học cách so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. A/B testing, Canary và feature flag đều có thể điều khiển nhóm người dùng tiếp xúc với hành vi mới, nhưng chúng trả lời những câu hỏi khác nhau.

- **Canary** giúp giới hạn rủi ro khi đưa một bản phát hành mới vào môi trường thật. Nhóm tăng dần lượng traffic tới phiên bản mới và quan sát lỗi, latency, tài nguyên, dữ liệu cùng các chỉ số nghiệp vụ an toàn.
- **A/B testing** giúp đo tác động của một thay đổi sản phẩm bằng cách so sánh các biến thể trên những nhóm được phân bổ có kiểm soát. Mục tiêu là ước lượng tác động nhân quả lên một chỉ số đã xác định.
- **Feature flag** là cơ chế bật/tắt hoặc chọn hành vi theo môi trường, người dùng, tenant hay cohort. Nó có thể hỗ trợ Canary và A/B assignment, nhưng bản thân flag không tạo ra một thí nghiệm có thiết kế thống kê hợp lệ.

Nếu dùng nhầm vai trò, nhóm có thể kết luận một biến thể sản phẩm tốt chỉ vì phiên bản mới được route đến nhóm người dùng khác, hoặc có thể đưa một bản phát hành chưa ổn định tới quá nhiều người vì dashboard A/B cho thấy conversion tăng. Cần tách quyết định **release có an toàn không?** khỏi quyết định **thay đổi sản phẩm có hiệu quả không?**

Sau bài học, bạn có thể chọn cách kết hợp A/B testing với Canary và feature flag, xác định đơn vị randomization, thiết kế cohort, chọn guardrail và metric mục tiêu, tránh confounding, đọc kết quả đúng cách và lên kế hoạch mở rộng hoặc rollback.

## 2. Phân biệt vai trò của Canary, A/B testing và feature flag

| Cơ chế | Câu hỏi chính | Đơn vị điều khiển thường gặp | Kết quả cần quan sát |
| --- | --- | --- | --- |
| Canary | Bản phát hành mới có an toàn và ổn định khi nhận traffic thật không? | Request, user, tenant, region hoặc tỷ lệ traffic | 5xx, latency, crash, saturation, lỗi nghiệp vụ, tác động dependency |
| A/B testing | Biến thể A hay B tạo ra kết quả sản phẩm tốt hơn? | User, account, tenant, household hoặc đơn vị randomization đã chọn | Conversion, retention, doanh thu, thời gian hoàn thành, guardrail |
| Feature flag | Ai được bật hành vi nào, ở môi trường và thời điểm nào? | User, tenant, cohort, environment, rule | Assignment, exposure, trạng thái bật/tắt, audit và fallback |

Một feature flag có thể dùng để gán người dùng vào A hoặc B. Tuy nhiên, để kết quả A/B có ý nghĩa, cần assignment ổn định, randomization đúng đơn vị, event exposure chính xác, metric được định nghĩa trước và phân tích thống kê phù hợp.

Canary thường dùng metric vận hành để quyết định tăng traffic. A/B testing dùng metric sản phẩm để so sánh biến thể. Hai nhóm metric có thể cùng tồn tại, nhưng không nên gộp thành một điểm số duy nhất khiến lỗi an toàn bị bù trừ bởi conversion tốt.

## 3. Mô hình phối hợp khuyến nghị

Một lộ trình dễ vận hành là kiểm tra an toàn của bản phát hành trước, sau đó đánh giá tác động sản phẩm:

```mermaid
flowchart TD
    A[Build và kiểm thử v2] --> B[Deploy v2, flag mặc định OFF]
    B --> C[Smoke test / shadow nếu phù hợp]
    C --> D[Canary release: một cohort nhỏ chạy code v2]
    D --> E{Guardrail release đạt?}
    E -->|Không| F[Pause hoặc rollback release]
    E -->|Có| G[Mở rộng Canary theo kế hoạch]
    G --> H[Ổn định phiên bản v2]
    H --> I[A/B test hành vi A và B trên cùng phiên bản code]
    I --> J{Đủ mẫu, guardrail và kết quả hợp lệ?}
    J -->|Không| K[Hold, tiếp tục đo hoặc kết thúc inconclusive]
    J -->|Có| L[Chọn biến thể theo tiêu chí đã đăng ký]
    L --> M[Rollout biến thể thắng và cleanup flag]
```

Trong mô hình này, Canary kiểm tra bản phát hành và A/B testing đo tác động của hành vi. Cả hai có thể dùng feature flag để điều khiển exposure, nhưng cần hai mục đích và hai bộ tiêu chí riêng.

Không phải lúc nào cũng cần chờ Canary đạt 100% mới bắt đầu A/B. Có thể chạy experiment trên một phần traffic v2 nếu thiết kế cho phép, nhưng cần kiểm soát việc phiên bản code và biến thể sản phẩm có bị trộn lẫn hay không. Khi không đủ dữ liệu để tách các yếu tố, hãy tuần tự hóa hai hoạt động.

## 4. Cách kết hợp 1: Canary kiểm tra release, A/B chạy sau khi code ổn định

Đây là mô hình phù hợp khi thay đổi kỹ thuật và thay đổi sản phẩm có thể tách riêng.

Ví dụ checkout v42 bổ sung một API mới nhưng hành vi tính phí vẫn giống v41. Nhóm deploy v42 với feature flag `checkout.new-pricing` mặc định OFF. Canary một tỷ lệ nhỏ request tới v42 để kiểm tra startup, lỗi, latency, database, cache và khả năng tương thích. Sau khi v42 ổn định, nhóm bắt đầu A/B testing giữa thuật toán giá cũ và mới trên cùng phiên bản v42.

Ưu điểm:

- Dễ xác định lỗi do bản phát hành hay do biến thể sản phẩm.
- A/B control và treatment chạy trên cùng binary/config nền tảng, giảm khác biệt kỹ thuật ngoài ý muốn.
- Có thể giữ rollback release độc lập với quyết định chọn biến thể.
- Kết quả thí nghiệm dễ giải thích hơn vì yếu tố thay đổi được giới hạn.

Hạn chế là cần thêm thời gian: release phải qua Canary trước, rồi experiment mới bắt đầu. Nếu deadline sản phẩm gấp, nhóm có thể thiết kế thử nghiệm đồng thời, nhưng phải đảm bảo đủ mẫu và tách được các yếu tố.

## 5. Cách kết hợp 2: A/B testing bên trong một Canary

Có thể dùng mô hình này khi phiên bản mới chứa cả thay đổi nền tảng và nhiều biến thể sản phẩm, hoặc muốn thử nghiệm sớm trên nhóm nhỏ. Ví dụ 10% người dùng được đưa vào release Canary v42; bên trong nhóm đó, một nửa nhận biến thể A và một nửa nhận biến thể B.

```mermaid
flowchart TD
    U[Toàn bộ người dùng] --> R[Release router]
    R -->|90%| V1[Stable v41]
    R -->|10%| V2[Canary v42]
    V2 --> F[Experiment assignment]
    F -->|50%| A[Biến thể A]
    F -->|50%| B[Biến thể B]
```

Trong ví dụ này, nhóm A và B chỉ chiếm một phần của toàn bộ người dùng. Nếu 10% traffic được route tới v42 và chia đều A/B, mỗi biến thể nhận khoảng 5% tổng traffic, giả sử tỷ lệ request phản ánh đúng tỷ lệ user và mỗi user có lưu lượng tương đương. Không được nhầm 50/50 bên trong Canary với 50/50 toàn hệ thống.

Mô hình này có thể cho tín hiệu ban đầu nhanh, nhưng có các giới hạn:

- Mẫu A/B bị giới hạn bởi lượng người dùng Canary; có thể không đủ power thống kê.
- Người dùng được đưa vào v42 có thể khác nhóm còn lại nếu routing không randomize hoặc có rule ưu tiên tenant.
- Nếu v42 có lỗi kỹ thuật, kết quả sản phẩm của A/B bị nhiễu.
- Nếu A/B và release flag cùng thay đổi theo user, cần ghi rõ assignment và exposure ở cả hai lớp.
- Nếu treatment chỉ tồn tại trên v42 còn control chạy trên v41, kết quả trộn tác động release với tác động feature.

Chỉ dùng cách này khi nhóm có thể chứng minh randomization trong population đủ điều kiện, đo exposure chính xác và tách metric release khỏi metric experiment.

## 6. Cách kết hợp 3: Feature flag làm công cụ assignment cho A/B

Feature flag có thể gán user hoặc tenant vào một biến thể ổn định. Ví dụ:

```yaml
key: checkout.pricing-experiment
type: experiment
owner: checkout-service-team
default_value: control
allocation:
  unit: user_id
  variants:
    control: 50
    treatment: 50
eligibility:
  environments: [production]
  exclude_internal_users: true
start_at: "2026-12-01T00:00:00Z"
review_at: "2026-12-08T00:00:00Z"
expires_at: "2026-12-22T00:00:00Z"
```

Đây là metadata minh họa, không phải schema chuẩn của mọi flag provider. Trong thực tế, assignment có thể được tạo bởi experiment platform, SDK hoặc service chuyên trách; flag chỉ nhận kết quả assignment và bật đúng biến thể.

Các nguyên tắc quan trọng:

- **Stable assignment:** cùng một user/account phải giữ nguyên biến thể trong suốt experiment, trừ khi protocol cho phép đổi.
- **Randomization:** assignment phải được phân bổ ngẫu nhiên trong population đủ điều kiện, không chọn theo hành vi sau khi treatment đã bắt đầu.
- **Unit nhất quán:** chọn user, account, tenant hoặc thiết bị theo nơi phát sinh tác động; tránh chia theo request nếu outcome tích lũy theo user.
- **Exposure event:** ghi nhận lúc user thực sự nhìn thấy hoặc sử dụng treatment, không chỉ lúc flag được evaluate.
- **Audit:** lưu experiment ID, variant, assignment time, flag version và rule đã áp dụng.
- **Default rõ ràng:** khi flag provider lỗi, hành vi fallback phải phù hợp rủi ro; không vô tình gán mọi user vào treatment.

## 7. Chọn đơn vị randomization và tránh contamination

Đơn vị randomization quyết định cách phân nhóm và cách diễn giải kết quả. Chọn sai đơn vị có thể khiến một người thấy cả A lẫn B hoặc làm các nhóm ảnh hưởng lẫn nhau.

| Đơn vị | Khi phù hợp | Rủi ro cần kiểm soát |
| --- | --- | --- |
| User ID | Tác động gắn với hành vi cá nhân và user đăng nhập ổn định | Người dùng đổi thiết bị/tài khoản hoặc đăng xuất |
| Account/tenant | Nhiều người trong một tổ chức dùng chung dữ liệu hoặc workflow | Số tenant ít, kích thước tenant không đồng đều |
| Device ID | Sản phẩm chủ yếu gắn với thiết bị | Một người có nhiều thiết bị hoặc reset ID |
| Session | Tác động ngắn trong một phiên độc lập | Một người có thể thấy cả A và B ở các session khác nhau |
| Request | Kiểm tra kỹ thuật/stateless, không đo outcome tích lũy theo user | Một user nhận nhiều biến thể, state bị trộn |
| Region/cluster | Thử thay đổi hạ tầng theo vùng | Có khác biệt vùng, tải và population gây confounding |

Với checkout, thường nên randomize theo user hoặc account để người dùng thấy giá và trải nghiệm nhất quán. Với B2B, tenant có thể là đơn vị phù hợp nếu các thành viên chia sẻ workflow. Nếu chỉ randomize theo request, một user có thể thấy giá vận chuyển A ở trang giỏ hàng và B ở trang thanh toán.

Nếu có tương tác giữa các đơn vị, ví dụ người dùng chia sẻ kho hàng hoặc cùng tham gia marketplace, randomization theo user có thể gây interference. Cân nhắc cluster randomization theo tenant/region hoặc thiết kế thử nghiệm khác, đồng thời tính đến số cluster và hiệu ứng tương quan nội cụm.

## 8. Tách release assignment khỏi experiment assignment

Khi dùng đồng thời Canary và A/B, cần lưu ít nhất hai biến độc lập:

- `release_version`: code version mà request/user đang dùng, ví dụ v41 hoặc v42.
- `experiment_variant`: biến thể sản phẩm, ví dụ control hoặc treatment.

Không dùng một flag duy nhất để vừa quyết định route sang v2, vừa chọn treatment A/B nếu điều đó khiến hai yếu tố không thể phân biệt trong phân tích.

Ví dụ thiết kế có bốn nhóm:

| Nhóm | Release | Biến thể sản phẩm | Mục đích |
| --- | --- | --- | --- |
| G1 | v1 | A/control | Baseline hiện tại |
| G2 | v1 | B/treatment | Đo feature nếu v1 hỗ trợ được |
| G3 | v2 | A/control | Đo ảnh hưởng release mới khi không bật feature |
| G4 | v2 | B/treatment | Đo feature trên release mới |

Đây là thiết kế factorial 2×2. Nó có thể tách tác động của release, tác động của feature và tương tác giữa hai yếu tố, nhưng cần population và cỡ mẫu lớn hơn. Nếu v1 không hỗ trợ B, hoặc v2 không thể chạy A, thiết kế bốn nhóm không khả thi. Khi đó nên ổn định release trước rồi chạy A/B trên cùng phiên bản.

Nếu chỉ có G1 và G4, kết quả khác biệt có thể do code release, feature, hoặc cả hai. Không thể quy toàn bộ khác biệt cho treatment A/B.

## 9. Định nghĩa metric, guardrail và giả thuyết trước experiment

Trước khi bắt đầu, viết giả thuyết cụ thể và xác định metric chính. Tránh chọn metric thắng sau khi đã xem kết quả.

Ví dụ:

- **Giả thuyết:** cách hiển thị phí vận chuyển sớm giúp tăng tỷ lệ hoàn tất checkout.
- **Population:** user production đủ điều kiện, loại nhân viên và traffic tự động.
- **Control:** trải nghiệm hiện tại.
- **Treatment:** hiển thị phí vận chuyển trước bước xác nhận.
- **Primary metric:** tỷ lệ checkout hoàn tất trên user được phân nhóm theo định nghĩa đã đăng ký.
- **Guardrails:** tỷ lệ thanh toán lỗi, tỷ lệ hủy/hoàn tiền, sai lệch số tiền, p95/p99 latency, lỗi API và ticket hỗ trợ.
- **Thời gian:** đủ để bao phủ chu kỳ mua hàng và độ trễ của outcome.
- **Quy tắc dừng:** lỗi dữ liệu hoặc thanh toán nghiêm trọng dừng ngay; guardrail khác theo ngưỡng đã định.

| Nhóm metric | Ví dụ | Vai trò |
| --- | --- | --- |
| Primary outcome | Checkout conversion | Cơ sở chính để so sánh A/B |
| Secondary outcome | Average order value, time to checkout | Bổ sung cách hiểu, cần kiểm soát multiple comparisons |
| Safety guardrail | Payment failure, duplicate charge, refund, complaint | Bảo vệ người dùng và nghiệp vụ |
| Release guardrail | 5xx, latency, crash, DB/cache/queue saturation | Xác định v2 có ổn định không |
| Data quality | Assignment count, exposure event, missing event, SRM | Xác nhận phép đo đáng tin cậy |

Một biến thể không được coi là thắng chỉ vì primary metric tăng nếu guardrail nghiêm trọng bị vi phạm. Ngược lại, release ổn định không chứng minh treatment cải thiện sản phẩm.

## 10. Cỡ mẫu, thời gian và phân tích thống kê

A/B testing cần đủ mẫu để phát hiện mức hiệu ứng có ý nghĩa. Trước khi chạy, xác định baseline, minimum detectable effect (MDE), mức ý nghĩa, power mong muốn, allocation ratio và phương pháp phân tích. Cỡ mẫu phụ thuộc các yếu tố này và loại metric; không dùng một con số chung cho mọi experiment.

Các điểm cần nhớ:

- **MDE:** mức thay đổi nhỏ nhất mà tổ chức muốn có khả năng phát hiện. MDE quá nhỏ làm cỡ mẫu và thời gian tăng đáng kể.
- **Power:** xác suất phát hiện hiệu ứng thực ở mức đã định nếu hiệu ứng đó tồn tại.
- **Significance level:** kiểm soát xác suất false positive theo phương pháp đã chọn.
- **Allocation ratio:** tỷ lệ user được phân bổ vào A/B; thường 50/50 để có hiệu quả thống kê tốt trong điều kiện chi phí tương đương, nhưng có thể khác nếu rủi ro treatment cao.
- **Experiment duration:** bao phủ chu kỳ ngày/tuần, hành vi cuối tuần, mùa vụ và độ trễ outcome.
- **Multiple comparisons:** nhiều metric hoặc nhiều biến thể làm tăng nguy cơ phát hiện nhầm; xác định primary metric và phương pháp điều chỉnh phù hợp.

Không liên tục xem p-value rồi dừng ngay khi đạt ngưỡng nếu đang dùng phương pháp kiểm định cố định mẫu. Nếu cần sequential testing hoặc always-valid inference, dùng phương pháp được thiết kế cho việc xem dữ liệu liên tục.

### 10.1. Kiểm tra Sample Ratio Mismatch (SRM)

Nếu dự kiến 50/50 nhưng số user được phân bổ là 70/30, có thể có lỗi assignment, event tracking, eligibility hoặc mất dữ liệu. Đây là Sample Ratio Mismatch (SRM). Không tiếp tục diễn giải uplift cho đến khi hiểu nguyên nhân.

Kiểm tra:

- Randomization unit có bị duplicate hoặc thay đổi ID không?
- Flag rule có ưu tiên một nhóm user/tenant không?
- Exposure event có bị mất ở một variant không?
- Filter loại trừ user có được áp dụng đồng nhất không?
- Có assignment thay đổi giữa các session hoặc thiết bị không?

### 10.2. Phân tích theo assignment ban đầu

Thông thường, phân tích chính nên theo nhóm được phân bổ ban đầu (intention-to-treat) để tránh bias do chỉ phân tích người thực sự tương tác với treatment. Có thể bổ sung phân tích exposure/compliance để hiểu cơ chế, nhưng phải phân biệt rõ vì điều kiện “đã tiếp xúc” có thể liên quan đến hành vi người dùng.

## 11. Quy trình phối hợp trong một release thực tế

Một quy trình tham khảo cho thay đổi checkout:

1. **Tách mục tiêu:** ghi rõ release v42 thay đổi code gì và experiment thay đổi hành vi nào.
2. **Tạo flag riêng:** release flag điều khiển code path mới; experiment flag/assignment điều khiển control/treatment.
3. **Kiểm thử trước production:** unit, integration, contract, migration, load, security và test assignment ổn định.
4. **Deploy v42 với feature OFF:** bảo đảm code mới không tự bật treatment cho toàn bộ user.
5. **Canary release:** route một cohort nhỏ tới v42; theo dõi release guardrail, dependency và dữ liệu.
6. **Mở rộng release:** chỉ tăng traffic khi lỗi, latency, tài nguyên và tính toàn vẹn dữ liệu đạt điều kiện.
7. **Bắt đầu A/B:** trong population đủ điều kiện, phân bổ ngẫu nhiên A/B theo unit đã chọn; ghi assignment và exposure event.
8. **Theo dõi hai lớp:** dashboard release theo version và dashboard experiment theo variant; không trộn hai loại metric.
9. **Kết thúc experiment:** khi đủ mẫu/thời gian và không có guardrail vi phạm, phân tích theo protocol đã đăng ký.
10. **Chọn và rollout:** quyết định giữ control, treatment hoặc inconclusive; mở treatment theo kế hoạch nếu thắng.
11. **Cleanup:** xóa experiment assignment, release flag và nhánh code tạm khi hết cửa sổ rollback; giữ operational kill switch nếu cần.

## 12. Ví dụ cấu hình assignment và event

Pseudocode minh họa một flow đơn giản. Cách triển khai thực tế phụ thuộc flag/experiment SDK.

```typescript
type Variant = "control" | "treatment";

async function getCheckoutBehavior(userId: string, release: string) {
  // Release routing is controlled separately by Gateway/deployment policy.
  const eligible = await isEligibleForCheckoutExperiment(userId);

  const variant: Variant = eligible
    ? await experimentAssignment("checkout-shipping-v1", userId)
    : "control";

  await recordExposure({
    experimentId: "checkout-shipping-v1",
    userId,
    variant,
    releaseVersion: release,
    timestamp: new Date().toISOString(),
  });

  return variant === "treatment"
    ? showEarlyShippingPrice()
    : showCurrentShippingPrice();
}
```

Ví dụ này nhấn mạnh release version và experiment variant là hai thuộc tính riêng. Trong code production, không nên phát event exposure nhiều lần cho mỗi lần render nếu định nghĩa exposure là lần đầu user thực sự nhìn thấy treatment. Cần chống duplicate event, xử lý consent/privacy và không ghi trực tiếp định danh cá nhân vào analytics nếu chính sách yêu cầu pseudonymous ID.

### 12.1. Những trường nên ghi vào event

| Trường | Ý nghĩa |
| --- | --- |
| `experiment_id` | Định danh experiment |
| `variant` | Control hoặc treatment |
| `randomization_unit` | User/account/tenant/device đã chọn |
| `assignment_id` | Bản ghi assignment ổn định |
| `exposure_timestamp` | Thời điểm exposure thực sự |
| `release_version` | Phiên bản code xử lý |
| `flag_config_version` | Phiên bản rule/targeting đã dùng |
| `environment` | Production/staging; phân tích chính thường chỉ dùng population được chỉ định |
| `eligibility` | Trạng thái đủ điều kiện và lý do loại trừ nếu cần |

## 13. Xử lý khi Canary xấu nhưng A/B có uplift

Đây là tình huống cần giữ rõ hai lớp quyết định. Giả sử treatment tăng conversion 3%, nhưng v42 có p99 vượt SLO, tỷ lệ 5xx tăng hoặc database connection wait vượt ngưỡng.

Hành động:

1. Dừng tăng traffic v42 hoặc rollback release theo guardrail đã đăng ký.
2. Giữ nguyên dữ liệu experiment và đánh dấu kết quả chịu ảnh hưởng bởi release incident.
3. Không tuyên bố treatment thắng nếu lỗi kỹ thuật làm thay đổi population hoặc trải nghiệm đo lường.
4. Khắc phục release, chạy lại Canary và xác nhận ổn định.
5. Nếu cần, chạy lại experiment trên phiên bản ổn định với protocol mới hoặc tiếp tục theo kế hoạch phân tích đã được thống nhất.

Uplift sản phẩm không bù trừ được lỗi an toàn, mất dữ liệu hoặc vi phạm SLO. Một experiment có thể có kết quả thống kê dương nhưng không thể phát hành treatment khi nền tảng chưa đủ ổn định.

## 14. Xử lý khi Canary tốt nhưng A/B không có kết quả rõ

Nếu v42 ổn định nhưng A/B không có đủ mẫu, confidence interval rộng hoặc kết quả không có ý nghĩa thực tiễn, có thể giữ release v42 nhưng chưa rollout treatment. Hai quyết định độc lập:

- Giữ code v42 nếu release guardrail đạt và code không gây rủi ro.
- Giữ treatment ở control hoặc kết thúc experiment là inconclusive nếu chưa có bằng chứng sản phẩm đủ mạnh.

Không bật treatment 100% chỉ vì Canary thành công. Canary xác nhận release vận hành ổn định; nó không chứng minh biến thể sản phẩm tốt hơn.

## 15. Rollback và kết thúc experiment

Rollback release và kết thúc experiment cần được xử lý riêng:

| Tình huống | Hành động release | Hành động experiment/flag |
| --- | --- | --- |
| v2 lỗi kỹ thuật | Đưa traffic về v1 hoặc rollback workload | Dừng exposure mới; giữ assignment/event để phân tích sự cố |
| Treatment gây hại nghiệp vụ | Có thể giữ v2 nếu code ổn định | Đưa treatment về control; ghi thời điểm và cohort bị ảnh hưởng |
| Experiment inconclusive | Giữ release nếu an toàn | Không tự promote; kết thúc hoặc gia hạn theo protocol và owner |
| Treatment thắng, guardrail đạt | Giữ release ổn định | Rollout treatment dần, theo dõi sau experiment |
| Flag provider lỗi | Dùng fallback đã thiết kế cho release | Không gán ngẫu nhiên mới; dùng assignment ổn định hoặc control theo policy |

Trước khi cleanup:

- Chốt quyết định experiment và lưu kết quả, giả thuyết, metric, cỡ mẫu, khoảng tin cậy và giới hạn.
- Xác nhận assignment không còn cần thiết cho người dùng đang hoạt động.
- Chuyển hành vi thắng thành mặc định hoặc giữ control.
- Xóa nhánh treatment/control không còn dùng, event tạm và targeting rule.
- Giữ lại metric vận hành và audit cần thiết; không xóa dữ liệu experiment theo cách vi phạm chính sách lưu trữ.
- Kiểm tra rollback release độc lập với việc cleanup experiment flag.

## 16. Bài thực hành: Canary release kết hợp A/B cho checkout

Một dịch vụ checkout chuẩn bị phát hành v42. v42 thay đổi framework xử lý request và thêm khả năng hiển thị phí vận chuyển sớm. Nhóm muốn biết thay đổi hiển thị có làm tăng conversion không. Gateway hỗ trợ weighted routing; feature flag provider hỗ trợ stable assignment theo user ID. Database dùng chung giữa v41 và v42.

Hãy lập kế hoạch:

1. Tách release flag và experiment flag; nêu mục đích và owner của từng flag.
2. Chọn cohort và tỷ lệ Canary để kiểm tra độ ổn định v42.
3. Xác định khi nào A/B bắt đầu và population đủ điều kiện.
4. Chọn randomization unit; giải thích vì sao request-level assignment có thể không phù hợp.
5. Định nghĩa primary metric, secondary metric, release guardrail và business guardrail.
6. Thiết kế event assignment/exposure có `experiment_id`, `variant`, `release_version`.
7. Xác định cỡ mẫu, MDE, power, thời gian và cách phát hiện SRM.
8. Xử lý tình huống v42 có lỗi nhưng treatment đang có uplift, và tình huống v42 ổn định nhưng A/B inconclusive.
9. Viết kế hoạch rollout treatment thắng và cleanup flag.

### Hướng giải quyết tham khảo

Trước tiên deploy v42 với release flag hoặc hành vi mới ở trạng thái OFF. Canary một cohort nhỏ tới v42, theo dõi 5xx, p95/p99, crash, DB connection, lỗi checkout và tương thích dữ liệu. Nếu v42 không ổn định, dừng release; chưa bắt đầu A/B vì kết quả sẽ bị nhiễu bởi lỗi nền tảng.

Khi v42 đạt guardrail, bắt đầu A/B trên user đủ điều kiện. Gán ổn định 50/50 theo user ID giữa control (hiển thị phí hiện tại) và treatment (hiển thị phí sớm). Ghi assignment một lần và exposure khi người dùng thực sự nhìn thấy nội dung. Theo dõi checkout conversion làm primary metric; payment failure, refund, amount mismatch, latency và support contact là guardrail. Xác định MDE và cỡ mẫu trước khi chạy; kiểm tra SRM và event loss.

Nếu v42 gặp lỗi release, rollback v42 dù treatment có uplift; lưu dữ liệu experiment và đánh giá lại sau khi sửa. Nếu v42 ổn định nhưng A/B chưa đủ mẫu, giữ release nhưng không bật treatment rộng. Khi treatment thắng theo protocol và guardrail đạt, rollout treatment dần, quan sát sau khi mở rộng rồi xóa experiment flag và nhánh control sau cửa sổ rollback.

## 17. Checklist trước khi kết hợp Canary, A/B và feature flag

- [ ] Mục tiêu release và mục tiêu experiment được viết riêng.
- [ ] Release flag và experiment flag có tên, owner, default và expiry riêng.
- [ ] Canary routing được đo thực tế theo version; assignment A/B được đo theo variant.
- [ ] Đơn vị randomization phù hợp với cách người dùng chia sẻ state.
- [ ] Assignment ổn định và exposure event được ghi chính xác.
- [ ] Control và treatment chỉ khác ở yếu tố đã đăng ký; các yếu tố khác được giữ tương đương.
- [ ] Release guardrail và business guardrail được xác định trước.
- [ ] Primary metric, MDE, power, cỡ mẫu, thời gian và phương pháp phân tích được đăng ký trước.
- [ ] Có kiểm tra SRM, missing event, eligibility và contamination.
- [ ] Database, cache, queue và dependency tương thích giữa các phiên bản trong thời gian overlap.
- [ ] Có cách rollback release độc lập với cách tắt treatment.
- [ ] Có kế hoạch rollout kết quả thắng, kết thúc experiment và cleanup flag.

Canary trả lời câu hỏi bản phát hành có an toàn để mở rộng hay không. A/B testing trả lời câu hỏi biến thể sản phẩm nào tạo kết quả tốt hơn. Feature flag cung cấp cơ chế điều khiển exposure và assignment, nhưng cần được thiết kế cùng randomization, telemetry, thống kê và vòng đời. Khi tách rõ ba vai trò, nhóm có thể bảo vệ hệ thống trong lúc phát hành và đo lường tác động sản phẩm mà không nhầm lỗi kỹ thuật với hiệu quả của tính năng.
