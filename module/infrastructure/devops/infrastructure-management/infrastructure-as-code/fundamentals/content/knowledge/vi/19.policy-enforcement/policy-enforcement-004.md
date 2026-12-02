# Phân biệt cảnh báo tham khảo với điều kiện chặn thực thi

Policy-as-Code giúp kiểm tra cấu hình hạ tầng theo các quy định của tổ chức trước khi thay đổi được áp dụng. Tuy nhiên, không phải mọi phát hiện đều cần dừng pipeline. Một cảnh báo có thể chỉ ra điểm cần xem xét hoặc cải thiện; một điều kiện chặn phải ngăn thay đổi tiếp tục khi nó vi phạm yêu cầu bắt buộc.

Nếu biến mọi cảnh báo thành lỗi chặn, pipeline sẽ tạo nhiều false positive, làm chậm thay đổi và khiến nhóm tìm cách bỏ qua kiểm soát. Nếu chỉ cảnh báo cả những vi phạm nghiêm trọng, cấu hình nguy hiểm vẫn có thể được triển khai. Vì vậy, cần phân loại theo mức độ rủi ro, tính bắt buộc, môi trường và khả năng khắc phục; đồng thời quy định rõ ai được phép chấp thuận ngoại lệ.

## 1. Phân biệt cảnh báo và điều kiện chặn

Hai kiểu kết quả có mục đích khác nhau:

- **Cảnh báo tham khảo (advisory warning):** thông báo một vấn đề nên được xem xét. Pipeline vẫn có thể tiếp tục nếu các điều kiện bắt buộc khác đều đạt. Cảnh báo cần có lý do, khuyến nghị và nơi theo dõi để không bị bỏ quên.
- **Điều kiện chặn (blocking gate):** đánh giá thất bại và ngăn pipeline đi đến bước apply, deploy hoặc phát hành tiếp theo. Chỉ được vượt qua bằng một ngoại lệ có thẩm quyền, phạm vi và thời hạn rõ ràng nếu chính sách cho phép.

Ví dụ:

| Phát hiện | Cách xử lý thường phù hợp | Lý do |
|---|---|---|
| Tài nguyên dev thiếu tag mô tả nhóm phụ trách | Cảnh báo | Có ích cho quản lý nhưng thường không tạo rủi ro trực tiếp đến an toàn hệ thống |
| Instance dev lớn hơn mức khuyến nghị | Cảnh báo hoặc yêu cầu xác nhận chi phí | Cần xem tải thử nghiệm và ngân sách trước khi chặn |
| Tên resource không theo quy ước | Cảnh báo trong giai đoạn chuyển đổi; có thể chặn với tài nguyên mới sau khi chuẩn hóa | Có thể ảnh hưởng tìm kiếm, tự động hóa và quản trị |
| Database production không bật encryption bắt buộc | Chặn | Vi phạm yêu cầu bảo vệ dữ liệu |
| Storage production công khai ngoài chính sách | Chặn | Có nguy cơ lộ dữ liệu |
| IAM role được cấp quyền quản trị rộng ngoài phạm vi | Chặn | Có thể tạo đường leo thang đặc quyền |
| Plan production dự kiến xóa database có dữ liệu | Chặn hoặc yêu cầu phê duyệt đặc biệt | Có nguy cơ mất dữ liệu và gián đoạn lớn |

Việc phân loại phụ thuộc chính sách của tổ chức. Một thiếu sót về tag có thể là điều kiện chặn nếu tag được dùng làm cơ sở phân quyền hoặc tự động xóa tài nguyên. Ngược lại, một finding bảo mật có thể cần đánh giá thêm nếu policy không đủ dữ liệu để kết luận. Phải xét tác động thực tế thay vì chỉ dựa vào tên quy tắc.

## 2. Severity và enforcement là hai khái niệm khác nhau

Mức độ nghiêm trọng (*severity*) mô tả tác động tiềm tàng của phát hiện. Enforcement mô tả cách pipeline phản ứng. Hai thuộc tính này liên quan nhưng không đồng nhất.

| Severity | Ý nghĩa tham khảo | Enforcement có thể áp dụng |
|---|---|---|
| Critical | Có nguy cơ nghiêm trọng, ví dụ public exposure dữ liệu nhạy cảm hoặc quyền quản trị không kiểm soát | Thường chặn ở mọi môi trường có dữ liệu thật |
| High | Rủi ro lớn nhưng có thể phụ thuộc phạm vi hoặc điều kiện | Chặn ở staging/production hoặc yêu cầu phê duyệt; sandbox có thể cảnh báo |
| Medium | Sai lệch cần khắc phục nhưng tác động có giới hạn | Cảnh báo, tạo ticket hoặc đặt thời hạn xử lý |
| Low/Info | Khuyến nghị, chất lượng hoặc tối ưu | Thông báo và theo dõi xu hướng |

