# Phân biệt bí mật cố định với thông tin xác thực được cấp theo lần chạy

Trong `DEVSECOPS_PIPELINE_SECURITY`, pipeline cần thông tin xác thực để đọc dependency riêng tư, truy cập registry, ký artifact hoặc triển khai ứng dụng. Những thông tin này có thể là **bí mật cố định** được lưu và tái sử dụng qua nhiều lần chạy, hoặc **credential tạm thời** được cấp riêng cho một workflow run/job rồi hết hạn hay bị thu hồi. Hai loại có vòng đời, cách phân quyền và mức độ phơi lộ khác nhau; lựa chọn đúng giúp giảm tác động khi runner hoặc một bước pipeline bị xâm nhập.

Bí mật cố định không tự động là không an toàn: một số hệ thống cũ chỉ hỗ trợ API key hoặc mật khẩu lâu dài, và khóa ký có thể cần tồn tại lâu trong KMS/HSM. Credential tạm thời cũng không tự động an toàn: nếu được cấp quyền quản trị rộng, token còn hiệu lực vẫn có thể bị lạm dụng. Cần đánh giá đồng thời **thời hạn**, **phạm vi quyền**, **đối tượng nhận**, **khả năng thu hồi**, **cách sử dụng** và **bằng chứng kiểm toán**.

## 1. Hai loại thông tin xác thực

### Bí mật cố định

Bí mật cố định (static secret) là giá trị được tạo một lần hoặc tồn tại qua nhiều lần chạy cho tới khi được thay thế, xoay vòng hoặc thu hồi. Ví dụ gồm API key dài hạn, mật khẩu service account, SSH deploy key, personal access token, registry password và private key được lưu để ký.

Đặc điểm thường gặp:

- Giá trị có thể được lưu trong secret manager và nhiều lần chạy lấy lại cùng một phiên bản.
- Thời hạn hiệu lực thường không gắn trực tiếp với một workflow run; credential có thể tiếp tục dùng được sau khi job kết thúc.
- Khi bị lộ, cần thu hồi hoặc xoay vòng tại hệ thống phát hành credential và cập nhật mọi consumer hợp lệ.
- Có thể khó xác định credential đã được sao chép tới đâu nếu từng được dùng trên nhiều runner hoặc môi trường.
- Thường phù hợp với hệ thống chưa hỗ trợ federation hoặc cấp credential theo yêu cầu, nhưng cần quản lý vòng đời nghiêm ngặt.

### Credential được cấp theo lần chạy

Credential tạm thời (ephemeral/run-scoped credential) được cấp cho một workflow run, job hoặc phiên làm việc cụ thể. Nó thường có thời hạn ngắn, phạm vi quyền giới hạn và được tạo khi workload chứng minh danh tính. Ví dụ gồm token OIDC đổi lấy cloud STS credentials, database user/lease được secret manager tạo theo yêu cầu, token registry ngắn hạn hoặc chứng thư client tạm thời.

Đặc điểm thường gặp:

- Credential được cấp gần thời điểm sử dụng và gắn với danh tính/claim của workload.
- Có thể giới hạn theo repository, workflow, ref, environment, tài nguyên và hành động.
- Hết hiệu lực sau TTL hoặc được thu hồi khi job kết thúc, tùy dịch vụ hỗ trợ.
- Mỗi run/job có thể nhận một credential khác nhau, giúp truy vết và khoanh vùng sự cố.
- Không cần lưu giá trị lâu dài trong repository hoặc cấu hình pipeline nếu cơ chế federation được hỗ trợ.

“Được cấp theo lần chạy” không nhất thiết có nghĩa credential chỉ dùng được đúng một lần. Nhiều token tạm thời có thể được sử dụng nhiều lần trong thời hạn hiệu lực. Điều cần bảo đảm là credential được ràng buộc với workload và phạm vi cụ thể, có TTL hợp lý và không được tái sử dụng ngoài ngữ cảnh đã định.

## 2. So sánh vòng đời và rủi ro

