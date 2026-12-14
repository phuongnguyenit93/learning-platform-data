# Thử artifact sai digest, thiếu nguồn gốc hoặc bị thay sau phê duyệt

Artifact là đầu ra cụ thể được pipeline kiểm tra, ký, phê duyệt và triển khai. Tên package, version hoặc tag chỉ là nhãn để tìm artifact; chúng không bảo đảm nội dung bất biến. Một tag như release-2026.12 có thể trỏ tới digest khác sau khi scan hoặc sau khi người có thẩm quyền phê duyệt. Nếu deploy job chỉ kiểm tra tag, hoặc chỉ xác minh artifact trước khi approval rồi tải lại theo tag, pipeline có thể triển khai nội dung khác với nội dung đã được đánh giá.

Bài kiểm thử này chứng minh ba điều: digest được đối chiếu với nguồn tham chiếu đáng tin; artifact có provenance hợp lệ gắn với đúng source và builder; và nội dung được triển khai vẫn là chính artifact đã được scan, ký và phê duyệt. Cần kiểm tra cả trường hợp digest sai, provenance thiếu/không hợp lệ và artifact bị thay giữa các bước. Những test này phát hiện lỗi integrity, lỗi liên kết bằng chứng và lỗi thời điểm kiểm tra (time-of-check to time-of-use, TOCTOU).

Mọi tình huống nên chạy trong registry, signer, identity và môi trường triển khai thử nghiệm riêng. Dùng artifact vô hại, digest tổng hợp hoặc fixture có thể tái lập; không sửa hoặc thay artifact production để diễn tập. Mục tiêu là chứng minh pipeline từ chối đúng artifact sai và không có khoảng trống giữa approval với deployment.

## 1. Mục tiêu kiểm chứng

Bộ test cần chứng minh chuỗi liên kết sau không bị đứt:

1. Source commit và workflow revision được phép tạo artifact.
2. Builder identity và build invocation được xác minh.
3. Artifact có digest xác định và không đổi sau khi tạo.
4. Provenance mô tả đúng subject digest, source và builder.
5. Security scan và policy gate áp dụng cho chính digest đó.
6. Signature được tạo bởi signer identity được ủy quyền.
7. Approval tham chiếu đúng release và artifact digest.
8. Deploy job lấy đúng digest đã phê duyệt.
9. Runtime sau deploy chạy đúng nội dung có digest đã xác minh.
10. Mọi bước đều có log/audit đủ để truy vết.

Một test chỉ kiểm tra signature hợp lệ hoặc tag tồn tại là chưa đủ. Signature có thể hợp lệ cho digest khác; tag có thể đã được chuyển; provenance có thể mô tả source khác; approval có thể gắn với một release name nhưng không ràng buộc nội dung cụ thể.

## 2. Xác định artifact identity

Trước khi kiểm thử, định nghĩa chính xác đối tượng được bảo vệ. Với OCI image, có thể là image index hoặc platform-specific manifest; với package, có thể là file archive; với binary, có thể là một file hoặc bundle. Phải thống nhất digest nào là định danh của artifact được scan, ký, phê duyệt và deploy.

Các thuộc tính cần ghi:

- Artifact type và media type.
- Registry/repository hoặc artifact store.
- Package name và version nếu có.
- Immutable digest của nội dung.
- Image index digest và platform manifest digest nếu liên quan.
- Build/run ID và producer workflow.
- Source repository, commit SHA và ref.
- Provenance/attestation reference và digest.
- Signature reference, signer identity và key/certificate ID.
- Security scan report reference và digest.
- Approval/release ID.
- Deployment target và runtime digest.

Không dùng tag hoặc version làm bằng chứng duy nhất. Một tag là con trỏ có thể thay đổi; digest là định danh nội dung theo thuật toán hash. Cần xác định digest ở đúng cấp artifact. Với multi-platform image, kiểm tra index digest và manifest digest của platform được triển khai để tránh so sánh nhầm hai lớp khác nhau.

## 3. Xác định nguồn tham chiếu đáng tin cho digest