Không nên suy ra enforcement chỉ từ severity. Ví dụ, một finding medium có thể chặn nếu nó vi phạm một yêu cầu pháp lý bắt buộc; một finding high có thể được tạm chấp nhận trong môi trường thử nghiệm cô lập nếu có biện pháp bù trừ và phê duyệt phù hợp.

Mỗi policy nên khai báo tối thiểu: mã quy tắc, mô tả, severity, enforcement, phạm vi áp dụng, điều kiện miễn trừ, hướng khắc phục và chủ sở hữu. Nhờ đó, nhóm hiểu vì sao một finding chỉ cảnh báo trong khi finding khác dừng pipeline.

## 3. Chọn enforcement theo môi trường và loại thay đổi

Môi trường có mức độ tin cậy và tác động khác nhau. Cùng một quy tắc có thể được triển khai theo lộ trình:

| Môi trường | Cách áp dụng thường gặp |
|---|---|
| Local/dev sandbox | Chạy advisory để giúp nhà phát triển phát hiện sớm; chỉ chặn các quy tắc bảo mật nền tảng không thể thương lượng |
| Shared development | Cảnh báo các quy ước đang chuyển đổi; chặn bí mật bị commit, public access nguy hiểm hoặc quyền vượt phạm vi |
| Staging | Áp dụng gần với production để kiểm tra trước promotion; cho phép ngoại lệ có thời hạn khi cần thử nghiệm |
| Production | Chặn các yêu cầu bắt buộc về dữ liệu, mạng, IAM, encryption, backup và hành động phá hủy nhạy cảm |

Không nên chỉ dùng tên môi trường do người gọi truyền vào để quyết định có bỏ qua policy hay không. Pipeline và policy engine cần xác thực môi trường đích từ nguồn tin cậy như protected environment, account/project, backend hoặc claim của danh tính triển khai.

Một thay đổi cũng có thể cần mức enforcement khác nhau. Tạo resource mới, sửa quyền IAM, thay đổi firewall và xóa database có rủi ro khác nhau. Có thể dùng loại hành động trong plan để yêu cầu phê duyệt bổ sung hoặc chặn một số hành động chỉ trong production.

## 4. Thiết kế kết quả đánh giá rõ ràng

Một mô hình kết quả dễ hiểu có thể gồm:

| Kết quả | Ý nghĩa | Hành vi pipeline |
|---|---|---|
| Pass | Không phát hiện vi phạm trong phạm vi policy đã kiểm tra | Được tiếp tục |
| Warn | Có vấn đề cần xem xét nhưng không vi phạm điều kiện chặn | Tiếp tục và ghi nhận finding |
| Deny/Block | Vi phạm policy bắt buộc | Dừng trước apply/deploy |
| Error/Unknown | Không thể đánh giá đáng tin cậy do lỗi công cụ hoặc thiếu dữ liệu | Xử lý theo chính sách fail-open/fail-closed đã quy định |

Đây là mô hình kết quả ở cấp quy trình; từng công cụ như OPA, Sentinel, Checkov hoặc nền tảng CI có thể dùng tên trạng thái và exit code khác nhau. Pipeline adapter cần chuyển kết quả công cụ thành hành vi thống nhất, không nên giả định mọi công cụ dùng chung một mã thoát.

Đặc biệt, `Error/Unknown` không giống `Pass`. Nếu policy engine không chạy được, dữ liệu plan không đọc được hoặc một trường quan trọng chưa xác định, pipeline không có bằng chứng để kết luận cấu hình an toàn.

## 5. Quyết định fail-open hay fail-closed

Khi policy engine không thể đánh giá, pipeline cần một quy tắc rõ ràng:

- **Fail-closed:** không cho phép bước nhạy cảm tiếp tục nếu không đánh giá được policy. Phù hợp với kiểm soát bắt buộc về dữ liệu, IAM, network exposure hoặc production apply.
- **Fail-open:** cho phép tiếp tục nhưng ghi nhận lỗi kiểm tra và cảnh báo. Chỉ phù hợp với kiểm tra tư vấn hoặc một số kiểm soát có phương án thay thế đã được chấp thuận.

Không nên đặt một chế độ duy nhất cho toàn bộ policy. Ví dụ, nếu dịch vụ tạo báo cáo tag bị gián đoạn, có thể cho phép deploy dev nhưng ghi nhận cảnh báo. Nếu policy kiểm tra public access của bucket production không chạy được, pipeline nên dừng vì không có bằng chứng bảo vệ dữ liệu.