| Tiêu chí | Bí mật cố định | Credential theo lần chạy |
|---|---|---|
| Cách tạo | Tạo thủ công, từ hệ thống nguồn hoặc quy trình cấp credential dài hạn | Broker, identity provider, STS hoặc secret manager cấp khi workload yêu cầu |
| Thời hạn | Thường kéo dài tới khi xoay vòng/thu hồi | Có TTL/lease hoặc session ngắn; có thể gia hạn theo policy |
| Phạm vi | Dễ bị cấu hình dùng chung giữa nhiều job nếu không phân tách | Có thể gắn với run/job, subject, audience, ref, environment và tài nguyên |
| Lưu trữ | Cần lưu trong secret manager hoặc hệ thống bảo vệ khóa | Thường chỉ lưu token gốc/metadata trong thời gian ngắn; credential sinh ra không nên lưu lâu dài |
| Rò rỉ | Có thể tiếp tục bị dùng sau khi job kết thúc cho tới khi thu hồi | Cửa sổ lạm dụng thường ngắn hơn, nhưng vẫn nguy hiểm trong thời gian token còn hiệu lực |
| Thu hồi | Có thể cần thay giá trị ở provider và cập nhật consumer | Có thể thu hồi lease/session hoặc chờ hết TTL; khả năng phụ thuộc dịch vụ |
| Kiểm toán | Cần đối chiếu lần đọc secret và hành động được thực hiện | Có thể liên kết issuance, subject, run ID, lease và hành động tài nguyên |
| Vận hành | Đơn giản hơn ở hệ thống cũ nhưng tốn công xoay vòng và đồng bộ | Cần cấu hình federation/broker, trust policy, TTL, renewal và xử lý lỗi cấp phát |
| Rủi ro chính | Tồn tại lâu, tái sử dụng rộng, khó xác định nơi đã sao chép | Trust policy quá rộng, token bị đánh cắp trong TTL, cấp sai role hoặc renewal không an toàn |

Việc xoay vòng định kỳ một API key cố định không biến nó thành credential theo lần chạy. Xoay vòng thay giá trị cũ bằng giá trị mới theo lịch hoặc sự kiện; cấp theo lần chạy tạo một credential mới có vòng đời gắn với workload hoặc phiên thực thi.

## 3. Mô hình cấp credential theo lần chạy

Một luồng thường gặp sử dụng OIDC federation:

1. Job CI yêu cầu token OIDC từ identity provider của nền tảng.
2. Token chứa issuer, audience, subject và các claim xác định repository, workflow, ref hoặc environment.
3. Job gửi token tới STS hoặc secret broker.
4. Dịch vụ xác minh chữ ký, thời hạn và trust policy; sau đó ánh xạ workload vào role tối thiểu.
5. Dịch vụ cấp credential tạm thời hoặc lease; job dùng credential cho một hành động cụ thể.
6. Credential hết hạn hoặc được thu hồi; audit liên kết việc cấp phát với run/job và tài nguyên đã truy cập.

```mermaid
sequenceDiagram
    participant Job as CI job
    participant IdP as CI identity provider
    participant Broker as STS / secret broker
    participant Service as Registry / database / cloud API
    Job->>IdP: Yêu cầu token cho audience
    IdP-->>Job: OIDC token có claims
    Job->>Broker: Đổi token lấy credential tạm
    Broker->>Broker: Xác minh iss, aud, sub, thời hạn và policy
    alt Workload được phép
        Broker-->>Job: Credential có TTL và quyền giới hạn
        Job->>Service: Thực hiện hành động được cấp
        Service-->>Job: Kết quả
        Broker-->>Job: Hết hạn / thu hồi lease theo policy
    else Không đáp ứng policy
        Broker-->>Job: Từ chối cấp credential
    end
```

Nếu dịch vụ đích hỗ trợ federation trực tiếp, job có thể đổi token lấy credential tạm mà không cần secret store giữ một khóa dài hạn trung gian. Nếu cần secret broker, broker phải xác minh danh tính workload và ghi audit. Không dùng một credential tĩnh có quyền rộng để gọi broker nếu có thể xác thực workload bằng federation.