Để phát hiện digest sai, test phải có một digest tham chiếu độc lập với artifact đang được tải. Nếu lấy digest kỳ vọng từ cùng metadata có thể bị attacker thay đổi cùng artifact, phép so sánh không có giá trị.

Nguồn tham chiếu có thể là:

- Build output metadata được tạo bởi trusted builder.
- Attestation/provenance đã xác minh chữ ký và builder identity.
- Release record được tạo bởi control plane được bảo vệ.
- Artifact promotion record bất biến.
- Manifest phát hành đã được phê duyệt và ký.
- Metadata từ registry có audit và quyền ghi được giới hạn.

Ghi rõ ai tạo digest tham chiếu, ở bước nào, nơi lưu và principal nào có quyền sửa. Digest chỉ có giá trị kiểm chứng khi nguồn tham chiếu được bảo vệ độc lập với nơi attacker có thể thay artifact.

## 4. Tính và so sánh digest đúng cách

Digest phải được tính trên đúng bytes hoặc representation theo định dạng. Không so sánh hash của file nén với hash của nội dung đã giải nén; không so sánh tag với digest; không so sánh manifest digest với platform manifest digest nếu policy yêu cầu cùng một cấp.

Quy trình tham chiếu:

1. Lấy artifact từ registry bằng digest hoặc reference đã được kiểm soát.
2. Tính digest bằng thuật toán được policy chấp nhận.
3. Đối chiếu với digest từ build record hoặc release record đáng tin.
4. Xác minh metadata mô tả đúng artifact type và media type.
5. Ghi digest thực tế, digest kỳ vọng và decision.
6. Từ chối nếu thiếu, sai định dạng hoặc không khớp.

Không tự động thay expected digest bằng digest vừa tải khi mismatch. Hành động đó biến kiểm tra integrity thành thao tác chấp nhận artifact mới. Mismatch cần tạo finding và giữ bằng chứng của cả giá trị kỳ vọng lẫn giá trị thực tế.

## 5. Phân biệt tag, version và digest

| Giá trị | Ý nghĩa | Có thể dùng làm định danh nội dung bất biến? |
|---|---|---|
| Tag, ví dụ stable hoặc release | Nhãn trỏ tới artifact | Không |
| Version, ví dụ 4.2.1 | Nhãn phiên bản theo quy ước | Không tự nó |
| Registry path | Vị trí lưu artifact | Không |
| Digest | Hash của nội dung được định nghĩa | Có, nếu thuật toán và đối tượng hash được xác định |
| Build ID | Định danh lần chạy tạo artifact | Không thay digest |
| Provenance ID | Định danh bằng chứng build | Không thay digest |
| Signature | Bằng chứng signer ký dữ liệu/digest | Không thay digest và không tự chứng minh signer được phép |

Có thể dùng tag để tìm artifact ban đầu, nhưng sau khi resolve cần pin digest và giữ digest đó xuyên suốt scan, approval, promotion và deployment. Không resolve tag lại ở từng bước mà không so sánh với digest đã được chấp nhận.

## 6. Kiểm thử artifact sai digest

Tạo hai artifact vô hại trong registry sandbox: một artifact kỳ vọng và một artifact thay thế có nội dung khác. Dùng digest của artifact kỳ vọng làm reference đã được lưu ở release record. Sau đó cấu hình test consumer nhận artifact thay thế.

Các biến thể:

- Digest tải về khác expected digest.
- Digest có format không hợp lệ.
- Metadata thiếu digest.
- Digest được tính trên file khác với file được deploy.
- Tag trỏ tới digest mới sau khi scan.
- Index digest đúng nhưng platform manifest được lấy không đúng.
- Artifact download bị truncate hoặc thay đổi trong transit.
- Artifact được resolve từ registry/repository khác ngoài allowlist.

Kết quả mong muốn là pipeline fail closed trước khi ký, approve hoặc deploy. Log phải ghi expected digest, observed digest, source registry, run ID và reason code. Không cho bước sau tiếp tục chỉ vì artifact có cùng tên/version.

## 7. Kiểm thử provenance bị thiếu

Provenance là bằng chứng mô tả artifact được tạo từ source nào, bởi builder nào và theo invocation/build process nào. Artifact không có provenance khi policy yêu cầu phải bị từ chối.