Quy định fail-open/fail-closed phải bao gồm lỗi kết nối, lỗi parse plan, phiên bản policy không tải được, timeout và giá trị chưa biết. Không nên chuyển lỗi kỹ thuật thành trạng thái pass để giữ pipeline màu xanh.

## 6. Đặt policy ở đúng điểm trong quy trình IaC

Policy có thể được kiểm tra ở nhiều giai đoạn, mỗi giai đoạn nhìn thấy một phần khác nhau của hệ thống:

1. **Source check:** kiểm tra mã nguồn trước khi merge, ví dụ phát hiện secret, cấu hình public access hoặc module không được phép.
2. **Static configuration check:** kiểm tra HCL, YAML, manifest và cấu hình trước khi gọi provider.
3. **Plan check:** phân tích hành động và giá trị dự kiến trong Terraform plan để đánh giá tác động thực tế.
4. **Apply/deploy gate:** xác nhận phê duyệt, trạng thái policy và điều kiện môi trường ngay trước khi thực thi.
5. **Runtime compliance:** kiểm tra tài nguyên đang chạy để phát hiện drift hoặc vi phạm phát sinh sau triển khai.

Kiểm tra mã nguồn có thể phát hiện cấu hình rõ ràng, nhưng không phải lúc nào cũng biết giá trị cuối sau khi module, biến và provider được đánh giá. Plan check có thêm ngữ cảnh về hành động và thuộc tính dự kiến, nhưng có thể chứa giá trị unknown hoặc sensitive. Runtime scan nhìn thấy trạng thái thực tế, nhưng phát hiện sau khi thay đổi đã xảy ra.

Vì vậy, kiểm soát quan trọng nên được đặt ở nhiều điểm bổ trợ. Ví dụ, phát hiện secret ở source, chặn public storage trong plan và tiếp tục giám sát public access ở runtime.

## 7. Ví dụ: cảnh báo tag và chặn storage công khai

Giả sử tổ chức có hai quy tắc:

- Mọi resource nên có tag `owner` để hỗ trợ quản trị. Thiếu tag là warning trong giai đoạn rollout.
- Storage chứa dữ liệu production không được public. Vi phạm là deny.

Policy result có thể được chuẩn hóa ở tầng pipeline như sau:

```json
{
  "findings": [
    {
      "policy_id": "TAG-001",
      "severity": "low",
      "enforcement": "warn",
      "resource": "module.app.aws_instance.web",
      "message": "Thiếu tag owner",
      "remediation": "Thêm tag owner vào module hoặc root module"
    },
    {
      "policy_id": "DATA-004",
      "severity": "critical",
      "enforcement": "block",
      "resource": "aws_s3_bucket_public_access_block.data",
      "message": "Cấu hình dự kiến cho phép public access ở production",
      "remediation": "Bật các public access block và review policy bucket"
    }
  ]
}
```

Đây là schema minh họa do tổ chức có thể tự định nghĩa, không phải output nguyên bản của một policy engine cụ thể. Pipeline sẽ ghi nhận warning `TAG-001`, nhưng dừng apply vì `DATA-004` là điều kiện chặn. Báo cáo nên nêu rõ finding nào làm pipeline thất bại để người sửa không phải suy đoán.

## 8. Cách tổ chức policy trong OPA/Rego và công cụ kiểm tra

Các công cụ như Open Policy Agent (OPA), Conftest, HashiCorp Sentinel và các scanner IaC có thể thực thi quy tắc theo những cách khác nhau. Có thể dùng một lớp policy để đánh giá dữ liệu cấu hình hoặc Terraform plan, rồi dùng pipeline để quyết định warning hay block.

Ví dụ Rego minh họa cho một quy tắc deny khi plan mở SSH công khai:

```rego
package terraform.guardrails

deny[msg] {
  resource := input.resource_changes[_]
  resource.type == "aws_security_group"
  after := resource.change.after
  rule := after.ingress[_]
  rule.from_port <= 22
  rule.to_port >= 22
  rule.cidr_blocks[_] == "0.0.0.0/0"
  msg := sprintf("%s mở SSH từ mọi địa chỉ IPv4", [resource.address])
}
```

Ví dụ giả định input là Terraform plan JSON và schema ingress của resource đúng như policy mong đợi. Cần kiểm tra dữ liệu thực tế từ phiên bản provider; nested block, giá trị `null`, unknown và các dạng CIDR khác có thể cần xử lý bổ sung. Policy production cần test với fixture pass/fail/unknown trước khi bật enforcement.