## 4. Chọn loại credential theo nhu cầu

| Nhu cầu | Lựa chọn ưu tiên | Lưu ý |
|---|---|---|
| Ghi package hoặc container registry | OIDC federation hoặc token registry ngắn hạn | Giới hạn namespace/package và quyền ghi; publish chỉ sau security gate. |
| Truy cập cloud API | Workload identity federation/STS | Ràng buộc issuer, audience, subject, workflow, ref và environment. |
| Kết nối database trong test | Credential động theo lease nếu database/broker hỗ trợ | Tạo user có quyền schema tối thiểu, TTL ngắn và thu hồi sau job. |
| Đọc dependency riêng tư | Token ngắn hạn hoặc credential chỉ đọc | Không dùng token ghi package nếu chỉ cần tải dependency. |
| Ký artifact | Dịch vụ ký/KMS/HSM với quyền ký theo workload | Không xuất private key ra runner nếu có thể gọi dịch vụ ký; giới hạn digest và policy được ký. |
| Kết nối hệ thống cũ chỉ hỗ trợ mật khẩu | Bí mật cố định trong secret manager | Tách theo môi trường, giới hạn consumer, xoay vòng và audit; lập kế hoạch thay thế khi khả thi. |
| SSH tới máy chủ | Chứng thư SSH ngắn hạn hoặc broker cấp session nếu có | Tránh private key dùng chung; giới hạn principal, host và lệnh được phép. |

Không phải mọi secret đều có thể thay bằng token tạm thời. Private key ký có thể cần một vòng đời dài trong HSM nhưng job chỉ được quyền yêu cầu ký theo policy; runner không nhất thiết phải đọc được private key. Đây là cách tách **vòng đời khóa** khỏi **quyền sử dụng khóa**.

## 5. Thiết kế quyền và thời hạn cho credential tạm

### Gắn với workload cụ thể

Credential phải được cấp dựa trên danh tính đã xác minh. Trust policy nên giới hạn issuer, audience, subject, repository, workflow identity, ref/event và environment tùy nền tảng. Không chỉ dựa vào tên branch hoặc actor. Job từ pull request/fork không được nhận role publish hoặc production.

### Quyền tối thiểu

Credential chỉ nên có hành động và tài nguyên cần thiết. Ví dụ, token publish có thể ghi một package trong registry nhưng không xóa package khác, sửa repository hoặc triển khai production. Database lease cho test chỉ cần quyền trên schema thử nghiệm và không được truy cập dữ liệu production.

### TTL phù hợp

TTL nên đủ dài cho hành động hợp lệ nhưng ngắn để giảm cửa sổ lạm dụng. Cần tính đến thời gian job, thời gian chờ, retry và độ trễ của dịch vụ. TTL quá ngắn có thể khiến job thất bại giữa chừng; TTL quá dài làm giảm lợi ích của credential tạm thời.

Nếu job dài hơn TTL, chỉ gia hạn khi workload vẫn đáp ứng policy và danh tính còn hợp lệ. Việc gia hạn không được biến thành cách kéo dài vô hạn. Ghi audit cho lần cấp và gia hạn, giới hạn tổng thời gian lease và thu hồi khi job bị hủy nếu dịch vụ hỗ trợ.

### Tách credential theo job và môi trường

Không cấp một token cho toàn workflow nếu chỉ job publish cần quyền ghi. Verify, publish, deploy staging và deploy production nên nhận credential riêng. Không truyền token từ job trước qua output hoặc artifact; job sau nên tự xác thực và nhận credential của chính nó.

## 6. Quản lý bí mật cố định khi chưa thể thay thế

Một số hệ thống chưa hỗ trợ OIDC, token ngắn hạn hoặc credential động. Trong trường hợp đó, bí mật cố định vẫn có thể được sử dụng nếu có biện pháp bù phù hợp:

- Lưu trong secret manager hoặc secret store có phân quyền, mã hóa và audit; không commit vào repository hoặc bake vào image runner.
- Tạo credential riêng theo ứng dụng, môi trường và nhiệm vụ; không dùng chung một khóa giữa staging và production.
- Chỉ cấp quyền đọc cho job cần; tránh quyền quản trị và quyền ghi nếu chỉ cần đọc.
- Giới hạn nơi sử dụng bằng policy phía dịch vụ nguồn khi có thể, ví dụ IP/network, repository, namespace hoặc resource scope.
- Ghi nhận chủ sở hữu, mục đích, ngày tạo, phiên bản, consumer, thời hạn và lịch xoay vòng.
- Không truyền qua command-line argument, log, output, cache hoặc artifact; chỉ đưa vào tiến trình cần sử dụng.
- Xoay vòng ngay khi nghi lộ; sau khi đổi, thu hồi giá trị cũ ở provider và xác minh mọi consumer đã chuyển.
- Rà soát định kỳ secret không còn dùng, credential có quyền rộng và bản sao có thể tồn tại trên runner hoặc hệ thống log.

Nếu credential cố định có quyền cao, ưu tiên thay thế bằng federation, token tạm hoặc dịch vụ ký/ủy quyền. Trong thời gian chuyển đổi, giới hạn phạm vi và tăng cường giám sát truy cập.

## 7. Không nhầm secret store với cấp credential tạm

Secret manager có thể lưu bí mật cố định, tạo credential động hoặc làm broker xác thực workload. Đây là các chức năng khác nhau. Việc lưu API key dài hạn trong secret manager giúp kiểm soát quyền đọc và audit, nhưng không thay đổi thời hạn của API key. Ngược lại, một broker cấp database lease theo yêu cầu có thể tạo credential riêng và tự thu hồi khi lease hết hạn.

| Chức năng | Điều gì được quản lý | Điều gì không tự động được giải quyết |
|---|---|---|
| Lưu secret cố định | Giá trị, phiên bản, ACL, mã hóa, audit và xoay vòng | Credential vẫn có thể dùng lâu dài nếu provider chưa thu hồi. |
| Phân phối secret | Danh tính được phép đọc, thời điểm và kênh truyền | Job đã được phép đọc vẫn có thể làm lộ giá trị nếu runner bị xâm nhập. |
| Cấp credential động | Tạo credential mới theo policy và TTL | Cần kiểm soát quyền của credential, TTL, renewal và thu hồi. |
| Federation | Xác minh workload token và ánh xạ role | Trust policy quá rộng vẫn có thể cấp quyền sai workload. |
| Quản lý khóa/KMS/HSM | Lưu và sử dụng khóa trong ranh giới bảo vệ | Cần giới hạn ai/ workload được gọi thao tác ký hoặc giải mã. |

Khi thiết kế, hãy ghi rõ secret store đang làm nhiệm vụ nào. Không đánh giá mức độ an toàn chỉ dựa vào việc “đã đưa secret vào vault”.

## 8. Ví dụ pipeline dùng credential theo lần chạy

Ví dụ dưới đây là cấu hình khái niệm, không phải cú pháp của một nhà cung cấp CI hoặc cloud cụ thể:

```yaml
jobs:
  verify:
    permissions:
      repository: read
    secrets: none
    runner: isolated-untrusted
    steps:
      - run: build-test-and-scan
      - run: upload-candidate-artifact-with-digest

  publish:
    needs: [verify]
    condition: verified_release_candidate
    environment: release
    identity: federated-publish-workload
    credential:
      type: temporary
      audience: registry-publish-service
      ttl: short
      permissions:
        - write: designated-package
    steps:
      - run: verify-artifact-digest-and-provenance
      - run: exchange-workload-token-for-registry-credential
      - run: publish-existing-artifact-by-digest
```