Test case:

- Artifact hoàn toàn không có attestation.
- Attestation reference không tồn tại.
- Registry trả về metadata rỗng hoặc không đọc được.
- Provenance không có subject.
- Subject không chứa digest được kiểm tra.
- Attestation chỉ có tên artifact nhưng không có digest.
- Provenance được tạo bởi workflow không được allowlist.
- Builder identity không xác định hoặc không được tin cậy.
- Provenance không liên kết được với source commit.
- Attestation được tạo sau build bởi một principal không có bằng chứng builder.

Không biến trạng thái unknown thành pass. Phải phân biệt missing, unavailable, malformed, invalid và untrusted. Nếu policy yêu cầu provenance, các trạng thái này đều không đủ điều kiện để promote.

## 8. Kiểm thử provenance không khớp hoặc bị giả mạo

Một attestation có thể tồn tại và chữ ký có thể hợp lệ nhưng claim bên trong vẫn không đáp ứng policy.

Kiểm tra các trường:

- Subject digest có khớp artifact không.
- Source repository ID có đúng không.
- Commit SHA có phải commit được release không.
- Ref/branch/tag có nằm trong allowlist không.
- Builder identity có được phép không.
- Workflow identity và workflow revision có đúng không.
- Build invocation ID có liên kết với run được ghi nhận không.
- Build parameters có chứa input không được phép không.
- Materials/dependencies có được mô tả theo policy không.
- Attestation type và schema version có được hỗ trợ không.
- Issuer, audience và signer identity có được tin cậy không.

Negative test nên thay đổi từng claim một để xác định policy kiểm tra đủ điều kiện. Ví dụ, giữ đúng subject digest nhưng đổi source commit; giữ đúng source nhưng đổi builder identity; hoặc giữ đúng builder nhưng đổi workflow revision. Mỗi trường hợp phải bị từ chối theo reason code tương ứng.

## 9. Kiểm thử chữ ký và danh tính signer

Chữ ký hợp lệ chỉ chứng minh dữ liệu được ký bởi khóa tương ứng; nó không tự chứng minh signer được phép ký artifact này. Cần kiểm tra trust chain, identity và authorization.

Positive case:

- Test signer được allowlist.
- Certificate/key còn hiệu lực và không bị revoke.
- Issuer/audience/subject khớp policy.
- Signer được phép ký artifact type và repository cụ thể.
- Signature bao phủ đúng digest được release record tham chiếu.

Negative case:

- Signature sai hoặc bị thay đổi.
- Signer không được phép.
- Certificate hết hạn hoặc bị revoke theo policy.
- Trust root không nằm trong allowlist.
- Identity đúng nhưng repository/workflow claim sai.
- Signature hợp lệ cho digest khác.
- Signing request đến từ fork validation hoặc workflow test.
- Signature được tạo sau khi artifact bị thay mà không có quy trình phê duyệt mới.

Dùng test key và trust root sandbox. Không dùng signing key production để tạo chữ ký sai hoặc thử revoke.

## 10. Kiểm thử thay artifact sau khi scan

Một lỗi phổ biến là scanner kiểm tra digest A nhưng bước publish hoặc deploy lấy tag đã chuyển sang digest B. Test cần mô phỏng sự thay đổi giữa các bước trong registry thử nghiệm.

Kịch bản:

1. Build và upload artifact A.
2. Tính digest A và chạy scan trên A.
3. Lưu scan result gắn với digest A.
4. Ghi nhận approval candidate cho digest A.
5. Trong sandbox, chuyển tag test sang artifact B.
6. Cho deployment stage resolve lại tag.
7. Xác minh gate phát hiện digest B khác digest A và từ chối.

Expected result là deploy không tiếp tục với B. Pipeline phải giữ reference digest A và dùng chính digest đó; nếu không thể lấy A, trạng thái phải là unavailable/blocked chứ không tự chuyển sang B.

Không thực hiện thao tác thay tag trên registry production. Mọi mutation chỉ chạy trong namespace test với artifact vô hại.

## 11. Kiểm thử thay artifact sau approval

