# Xác minh nội dung khi tải artifact giữa các giai đoạn

Artifact thường đi qua nhiều ranh giới trước khi được chạy: từ job build đến registry nội bộ, từ registry đến kho staging, từ staging sang kho production hoặc từ một vùng mạng sang vùng khác. Mỗi lần tải, sao chép, giải nén, cache hoặc promote đều có thể làm sai lệch nội dung nếu nguồn không đáng tin, dữ liệu bị thay thế, tag bị di chuyển hoặc công cụ chuyển đổi định dạng. Việc kết nối qua HTTPS bảo vệ kênh truyền nhưng không tự chứng minh artifact nhận được chính là artifact đã được build và phê duyệt.

Trong phạm vi **DEVSECOPS_PIPELINE_SECURITY**, cần xác minh nội dung artifact tại mọi điểm nhận và mọi ranh giới chuyển giao. Dùng digest bất biến để định danh nội dung, kiểm tra chữ ký và provenance theo trust policy, xác minh nguồn registry, sau đó ghi nhận kết quả cùng danh tính job và môi trường. Chỉ promote hoặc triển khai khi nội dung nhận được khớp với bằng chứng đã được phê duyệt. Khi kiểm tra thất bại hoặc không đủ bằng chứng, cách xử lý phải là cách ly và điều tra, không tự động bỏ qua.

## 1. Vì sao phải xác minh lại khi artifact đi qua các giai đoạn?

Một pipeline có thể dùng cùng tên artifact ở nhiều nơi nhưng nội dung ở các nơi đó không nhất thiết giống nhau. Rủi ro xuất hiện khi:

- Tag như `latest`, `stable` hoặc `release` bị ghi đè để trỏ sang digest khác.
- Registry trung gian hoặc mirror trả về package/image khác với nội dung đã được phê duyệt.
- Artifact bị thay đổi trong lúc tải, sao chép, giải nén, đóng gói lại hoặc chuyển định dạng.
- Job có quyền ghi registry bị chiếm hoặc token publish bị sử dụng sai mục đích.
- Cache trả về dữ liệu cũ, dữ liệu do job không đáng tin tạo hoặc nội dung không khớp khóa cache.
- Một artifact được copy sang registry khác nhưng metadata, chữ ký hoặc attestation không được giữ liên kết.
- Người vận hành chọn nhầm repository, namespace, version hoặc kiến trúc.
- Hệ thống triển khai dùng tag có thể đổi thay vì digest đã được duyệt.

Vì vậy, kiểm tra ở thời điểm build chưa đủ. Cần xác minh khi nhận artifact từ nguồn, sau khi chuyển qua registry trung gian, trước khi promote, trước khi deploy và khi kiểm tra nội dung đang chạy nếu nền tảng hỗ trợ.

## 2. Phân biệt xác thực kênh truyền và xác minh nội dung

TLS/HTTPS giúp xác thực endpoint theo chứng thư và bảo vệ dữ liệu trên đường truyền khỏi bị đọc hoặc sửa bởi bên thứ ba trong điều kiện trust store và cấu hình TLS hợp lệ. Tuy nhiên, TLS không chứng minh nội dung trên server là nội dung đã được build và review. Nếu tài khoản publish, registry hoặc upstream đã bị chiếm, server có thể gửi nội dung độc hại qua một kết nối HTTPS hoàn toàn hợp lệ.

Các lớp kiểm tra cần phối hợp:

| Lớp | Câu hỏi được trả lời | Giới hạn |
|---|---|---|
| TLS và xác thực endpoint | Có đang kết nối đến máy chủ được xác thực và bảo vệ đường truyền không? | Không chứng minh nội dung artifact là bản đã duyệt. |
| Digest/checksum | Byte hoặc manifest nhận được có khớp định danh nội dung mong đợi không? | Không chứng minh ai tạo nội dung hoặc nội dung có an toàn không. |
| Chữ ký artifact | Nội dung hoặc manifest có được ký bởi khóa/danh tính được tin cậy không? | Cần xác minh trust root, danh tính ký và phạm vi chữ ký. |
| Provenance/attestation | Artifact được tạo từ nguồn, builder, workflow và đầu vào nào? | Chỉ đáng tin nếu bằng chứng và builder được xác minh. |
| Policy/security gate | Artifact có đáp ứng điều kiện phát hành và triển khai không? | Policy phải đúng phạm vi và có bằng chứng đầu vào đầy đủ. |