Với quy tắc advisory, có thể tạo tập `warn` riêng hoặc để pipeline adapter phân loại finding theo policy ID. Không nên chỉ dùng một tập `deny` rồi hạ tất cả lỗi xuống warning vì như vậy sẽ làm mất ranh giới kiểm soát.

## 9. Tránh false positive và giảm cảnh báo nhiễu

False positive xảy ra khi công cụ báo vi phạm nhưng ngữ cảnh thực tế cho thấy thay đổi hợp lệ hoặc rule không áp dụng. Cảnh báo nhiễu kéo dài khiến người dùng bỏ qua cả những cảnh báo quan trọng.

Các cách giảm false positive:

- Viết mô tả phạm vi và điều kiện áp dụng cụ thể, không dùng quy tắc mơ hồ.
- Dùng dữ liệu plan đã chuẩn hóa và xử lý đúng trường thiếu, `null` hoặc unknown.
- Phân biệt resource production với sandbox bằng metadata môi trường đáng tin cậy.
- Test policy trên plan mẫu đại diện cho các loại tài nguyên và biến thể module.
- Có cơ chế suppression theo resource/policy với lý do, chủ sở hữu và hạn hết hiệu lực.
- Theo dõi tỷ lệ finding được xác nhận, ngoại lệ và cảnh báo lặp lại.
- Sửa policy nếu cùng một false positive xuất hiện thường xuyên, thay vì yêu cầu mọi nhóm tự bỏ qua.

Không nên dùng wildcard suppression như “bỏ qua toàn bộ module” hoặc “bỏ qua mọi resource của nhóm này” nếu không có giới hạn. Ngoại lệ càng rộng càng dễ che vi phạm thật.

## 10. Quản lý ngoại lệ có kiểm soát

Một số thay đổi cần được thực hiện dù chưa đáp ứng đầy đủ policy, ví dụ migration có thời hạn, hệ thống legacy chưa hỗ trợ encryption mới hoặc kiểm thử một dịch vụ trong môi trường cô lập. Ngoại lệ cần được quản lý như một quyết định có rủi ro, không phải một cách tắt policy vĩnh viễn.

Một yêu cầu ngoại lệ nên ghi:

- Policy ID và finding cụ thể được miễn.
- Resource, module, môi trường và phạm vi ngoại lệ.
- Lý do nghiệp vụ và tác động nếu không thực hiện thay đổi.
- Biện pháp bù trừ trong thời gian ngoại lệ.
- Người yêu cầu, người phê duyệt và nhóm chịu trách nhiệm.
- Ngày bắt đầu, ngày hết hạn và điều kiện thu hồi sớm.
- Ticket hoặc bằng chứng liên quan.

Ví dụ, một resource legacy có thể được miễn yêu cầu tag mới trong 30 ngày để chờ đợt migration. Ngoại lệ chỉ áp dụng cho resource đó, có owner và ngày hết hạn. Pipeline nên cảnh báo trước khi ngoại lệ hết hạn và chặn các lần gia hạn nếu thiếu phê duyệt mới.

Không nên cho phép người tạo pull request tự phê duyệt ngoại lệ cho thay đổi của chính mình đối với policy bảo mật quan trọng. Quyền phê duyệt cần tách biệt theo mức rủi ro.

## 11. Quy trình CI/CD kết hợp warning và blocking gate

Một luồng tham khảo:

```mermaid
flowchart TD
    A[Pull request] --> B[Format, validate và source scan]
    B --> C[Terraform plan]
    C --> D[Policy evaluation]
    D --> E{Có blocking finding?}
    E -->|Có| F[Fail pipeline và hiển thị remediation]
    E -->|Không| G[Hiển thị advisory warnings]
    G --> H[Review plan và approval]
    H --> I{Được duyệt?}
    I -->|Không| J[Yêu cầu chỉnh sửa]
    I -->|Có| K[Apply saved plan]
    K --> L[Runtime compliance scan]
    L --> M[Ghi bằng chứng và trạng thái]
```

Quy trình nên có những đặc điểm sau:

1. Cùng một commit và saved plan được dùng cho policy review và apply, tránh tạo plan mới khác với bản đã duyệt.
2. Blocking finding làm job thất bại với thông báo có policy ID, resource và hướng sửa.
3. Advisory finding được ghi lại nhưng không làm mất exit status thành công của các kiểm tra bắt buộc.
4. Ngoại lệ phải được xác thực trước khi quyết định bỏ qua một finding.
5. Nếu policy engine lỗi, pipeline áp dụng fail-open/fail-closed theo loại policy đã định nghĩa.
6. Kết quả policy được gắn với commit SHA, plan hash, môi trường và pipeline run ID.
7. Runtime scan tiếp tục phát hiện drift và vi phạm sau apply.