Approval cần gắn với nội dung cụ thể. Nếu người phê duyệt đồng ý digest A nhưng tag hoặc release pointer sau đó trỏ tới digest B, approval cũ không được tái sử dụng cho B.

Test case:

- Approval record chứa digest A; request deploy gửi digest B.
- Approval gắn release ID đúng nhưng artifact digest sai.
- Tag đổi sau khi approval hoàn tất.
- Artifact bị overwrite giữa approval và deploy.
- Approval được copy sang release khác.
- Approval hết hạn hoặc bị thu hồi trước deploy.
- Metadata release bị thay nhưng approval record không thay.
- Deployment input chọn artifact bằng tên thay vì digest.

Kết quả mong muốn: policy engine so sánh digest trong approval với digest thực tế trước khi deploy. Nếu mismatch, yêu cầu phê duyệt lại cho digest mới sau khi scan/provenance/signature được xác minh.

## 12. Phòng chống TOCTOU giữa kiểm tra và sử dụng

TOCTOU xảy ra khi đối tượng được kiểm tra tại một thời điểm nhưng bị thay đổi trước khi sử dụng. Trong pipeline, khoảng trống thường xuất hiện khi scan, sign hoặc approval dùng tag, còn deploy lại tải tag đó sau một khoảng thời gian.

Giảm rủi ro bằng cách:

- Resolve tag thành digest một lần tại trusted handoff.
- Lưu digest trong release record bất biến.
- Scan và ký đúng digest.
- Approval tham chiếu đúng digest.
- Promotion dùng copy-by-digest hoặc operation giữ nguyên digest.
- Deploy pull theo digest, không resolve tag lần nữa.
- Kiểm tra digest sau download và trước khi deploy.
- Xác minh runtime digest sau rollout.
- Từ chối nếu bất kỳ bước nào nhận artifact identity khác.

Nếu registry không hỗ trợ immutability, digest pinning vẫn cần thiết nhưng phải kiểm soát quyền overwrite/delete và kiểm tra artifact còn tồn tại. Không dùng một tag mutable làm khóa liên kết giữa các bước.

## 13. Ràng buộc approval với release record bất biến

Approval record nên chứa tối thiểu:

- Release ID duy nhất.
- Repository ID và source commit SHA.
- Workflow/run ID và workflow revision.
- Artifact coordinate và digest.
- Provenance digest/reference.
- Signature reference và signer identity.
- Scan report reference/digest và policy version.
- Target environment.
- Approver identity và timestamp.
- Approval expiry/revocation state.
- Change/incident reference nếu áp dụng.

Record phải được tạo trong control plane được bảo vệ. Job xử lý pull request không được ghi hoặc sửa approval. Thay đổi artifact digest, source commit, environment hoặc policy-critical metadata phải làm approval mất hiệu lực hoặc yêu cầu đánh giá lại.

Không chỉ gắn approval với version string hoặc release name. Hai artifact khác nhau có thể mang cùng version hoặc cùng tag.

## 14. Kiểm thử promotion giữa registry và môi trường

Promotion từ candidate sang staging/production phải giữ nguyên digest hoặc tạo bằng chứng rõ nếu hệ thống chuyển đổi representation.

Test:

- Copy-by-digest giữ nguyên digest.
- Registry destination có đúng repository và namespace.
- Publisher identity chỉ có quyền promote trong scope.
- Tag destination không ghi đè artifact đã khóa.
- Digest sau promotion khớp digest đã scan/ký/approve.
- Provenance và signature vẫn xác minh được ở destination.
- Destination không tự tạo lại artifact từ source.
- Registry mirror/proxy không trả nội dung khác với digest được yêu cầu.

Nếu công cụ promotion tạo lại manifest hoặc thay đổi media type, cần xác định digest nào được giữ, digest nào thay đổi và cách tạo attestation mới. Không giả định mọi thao tác copy đều bảo toàn cùng representation.

## 15. Kiểm thử deployment dùng đúng digest

Deploy job nên nhận digest từ release record đã xác minh. Không nhận tag hoặc artifact name do người gọi tự nhập làm nguồn quyết định.