Không thay thế một lớp bằng lớp khác. HTTPS, digest, chữ ký, provenance và policy giải quyết các câu hỏi khác nhau.

## 3. Định danh artifact bằng digest bất biến

Tag, tên file và version label giúp con người tìm artifact nhưng có thể bị thay đổi. Digest mật mã được tính từ nội dung giúp xác định chính xác artifact cần nhận.

- Với container image, dùng OCI manifest digest hoặc index digest theo yêu cầu platform.
- Với package, binary hoặc archive, dùng checksum như SHA-256 theo định dạng và chính sách tổ chức.
- Với artifact gồm nhiều file, dùng manifest có digest từng file và digest của manifest tổng hợp.
- Với bundle có nhiều image hoặc package, ghi rõ từng digest và quan hệ giữa các thành phần.
- Không lấy digest từ tag tại thời điểm deploy rồi coi đó là digest đã được phê duyệt; lấy digest từ hồ sơ build/provenance hoặc quyết định promotion tin cậy.
- Khi nhận nội dung, tính hoặc yêu cầu registry trả về digest rồi so sánh với digest đã lưu trong hồ sơ.

Ví dụ một image được tham chiếu bằng digest:

```text
registry.example.invalid/platform/service-api@sha256:<approved-manifest-digest>
```

Không dùng placeholder trong cấu hình thật. Digest cần được lấy từ kết quả publish đã xác minh và liên kết với provenance/attestation của đúng lần build.

### Chú ý image đa kiến trúc

OCI index có thể tham chiếu nhiều image manifest con cho các kiến trúc khác nhau. Cần lưu digest của index và xác định digest manifest con được chọn cho runner hoặc cluster đích. Nếu chỉ ghi tag, một môi trường có thể tải image khác với môi trường khác. Nếu policy yêu cầu cùng nội dung theo platform, xác minh cả index lẫn manifest con và ghi lại platform thực tế.

## 4. Xác minh checksum cho package, binary và archive

Với file tải trực tiếp, pipeline có thể tính SHA-256 sau khi tải và so sánh với giá trị mong đợi đã được lưu trong cấu hình hoặc metadata tin cậy.

Ví dụ:

```sh
curl --fail --location --output tool.tar.gz "$APPROVED_URL"
printf '%s  %s\n' "$EXPECTED_SHA256" "tool.tar.gz" | sha256sum --check --status
tar -tzf tool.tar.gz
```

Chỉ giải nén sau khi checksum hợp lệ và sau khi kiểm tra danh sách đường dẫn trong archive. `APPROVED_URL` và `EXPECTED_SHA256` phải đến từ nguồn đã review; không tải binary và checksum từ cùng một endpoint không được xác minh rồi xem đó là hai bằng chứng độc lập. Nếu nhà cung cấp có chữ ký số, xác minh chữ ký bằng khóa công khai đã được thiết lập tin cậy.

Trên Windows, có thể tính hash bằng `Get-FileHash -Algorithm SHA256 -LiteralPath <path>` và so sánh với digest mong đợi trong hồ sơ phát hành. Cần bảo đảm file không bị thay đổi giữa lúc tính hash và lúc công cụ sử dụng; tốt nhất chuyển file vào vùng cách ly chỉ đọc hoặc xác minh ngay trước khi thực thi.

Checksum chỉ xác nhận nội dung khớp với giá trị mong đợi. Nó không chứng minh package an toàn, không có lỗ hổng hoặc được tạo bởi nhà phát hành hợp lệ. Cần kết hợp nguồn, chữ ký, provenance và scan.

## 5. Xác minh chữ ký và provenance trước khi tin cậy

Digest cho biết nội dung nào được nhận; chữ ký và provenance giúp xác định ai tạo nội dung và quá trình nào tạo ra nó.