Điểm quan trọng là job verify không nhận credential publish. Job publish chỉ được cấp token sau khi điều kiện phát hành đạt và tự xác minh artifact theo digest. Credential tạm chỉ có quyền ghi package được chỉ định. Nếu job bị hủy hoặc token hết hạn, hành động tiếp theo phải bị từ chối; không tự động quay về một API key tĩnh có quyền rộng.

## 9. Ví dụ dùng secret cố định có biện pháp bù

Với một registry cũ chỉ hỗ trợ API key tĩnh, có thể lưu key trong secret manager và giới hạn quyền:

```text
secret: registry/legacy/service-publisher
owner: release-engineering
consumer: publish-job-in-approved-release-workflow
permissions: write-only-to-service-package
environment: release
rotation_interval: defined-by-policy
audit: enabled
```

Đây là metadata minh họa, không phải định dạng cấu hình chuẩn. Giá trị API key được lưu trong secret manager; metadata chỉ mô tả chủ sở hữu, consumer và policy. Job publish phải xác thực workload trước khi đọc secret. Key cần được giới hạn ở package cụ thể, xoay vòng theo chính sách và thu hồi ngay nếu bị lộ. Không đưa giá trị thật vào file metadata, YAML hoặc log.

## 10. Rủi ro đặc thù của credential tạm thời

Credential ngắn hạn giảm thời gian lạm dụng nhưng có một số rủi ro cần quản lý:

### Token bị đánh cắp trong thời hạn hiệu lực

Runner bị xâm nhập có thể đọc token từ biến môi trường, file tạm hoặc process memory và sử dụng nó trước khi hết hạn. Giảm rủi ro bằng runner cách ly, scope hẹp, TTL ngắn, hạn chế process, không log token và thu hồi khi phát hiện sự cố.

### Trust policy quá rộng

Nếu mọi workflow trong tổ chức đều có thể đổi token lấy role publish, token tạm vẫn cấp quyền sai workload. Ràng buộc issuer, audience, subject, repository, workflow, ref và environment; kiểm thử cả trường hợp bị từ chối.

### Credential được gia hạn không giới hạn

Một lease có thể bị gia hạn liên tục hoặc job giữ session lâu sau khi nhiệm vụ kết thúc. Giới hạn TTL tối đa, tổng thời gian, số lần renewal và yêu cầu danh tính vẫn hợp lệ tại mỗi lần gia hạn.

### Job kết thúc nhưng session vẫn tồn tại

Credential có thể còn hiệu lực tới khi TTL hết hoặc session bị thu hồi. Cần dùng cơ chế revoke nếu hỗ trợ, theo dõi session và không giả định hủy job tự động thu hồi mọi credential ở hệ thống ngoài.

### Đồng bộ thời gian và lỗi cấp phát

Sai lệch đồng hồ có thể khiến token chưa có hiệu lực hoặc đã hết hạn. Dịch vụ cấp phát không khả dụng có thể làm job thất bại. Pipeline phải xử lý lỗi rõ ràng, không chuyển sang credential dự phòng có quyền rộng chỉ để tiếp tục phát hành.

## 11. Kiểm toán cấp phát và sử dụng credential

Audit cần nối được credential với đúng lần chạy và hành động:

| Bằng chứng | Trường cần lưu |
|---|---|
| Yêu cầu cấp | Repository, workflow, event, ref, commit SHA, run ID và job ID. |
| Danh tính workload | Issuer, subject, audience và các claim đã xác minh; không lưu token thô. |
| Credential được cấp | Loại credential, role, scope, lease/session ID, thời điểm cấp và thời hạn. |
| Gia hạn/thu hồi | Lần renewal, lý do, người/hệ thống thực hiện và thời điểm revoke/expire. |
| Hành động tài nguyên | Registry/package/database/cloud resource, action, digest và kết quả. |
| Quyết định policy | Policy version, điều kiện khớp, kết quả allow/deny và exception ID nếu có. |

Log của CI, identity provider, broker và hệ thống đích nên có correlation ID hoặc trường liên kết để điều tra. Không ghi giá trị credential, JWT, mật khẩu hoặc private key vào log. Cảnh báo khi credential tạm được dùng sau khi run kết thúc, subject không đúng, quyền vượt phạm vi hoặc một secret cố định được truy cập từ workload không dự kiến.