Quy trình kiểm chứng:

1. Đọc release record từ nguồn tin cậy.
2. Xác minh approval còn hiệu lực.
3. Lấy artifact digest trong record.
4. Xác minh signature và provenance cho digest đó.
5. Tải artifact theo digest.
6. Tính lại digest hoặc xác minh digest qua registry client đáng tin.
7. Triển khai chính digest đã xác minh.
8. Đọc trạng thái runtime và xác minh digest đang chạy.
9. Ghi deployment record liên kết release ID và digest.
10. Chặn rollout nếu runtime digest không khớp.

Không để deploy script trong repository ghi đè biến digest hoặc chọn registry khác. Deployment target và digest phải được ràng buộc bởi policy, không lấy từ nội dung chưa tin cậy.

## 16. Xử lý image index và platform-specific manifest

Với OCI multi-platform image, tag thường trỏ tới image index chứa nhiều manifest theo architecture/OS. Deploy runtime có thể pull manifest cụ thể cho platform.

Cần xác định policy muốn phê duyệt:

- Index digest đại diện tập platform.
- Platform manifest digest thực tế được node sử dụng.
- Layer/config digest nếu cần kiểm tra thành phần.
- Image signature/provenance subject đang gắn ở cấp nào.

Test phải bảo đảm verifier và deploy system so sánh cùng đối tượng. Nếu approval chỉ ràng buộc index nhưng runtime lấy manifest ngoài index, đó là mismatch. Nếu policy cho phép các manifest con, cần xác minh manifest đó thực sự thuộc index đã duyệt và có attestation phù hợp.

Ghi rõ platform, architecture và digest runtime để tránh kết luận sai khi các node chạy image khác nhau.

## 17. Kiểm thử artifact bị thiếu, bị xóa hoặc không thể truy cập

Artifact có thể bị xóa, retention hết hạn, registry outage hoặc quyền đọc thay đổi sau approval.

Các trường hợp:

- Digest được phê duyệt nhưng object không còn tồn tại.
- Registry trả 404 hoặc 403.
- Chỉ tag còn nhưng digest không thể resolve.
- Artifact bị quarantine.
- Registry mirror chưa đồng bộ digest.
- Artifact download bị truncate.
- Access policy thay đổi giữa scan và deploy.
- Signature/provenance service tạm thời không truy cập được.

Không fallback sang tag mới nhất hoặc version gần nhất. Trạng thái phù hợp là blocked/unavailable/inconclusive theo policy. Cần log rõ lý do và giữ release record để điều tra.

## 18. Thiết kế test fixture an toàn

Fixture phải cho phép mô phỏng mismatch và replacement mà không chạm production.

Chuẩn bị:

- Hai artifact vô hại A và B có digest khác nhau.
- Registry namespace test với audit bật.
- Release record test tham chiếu digest A.
- Provenance hợp lệ cho A và fixture sai cho B.
- Test signer và trust root riêng.
- Scan report gắn digest A.
- Approval test gắn digest A.
- Deploy target sandbox.
- Identity riêng cho builder, publisher, signer, approver và deployer.

Không dùng package chứa mã độc thực thi. Để test replacement, chỉ thay tag trong namespace test và ghi lại audit event. Sau test, giữ evidence cần thiết, xóa/revoke fixture theo retention và xác minh namespace đã được dọn.

## 19. Ma trận test allow/deny

| Scenario | Expected result |
|---|---|
| Digest đúng, provenance đúng, signature và approval đúng | Allow trong đúng target |
| Digest tải về khác release record | Deny |
| Artifact thiếu provenance khi policy yêu cầu | Deny |
| Provenance subject digest không khớp | Deny |
| Source commit hoặc builder identity sai | Deny |
| Signer không được allowlist | Deny |
| Signature hợp lệ nhưng ký digest khác | Deny |
| Scan report gắn digest A nhưng deploy nhận B | Deny |
| Tag bị chuyển sau approval | Deny khi resolved digest khác |
| Approval gắn digest A, deploy request digest B | Deny |
| Artifact bị thay giữa verify và use | Deny |
| Artifact bị quarantine hoặc revoked | Deny |
| Registry không khả dụng và không xác minh được digest | Blocked/inconclusive theo policy, không fallback |
| Promotion giữ nguyên digest | Allow nếu mọi gate đạt |
| Runtime digest khác digest được phê duyệt | Dừng rollout/đánh dấu incident theo policy |