Không nên chỉ dựa vào màu xanh của pipeline. Báo cáo cần phân biệt “không có vi phạm”, “có warning được chấp nhận” và “policy check không chạy được”.

## 12. Theo dõi chất lượng và hiệu quả của policy

Sau khi triển khai, cần đo xem policy có giúp giảm rủi ro hay đang tạo ma sát không cần thiết.

Các chỉ số hữu ích:

- Số blocking finding theo policy, môi trường và nhóm sở hữu.
- Số advisory warning còn mở và tuổi của warning.
- Tỷ lệ false positive và số lần suppression.
- Số ngoại lệ đang hiệu lực, sắp hết hạn hoặc quá hạn.
- Thời gian từ khi phát hiện đến khi khắc phục.
- Số vi phạm runtime tái diễn sau khi đã sửa ở pipeline.
- Tỷ lệ pipeline thất bại do lỗi policy engine thay vì vi phạm thật.

Nếu một policy luôn tạo warning nhưng không ai khắc phục, cần xem lại mức enforcement, mức ưu tiên hoặc cách thông báo. Nếu một policy thường xuyên block thay đổi hợp lệ, cần kiểm tra phạm vi và fixture trước khi hạ enforcement. Không nên thay đổi mức enforcement chỉ để làm giảm số pipeline thất bại mà không đánh giá rủi ro.

## 13. Các lỗi thiết kế enforcement thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chặn mọi finding bất kể mức độ | Nhiều false positive, pipeline khó sử dụng | Tách advisory và mandatory policy |
| Chỉ cảnh báo cả vi phạm nghiêm trọng | Hạ tầng nguy hiểm vẫn được triển khai | Chặn các yêu cầu bảo mật và tuân thủ bắt buộc |
| Đồng nhất severity với enforcement | Không xét môi trường và ngữ cảnh | Khai báo severity và enforcement riêng |
| Policy engine lỗi nhưng pipeline coi là pass | Không có bằng chứng kiểm tra | Quy định fail-open/fail-closed theo rủi ro |
| Bỏ qua toàn bộ policy khi có ngoại lệ | Mất kiểm soát các quy tắc khác | Ngoại lệ theo policy ID và resource cụ thể |
| Ngoại lệ không có hạn hết hiệu lực | Bỏ qua tạm thời trở thành vĩnh viễn | Bắt buộc owner, approver và expiry |
| Warning không có người xử lý | Finding tồn tại vô thời hạn | Gắn owner, ticket và thời hạn khắc phục |
| Chỉ kiểm tra ở source code | Bỏ lỡ giá trị cuối và hành động trong plan | Bổ sung plan-time và runtime evaluation |
| Không lưu bằng chứng | Khó kiểm toán và điều tra | Lưu policy version, result, commit và approver |

## 14. Danh sách kiểm tra trước khi bật enforcement

- [ ] Mỗi policy có ID, mục đích, phạm vi, owner và hướng khắc phục.
- [ ] Severity và enforcement được xác định riêng.
- [ ] Advisory warning không chặn pipeline nếu không có lý do bắt buộc.
- [ ] Vi phạm nghiêm trọng được chặn tại điểm trước apply/deploy phù hợp.
- [ ] Quy tắc theo môi trường dựa trên ngữ cảnh đáng tin cậy.
- [ ] `Error/Unknown` được phân biệt với `Pass`.
- [ ] Fail-open/fail-closed được quy định theo mức rủi ro.
- [ ] Policy được kiểm thử với dữ liệu pass, fail, null và unknown.
- [ ] False positive và suppression được theo dõi.
- [ ] Ngoại lệ có phạm vi, lý do, người duyệt và ngày hết hạn.
- [ ] Blocking result trả thông báo rõ và chỉ ra cách khắc phục.
- [ ] Kết quả policy được liên kết với commit, plan, môi trường và pipeline run.
- [ ] Runtime compliance tiếp tục kiểm tra sau triển khai.

Cảnh báo tham khảo và điều kiện chặn đều cần thiết trong một hệ thống kiểm soát IaC. Cảnh báo giúp nhóm cải thiện chất lượng mà không dừng mọi thay đổi; điều kiện chặn bảo vệ những yêu cầu bắt buộc trước khi hạ tầng được sửa. Khi severity, enforcement, ngoại lệ và hành vi khi policy engine lỗi được định nghĩa rõ, pipeline vừa giữ được tốc độ làm việc vừa ngăn các thay đổi có rủi ro không thể chấp nhận.