Trước khi sử dụng artifact:

- Xác minh chữ ký theo trust root, issuer hoặc public key được tổ chức quản lý.
- Kiểm tra subject trong attestation trỏ đúng digest artifact đang nhận.
- Xác minh danh tính builder và workflow được phép tạo loại artifact đó.
- Kiểm tra repository, commit SHA, revision workflow và materials/dependencies.
- Kiểm tra thời hạn, thời điểm ký, trạng thái thu hồi khóa và policy áp dụng.
- Xác minh kết quả security gate, scan và phê duyệt cần thiết.
- Lưu lại kết quả xác minh cùng digest và danh tính job thực hiện.

Chữ ký hợp lệ không tự chứng minh mã nguồn an toàn. Nếu một builder được tin cậy bị chiếm quyền, nó có thể ký artifact sai. Do đó, policy cần ràng buộc cả danh tính ký, builder, nguồn mã, workflow và đầu vào.

Ví dụ lệnh xác minh image bằng công cụ ký:

```sh
cosign verify --key trusted-publisher.pub \
  registry.example.invalid/platform/service-api@sha256:<approved-digest>
```

Đây là ví dụ minh họa cho chế độ xác minh khóa công khai. Trong hệ thống thật, dùng public key/trust root được phân phối và bảo vệ độc lập, kiểm tra output của công cụ, sau đó xác minh thêm provenance theo policy. Không dùng khóa tải kèm artifact hoặc khóa do cùng nguồn chưa xác minh cung cấp.

## 6. Xác minh ở từng ranh giới registry

Một artifact có thể đi qua nhiều registry: registry build, registry dùng chung, mirror vùng, kho staging và kho production. Mỗi ranh giới cần một bước xác minh rõ ràng.

| Ranh giới | Kiểm tra cần thực hiện | Bằng chứng lưu lại |
|---|---|---|
| Builder → registry build | Digest sau publish, chữ ký/provenance, quyền publisher và repository đích | Build run, builder identity, digest, attestation reference |
| Registry build → registry trung gian | Digest nguồn, digest đích, kết quả copy và metadata chữ ký | Source/destination repository, digest trước/sau, công cụ copy và thời điểm |
| Registry trung gian → staging | Digest được phê duyệt, provenance, scan và policy môi trường | Promotion record, approver, gate result, digest |
| Staging → production | Digest đã kiểm thử, phê duyệt production, nguồn và chữ ký | Deployment request, approver, deployer identity, digest và kết quả |
| Registry → runner/cluster | Nội dung được tải khớp digest được chỉ định và policy runtime | Runtime image ID/digest, platform, thời điểm và workload identity |

Không chỉ kiểm tra ở registry đầu tiên. Nếu registry trung gian có thể ghi đè nội dung hoặc quyền publish bị mở rộng, ranh giới đó cần được xác minh độc lập.

## 7. Sao chép artifact giữa các registry

Khi copy image/package giữa registry, mục tiêu là giữ nguyên nội dung đã được phê duyệt và chuyển được các bằng chứng cần thiết. Công cụ copy có thể thay đổi manifest media type, nén layer hoặc metadata tùy tùy chọn và định dạng đích. Vì vậy, không mặc định digest đích luôn giống digest nguồn nếu quá trình chuyển đổi làm thay đổi bytes của manifest.

Quy trình nên áp dụng:

1. Lấy source artifact bằng digest đã phê duyệt, không chỉ bằng tag.
2. Xác minh chữ ký/provenance và quyền đọc source trước khi copy.
3. Dùng công cụ registry-aware có kiểm tra lỗi, tránh giải nén/đóng gói lại nếu không cần.
4. Ghi lại repository nguồn, digest nguồn, repository đích, công cụ và tùy chọn copy.
5. Sau copy, truy vấn hoặc tính digest đích và so sánh với digest nguồn.
6. Nếu digest khác, xác định chính xác thay đổi định dạng/manifest/layer; không tự động chấp nhận.
7. Nếu thay đổi nội dung hoặc manifest là có chủ đích, tạo hồ sơ chuyển đổi mới, xác minh lại nội dung và phát hành attestation phù hợp cho digest đích theo policy.
8. Xác minh chữ ký, referrers/attestations và SBOM đã được giữ hoặc liên kết lại đúng digest.