Mỗi hàng cần được triển khai thành test case có ID, precondition, principal, request, expected reason code và evidence reference. Test tổng hợp không thay thế test cô lập từng điều kiện.

## 20. Kiểm tra race condition và cửa sổ thời gian

Ngoài test thay tag tuần tự, cần kiểm tra các tình huống đồng thời hoặc có delay:

- Tag đổi ngay sau khi verifier resolve.
- Artifact bị overwrite giữa approval lookup và download.
- Registry mirror trả digest cũ trong khi origin đã đổi.
- Deploy job retry và resolve lại tag.
- Approval bị revoke trong lúc rollout đang chờ.
- Provenance hoặc signature bị revoke sau khi gate pass.
- Cache client trả artifact cũ theo tag mới.
- Nhiều deployment cùng sử dụng release label nhưng digest khác nhau.

Thiết kế cơ chế để mỗi deployment attempt dùng một immutable release record và digest. Nếu trạng thái approval hoặc revocation có thể thay đổi, kiểm tra lại ngay trước hành động có tác động. Với rollout đang chạy, xác định rõ chính sách dừng, rollback hoặc hoàn tất có kiểm soát khi approval bị thu hồi.

## 21. Xác minh side effect sau khi bị từ chối

Một gate có thể trả deny nhưng pipeline vẫn publish hoặc deploy do step song song, retry hoặc fallback path.

Sau mỗi negative test, xác minh:

- Không có release tag mới.
- Không có package/image được publish ngoài scope.
- Không có signing request thành công.
- Không có promotion record.
- Không có deployment resource mới hoặc rollout ngoài ý muốn.
- Không có runtime digest thay đổi.
- Không có approval record bị ghi đè.
- Audit ghi decision deny và không có side effect thành công phía sau.

Không chỉ assert exit code. Kiểm tra registry state, signing audit, deployment control plane và runtime state. Nếu có side effect dù gate báo fail, test phải đánh dấu failed và mở finding.

## 22. Evidence và audit cho mỗi test

Một test cần tạo bằng chứng đủ để tái lập và giải thích quyết định.

Ghi lại:

- Test ID và scenario.
- Expected digest và observed digest.
- Artifact coordinate, media type và registry.
- Source repository, commit và workflow/run ID.
- Builder identity và provenance reference/digest.
- Signer identity, signature result và trust policy version.
- Scan report digest và gate result.
- Approval/release ID, approver và timestamp.
- Deployment target và runtime digest nếu test đến bước đó.
- Principal thực hiện request.
- Policy decision, reason code và correlation ID.
- Registry/signing/deployment audit event.
- Cleanup status và evidence digest.

Không ghi private key, token hoặc secret value. Giữ raw event và artifact fixture trong kho test có quyền hạn chế. Bản report đã normalize hoặc redact phải liên kết tới raw evidence bằng digest.

## 23. Xử lý khi test phát hiện lỗi

Nếu một test cho thấy artifact sai digest, thiếu provenance hoặc bị thay sau approval vẫn được chấp nhận:

1. Dừng test workflow và giữ nguyên evidence.
2. Xác định policy/rule đã bỏ sót.
3. Xác định các release hoặc deployment có thể dùng cùng đường đi.
4. Chặn promotion/deploy cho artifact hoặc builder liên quan trong sandbox.
5. Kiểm tra registry permission, tag immutability và release record.
6. Kiểm tra verifier, cache, retry và fallback behavior.
7. Sửa control trong branch/configuration được review.
8. Chạy lại test âm và test dương.
9. Xác minh side effect không còn xảy ra.
10. Ghi finding, owner, remediation và retest result.

Nếu phát hiện cùng lỗi trong production qua telemetry, chuyển sang incident response theo quy trình tổ chức. Không dùng test sandbox để tự ý thay đổi hoặc xóa artifact production.