## 12. Chuyển đổi từ bí mật cố định sang credential theo lần chạy

Không nên thay toàn bộ credential một lần mà chưa hiểu dependency và khả năng của hệ thống đích. Có thể chuyển đổi theo từng loại tài nguyên:

1. **Kiểm kê:** lập danh mục credential cố định, quyền, consumer, môi trường, chủ sở hữu và thời hạn.
2. **Phân loại rủi ro:** ưu tiên credential có quyền cao, dùng chung nhiều job, truy cập production hoặc có lịch sử lưu trong runner/log.
3. **Xác minh hỗ trợ:** kiểm tra dịch vụ có OIDC federation, STS, token ngắn hạn, dynamic secret, certificate broker hoặc API ký hay không.
4. **Thiết kế trust policy:** xác định issuer, audience, subject, workflow/ref/environment và role tối thiểu; định nghĩa TTL và quy trình thu hồi.
5. **Thử nghiệm âm tính:** xác nhận job sai repository, workflow, ref hoặc environment không thể nhận credential.
6. **Chuyển consumer:** cập nhật một job/môi trường trước; theo dõi issuance, hành động và lỗi trong audit.
7. **Thu hồi credential cũ:** chỉ sau khi xác nhận không còn consumer; kiểm tra các bản sao trong secret store, runner, cache, log và cấu hình.
8. **Rà soát định kỳ:** kiểm tra role dư quyền, token TTL, lease chưa thu hồi và credential cố định còn tồn tại.

Trong giai đoạn chuyển đổi, không cho phép job tự động thử credential cố định nếu cấp credential tạm thất bại. Cơ chế fallback đó có thể biến sự cố federation thành đường bypass lâu dài. Nếu cần fallback khẩn cấp, phải có quy trình break-glass độc lập, giới hạn thời gian, người phê duyệt và audit.

## 13. Checklist lựa chọn và vận hành

- [ ] Đã phân loại credential là bí mật cố định, token ngắn hạn, lease động hay workload identity.
- [ ] Credential cố định có owner, consumer, scope, ngày tạo, phiên bản, thời hạn và lịch xoay vòng.
- [ ] Credential theo run/job được ràng buộc với issuer, audience, subject và ngữ cảnh cần thiết.
- [ ] Quyền được giới hạn theo tài nguyên và hành động; không dùng role quản trị chung.
- [ ] TTL đủ cho công việc nhưng giới hạn cửa sổ lạm dụng; renewal có giới hạn và được audit.
- [ ] Job verify không nhận credential publish/deploy; mỗi môi trường dùng role phù hợp.
- [ ] Credential không được lưu trong source, image, workspace, cache, output hoặc artifact.
- [ ] Job không tự chuyển sang credential tĩnh rộng quyền khi cấp phát tạm thời thất bại.
- [ ] Có khả năng thu hồi lease/session hoặc biết rõ thời điểm credential hết hiệu lực.
- [ ] Audit liên kết run/job, workload identity, credential issuance, scope, tài nguyên và hành động mà không lưu giá trị bí mật.
- [ ] Đã kiểm thử token sai issuer/audience/subject, job sai ref/environment, TTL hết hạn và quyền vượt phạm vi.
- [ ] Có kế hoạch chuyển đổi, xoay vòng và thu hồi credential cố định không còn cần thiết.

Bí mật cố định phù hợp khi hệ thống đích chưa hỗ trợ cơ chế cấp phát động, nhưng cần được lưu trữ, phân quyền, xoay vòng và kiểm toán chặt chẽ. Credential theo lần chạy giúp giới hạn thời gian và phạm vi sử dụng khi được ràng buộc với workload và role tối thiểu. Pipeline an toàn nên ưu tiên credential tạm cho các hành động có thể hỗ trợ, đồng thời quản lý các bí mật cố định còn lại theo vòng đời rõ ràng.