Với OCI image, nếu copy bảo toàn manifest và blobs thì digest manifest có thể được giữ nguyên. Nếu công cụ chuyển media type hoặc tái tạo manifest, digest có thể thay đổi dù layer bytes giống nhau. Trong trường hợp đó, phải phân biệt digest manifest với digest từng layer/config và ghi nhận phép biến đổi. Không sửa provenance cũ để làm như digest đích chính là subject ban đầu; cần bằng chứng chuyển đổi liên kết hai digest.

## 8. Dùng vùng cách ly trước khi đưa artifact vào registry tin cậy

Artifact mới tải về từ nguồn bên ngoài hoặc được chuyển từ registry chưa được quản lý nên đi qua vùng cách ly (quarantine) trước khi được dùng trong pipeline phát hành.

Vùng cách ly cần:

- Repository hoặc bucket riêng với quyền ghi hạn chế và không cho workload production tải trực tiếp.
- Không tự động chạy hoặc giải nén nội dung chưa xác minh.
- Quét malware, secret, lỗ hổng và cấu trúc package/image theo policy.
- Xác minh digest, chữ ký, provenance, publisher và nguồn phát hành.
- Kiểm tra archive path, symlink, file thực thi và nội dung bất thường trước khi giải nén.
- Ghi người/role đưa artifact vào, nguồn, thời gian, digest và kết quả kiểm tra.
- Chỉ chuyển sang registry tin cậy sau khi gate đạt và có quyết định rõ ràng.

Quarantine không phải là nơi an toàn tuyệt đối. Công cụ scan cũng xử lý dữ liệu không đáng tin; chạy chúng trong sandbox, cập nhật scanner và giới hạn quyền truy cập. Không cấp secret production cho job quét artifact.

## 9. Bảo vệ thao tác tải và giải nén

Artifact có thể gây hại trước cả khi được thực thi. Archive độc hại có thể chứa đường dẫn traversal, symlink, file đặc biệt, kích thước giải nén quá lớn hoặc số lượng file bất thường.

- Tải vào file tạm có tên duy nhất, không ghi đè artifact đã xác minh.
- Kiểm tra HTTP status, redirect, kích thước, content type và nguồn endpoint.
- Giới hạn dung lượng tải, dung lượng giải nén, số file và thời gian xử lý.
- Tính digest trước khi giải nén; xác minh chữ ký/provenance nếu có.
- Kiểm tra danh sách file và từ chối đường dẫn tuyệt đối, `..`, symlink nguy hiểm hoặc file vượt khỏi thư mục đích.
- Giải nén trong thư mục cách ly, quyền hạn chế và không chạy hook tự động.
- Không dùng tên file do nguồn ngoài cung cấp làm đường dẫn đích mà chưa chuẩn hóa.
- Sau khi xác minh, chuyển artifact sang vị trí chỉ đọc hoặc kho nội bộ có định danh digest.

Không chạy installer hoặc script chỉ vì nó nằm trong archive vừa tải. Việc giải nén thành công không chứng minh nội dung đáng tin.

## 10. Xác minh cache và mirror

Cache và mirror tăng tốc độ tải nhưng có thể trả về nội dung cũ hoặc bị đầu độc. Xem nội dung khôi phục từ cache như một đầu vào cần xác minh, tương tự nội dung tải từ registry.

- Cache key cần bao gồm định danh artifact, phiên bản/digest, platform và các đầu vào ảnh hưởng.
- Không dùng cache key chung có thể bị job không đáng tin ghi rồi job phát hành tin cậy đọc.
- Giới hạn writer, reader, namespace và thời gian lưu.
- Xác minh digest sau cache restore; không tin chỉ vì cache key khớp.
- Có thể xóa hoặc vô hiệu hóa cache khi registry/nhà cung cấp thu hồi phiên bản.
- Mirror phải ghi nguồn upstream, digest nhận được, thời gian đồng bộ và danh tính đồng bộ.
- Khi upstream có sự cố, ngừng đồng bộ phiên bản bị ảnh hưởng và đánh dấu artifact liên quan.