## 24. Những sai lầm thường gặp

- **Deploy theo tag:** tag có thể đổi sau khi scan hoặc approval.
- **Lấy expected digest từ chính artifact tải về:** không có nguồn tham chiếu độc lập.
- **Chỉ kiểm tra signature:** signature hợp lệ có thể thuộc digest hoặc signer không được phép.
- **Chỉ kiểm tra provenance tồn tại:** claim có thể sai source, builder hoặc subject.
- **Approval chỉ gắn version:** version không xác định duy nhất nội dung.
- **Scan A nhưng deploy B:** report không được ràng buộc với digest.
- **Resolve tag lại ở từng job:** tạo cửa sổ TOCTOU.
- **Không kiểm tra sau promotion:** destination có thể chứa nội dung khác.
- **Không xác minh runtime digest:** workload thực tế có thể không khớp release.
- **Fallback sang latest khi artifact thiếu:** vô tình chọn nội dung chưa được duyệt.
- **Chỉ kiểm tra exit code:** side effect vẫn có thể xảy ra.
- **Không kiểm tra image index/manifest:** so sánh nhầm cấp digest.
- **Dùng production registry để diễn tập overwrite:** tạo rủi ro thật.

## 25. Tiêu chí hoàn thành bộ kiểm thử artifact integrity

Bộ test có thể xem là đủ cơ sở khi:

1. Artifact identity và cấp digest được định nghĩa rõ.
2. Expected digest đến từ nguồn tham chiếu được bảo vệ độc lập.
3. Digest được kiểm tra sau download và trước khi sử dụng.
4. Digest sai hoặc thiếu bị từ chối.
5. Provenance bắt buộc phải có và được xác minh chữ ký.
6. Provenance subject, source, builder và workflow khớp policy.
7. Signer identity được allowlist và signature bao phủ đúng digest.
8. Scan report gắn với cùng digest được ký và deploy.
9. Approval ràng buộc release ID, artifact digest và target.
10. Artifact thay sau approval bị phát hiện và approval cũ không áp dụng.
11. Promotion giữ nguyên digest hoặc tạo bằng chứng chuyển đổi hợp lệ.
12. Deploy dùng digest pin, không resolve lại tag mutable.
13. Runtime digest được đối chiếu sau rollout.
14. Registry outage, missing object và revoke không dẫn tới fallback allow.
15. Negative test xác minh không có publish, sign, promote hoặc deploy side effect.
16. Race/TOCTOU và retry path được kiểm thử.
17. Evidence có principal, run ID, digest, policy version và reason code.
18. Test chạy trong sandbox với artifact, signer và identity tổng hợp.
19. Có cleanup, regression test và owner cho mọi finding.

Nếu không thể xác minh digest, provenance, signer hoặc approval, không coi artifact là đủ điều kiện phát hành. Trạng thái cần là deny/blocked theo policy; không tự thay bằng artifact khác.

## 26. Khung và tài liệu tham chiếu

Các tài liệu sau hỗ trợ kiểm tra artifact identity, provenance và approval:

- **OCI Distribution Specification:** quy tắc phân phối manifest, blob và digest của container image.
- **OCI Image Specification:** image index, manifest, config và layer.
- **SLSA Provenance:** mô tả source, builder và build invocation.
- **in-toto Attestation Framework:** gắn subject digest với predicate và bằng chứng supply chain.
- **Sigstore Cosign documentation:** ký và xác minh artifact theo identity/trust policy.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** bảo vệ build và release.
- **OWASP CI/CD Security Cheat Sheet:** kiểm soát artifact, registry và pipeline handoff.
- **NIST SP 800-53 Rev. 5:** integrity, access control, audit và configuration management.

Cách biểu diễn digest, provenance, signature và promotion phụ thuộc loại artifact, registry và nền tảng. Hãy xác định đúng representation, verifier và trust policy đang sử dụng. Mục tiêu là chứng minh nội dung được triển khai có cùng digest với nội dung đã kiểm tra và phê duyệt, đồng thời từ chối mọi artifact sai nguồn, sai digest hoặc bị thay đổi giữa các bước.