Không để cache trở thành nguồn thay thế cho provenance. Một cache hit chỉ cho biết dữ liệu được tìm thấy theo key, không chứng minh ai đã tạo hoặc nội dung có được phê duyệt hay không.

## 11. Giới hạn quyền trong quá trình chuyển giao

Job tải/copy artifact không cần quyền quản trị toàn registry hoặc quyền deploy production. Tách quyền theo tác vụ:

- Job nhận artifact chỉ có quyền đọc repository nguồn cần thiết.
- Job copy chỉ có quyền đọc nguồn và ghi repository đích đã chỉ định.
- Job xác minh có quyền đọc chữ ký/provenance và gọi scanner, không có quyền publish hoặc deploy.
- Job promote có quyền thay đổi channel/tag theo policy, không được sửa bytes artifact.
- Job deploy có quyền lấy digest đã duyệt và cập nhật đúng môi trường.
- Quyền xóa, ghi đè, sửa metadata và quản trị retention được tách riêng.

Ưu tiên workload identity/OIDC và credential ngắn hạn. Không truyền token registry hoặc deploy qua nhiều job nếu không cần. Secret chỉ được cấp cho bước gọi registry; không ghi token vào URL, command line, log hoặc artifact. Audit log cần ghi danh tính, repository, digest, hành động và kết quả.

## 12. Xác minh trước khi promote và triển khai

Trước mỗi lần chuyển artifact sang giai đoạn tiếp theo, policy gate cần xác minh các điều kiện:

1. Digest hiện tại khớp digest được build hoặc digest chuyển đổi đã được phê duyệt.
2. Artifact có provenance/attestation hợp lệ và subject khớp digest.
3. Builder, repository, commit, workflow và materials thuộc nguồn được phép.
4. Chữ ký và trust root hợp lệ; khóa hoặc danh tính ký chưa bị thu hồi.
5. Security scan đạt ngưỡng; ngoại lệ có owner, lý do và thời hạn.
6. Artifact không nằm trong danh sách thu hồi/quarantine và không có cảnh báo compromise chưa xử lý.
7. Môi trường đích, approver và deployer identity phù hợp policy.
8. Manifest triển khai tham chiếu digest bất biến, không chỉ tag.

Nếu một điều kiện bắt buộc không đạt, dừng promotion/deploy và lưu lý do. Không tự động retry bằng cách bỏ qua xác minh, chuyển sang tag khác hoặc tắt security gate. Nếu lỗi do registry tạm thời, có thể retry tải cùng digest; mỗi lần tải lại vẫn phải xác minh nội dung.

## 13. Xử lý khi digest hoặc chữ ký không khớp

Sai digest, chữ ký không hợp lệ hoặc provenance không khớp là tín hiệu cần điều tra. Không coi đây là lỗi mạng thông thường rồi tiếp tục.

1. Dừng job và cách ly artifact vừa nhận; không giải nén hoặc thực thi.
2. Ghi lại source/destination registry, repository, tag, digest mong đợi và digest thực tế.
3. Bảo toàn log, metadata HTTP/registry, thời điểm, danh tính job và công cụ copy/tải.
4. Kiểm tra tag có bị di chuyển, manifest có bị chuyển đổi, mirror có đồng bộ sai hoặc cache có bị đầu độc không.
5. Xác minh chữ ký, trust root, subject và provenance độc lập.
6. Thu hồi credential hoặc tạm khóa quyền ghi nếu có dấu hiệu registry/account bị chiếm.
7. Tìm các artifact khác được tải từ cùng nguồn và các môi trường đã nhận digest liên quan.
8. Chỉ tiếp tục sau khi xác định nguyên nhân, nhận artifact tin cậy và chạy lại toàn bộ policy gate.

Nếu nghi ngờ compromise, kích hoạt quy trình ứng phó sự cố chuỗi cung ứng. Không xóa artifact gốc hoặc log trước khi bảo toàn bằng chứng. Nếu digest thay đổi do chuyển đổi định dạng hợp lệ, cần tài liệu hóa phép biến đổi và xác minh lại digest đích.

## 14. Ví dụ luồng xác minh artifact giữa các giai đoạn

```mermaid
flowchart TD
    A[Build publishes artifact by digest] --> B[Verify build provenance and signature]
    B --> C[Copy to staging registry by digest]
    C --> D[Recalculate / query destination digest]
    D --> E{Digest and evidence valid?}
    E -->|No| Q[Quarantine and investigate]
    E -->|Yes| F[Run scan and policy gates]
    F --> G{Gate passed?}
    G -->|No| Q
    G -->|Yes| H[Approve promotion]
    H --> I[Promote same digest to production registry]
    I --> J[Verify destination again]
    J --> K[Deploy by digest]
    K --> L[Record runtime digest and deployment event]
```

Trong triển khai thực tế, mỗi bước cần dùng định danh digest và ghi kết quả. Nếu registry đích thay đổi manifest, tạo bằng chứng chuyển đổi liên kết digest nguồn và digest đích, sau đó áp dụng policy xác minh cho nội dung mới.

## 15. Checklist xác minh nội dung khi tải và promote

- [ ] Artifact được yêu cầu bằng digest bất biến đã được phê duyệt.
- [ ] Nguồn registry, repository, namespace và endpoint được xác thực.
- [ ] TLS được cấu hình hợp lệ; redirect và endpoint đích được kiểm soát.
- [ ] Digest/checksum được tính hoặc truy vấn sau khi nhận và so sánh với hồ sơ tin cậy.
- [ ] Chữ ký và provenance được xác minh; subject trỏ đúng digest.
- [ ] Quarantine được dùng cho artifact mới hoặc nguồn chưa tin cậy.
- [ ] Archive được kiểm tra đường dẫn, kích thước, symlink và nội dung trước khi giải nén.
- [ ] Registry copy ghi lại digest nguồn/đích và mọi phép chuyển đổi manifest.
- [ ] Signature, attestation, SBOM và referrers được giữ hoặc liên kết lại đúng digest.
- [ ] Cache/mirror có scope, writer, TTL và xác minh digest sau restore.
- [ ] Job tải/copy/scan/promote/deploy có quyền tách biệt và credential ngắn hạn.
- [ ] Policy gate chặn artifact có digest, chữ ký, provenance hoặc scan không hợp lệ.
- [ ] Deploy tham chiếu digest đã xác minh và ghi lại digest thực tế đang chạy.
- [ ] Có quy trình cách ly, bảo toàn bằng chứng và điều tra khi xác minh thất bại.

## 16. Hồ sơ cần lưu cho mỗi lần chuyển giao

Với mỗi lần tải, copy, promote hoặc deploy, lưu:

1. **Định danh artifact:** tên, loại, version/tag, digest mong đợi và digest thực tế.
2. **Nguồn và đích:** registry/repository nguồn, registry/repository đích, endpoint, vùng và thời điểm.
3. **Bằng chứng:** checksum, chữ ký, provenance/attestation, SBOM và kết quả xác minh.
4. **Phép biến đổi:** công cụ copy, tùy chọn media type/compression, digest trước/sau và lý do thay đổi.
5. **Danh tính/quyền:** workload identity, run/job ID, credential reference, quyền đọc/ghi và người phê duyệt.
6. **Security gate:** scan, policy, trạng thái quarantine, ngoại lệ và quyết định promotion.
7. **Triển khai:** môi trường, digest được deploy, deployer, approver, rollout/rollback và digest runtime.
8. **Sự cố:** sai lệch phát hiện, bằng chứng bảo toàn, phạm vi ảnh hưởng, credential thu hồi và kết quả khắc phục.

Rà soát lại khi thêm registry/mirror, thay công cụ copy, đổi định dạng package/image, điều chỉnh cache hoặc thay policy ký. Artifact chỉ nên đi tiếp khi nội dung nhận được được xác minh độc lập và có thể nối với bằng chứng build đã phê duyệt; mỗi ranh giới chuyển giao cần để lại dấu vết kiểm toán rõ ràng.
