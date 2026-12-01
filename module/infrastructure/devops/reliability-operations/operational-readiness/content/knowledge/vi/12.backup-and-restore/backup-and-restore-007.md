# Kiểm tra khóa giải mã và quyền truy cập trong tình huống khẩn cấp

Một bản sao lưu được tạo thành công chưa chắc có thể khôi phục khi xảy ra sự cố. Nếu dữ liệu được mã hóa nhưng khóa giải mã không truy cập được, key management service bị gián đoạn, tài khoản quản trị bị khóa hoặc người có quyền khẩn cấp không thể xác thực, bản backup có thể trở nên vô dụng đúng lúc cần nhất. Vì vậy, đánh giá backup và restore phải kiểm tra cả **khả năng lấy đúng khóa, quyền sử dụng khóa và đường truy cập khẩn cấp**.

Trong Operational Readiness Review (ORR), nhóm cần chứng minh rằng dữ liệu quan trọng có thể được giải mã trong phạm vi RTO/RPO đã thống nhất; quyền truy cập được giới hạn và kiểm toán; quy trình khẩn cấp không phụ thuộc hoàn toàn vào cùng hệ thống identity, mạng hoặc control plane đang gặp sự cố; và việc sử dụng quyền đặc biệt có thể được kiểm soát, ghi nhận, rà soát và thu hồi sau khi phục hồi.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, nội dung này kết nối quy trình sao lưu và khôi phục với quản lý khóa, danh tính, quyền truy cập và ứng phó sự cố. Bài học tập trung vào việc kiểm tra khóa giải mã và quyền truy cập trong tình huống khẩn cấp để nhóm biết chính xác dữ liệu nào có thể khôi phục, ai có thể thực hiện, cần những phụ thuộc nào và bằng chứng nào xác nhận quy trình hoạt động.

## 1. Vì sao khóa giải mã và quyền truy cập quyết định khả năng restore?

Backup thường được bảo vệ bằng mã hóa khi lưu trữ và có thể được mã hóa thêm ở cấp ứng dụng, database hoặc file. Khi restore, hệ thống phải có đủ các thành phần để đọc dữ liệu:

- Bản backup còn nguyên vẹn và có thể truy cập.
- Metadata cho biết định dạng, phiên bản, thuật toán và key identifier cần dùng.
- Khóa hoặc dịch vụ quản lý khóa có thể giải mã key material được bảo vệ.
- Danh tính của workload hoặc operator được xác thực.
- Policy cho phép đúng thao tác giải mã trong đúng phạm vi.
- Network path, endpoint, quota và control plane cần thiết còn hoạt động.
- Công cụ và phiên bản phần mềm tương thích với dữ liệu được khôi phục.

Chỉ cần một mắt xích bị thiếu, restore có thể dừng. Ví dụ, file backup được tải xuống thành công nhưng data encryption key (DEK) đã được bọc bằng một key encryption key (KEK) trong KMS mà tài khoản khôi phục không còn quyền sử dụng. Dữ liệu vẫn còn trên storage, nhưng ứng dụng không thể giải mã.

Một tình huống khác là người vận hành có quyền đọc backup nhưng không có quyền gọi thao tác decrypt; hoặc người có quyền decrypt lại không thể truy cập storage. Quyền truy cập cần được thiết kế cho toàn bộ quy trình và phân tách theo nhiệm vụ.

## 2. Phân biệt key material, key metadata và quyền sử dụng khóa

Các khái niệm thường bị nhầm lẫn:

- **Key material:** giá trị mật mã thực tế được dùng để mã hóa, giải mã, ký hoặc xác minh.
- **Key metadata:** tên hoặc ID, thuật toán, mục đích, trạng thái, phiên bản, thời hạn và thông tin quản trị của khóa.
- **Key policy/access policy:** quy tắc xác định danh tính nào được thực hiện hành động nào trên khóa.
- **Key version:** một phiên bản của khóa hoặc bộ key material gắn với một giai đoạn mã hóa cụ thể.
- **Key wrapping:** mã hóa một khóa bằng một khóa khác để có thể lưu hoặc truyền khóa đó an toàn.
- **Key recovery:** khôi phục khả năng sử dụng khóa sau khi mất quyền, lỗi dịch vụ, lỗi thiết bị hoặc sự cố vận hành theo cơ chế được hỗ trợ.

Biết key ID không có nghĩa có thể giải mã. Có quyền xem metadata cũng không đồng nghĩa có quyền decrypt. Có quyền gọi decrypt cũng không nhất thiết có thể export key material. Các dịch vụ KMS được quản lý thường giữ key material trong ranh giới bảo vệ của nhà cung cấp và chỉ cung cấp thao tác mật mã; khả năng export hoặc backup khóa phụ thuộc loại key và dịch vụ cụ thể.

Không nên thiết kế quy trình bằng giả định rằng mọi khóa đều có thể tải xuống và sao chép thành một file. Với managed KMS, khả năng phục hồi có thể dựa vào độ bền và kiến trúc của dịch vụ, multi-region key, account recovery, policy, support process hoặc cơ chế backup được nhà cung cấp hỗ trợ.

## 3. Hiểu key hierarchy và envelope encryption

Nhiều hệ thống không dùng một khóa chính để trực tiếp mã hóa toàn bộ dữ liệu. Thay vào đó, chúng dùng envelope encryption:

- DEK mã hóa dữ liệu hoặc một phần dữ liệu.
- KEK mã hóa (wrap) DEK.
- KMS hoặc HSM bảo vệ KEK và thực hiện thao tác unwrap theo policy.
- Backup lưu dữ liệu đã mã hóa cùng DEK đã được bọc và metadata cần thiết.

Luồng minh họa:

~~~mermaid
flowchart TD
    D["Dữ liệu gốc"] --> E["Mã hóa bằng DEK"]
    K["KMS / HSM giữ KEK"] --> W["Wrap DEK bằng KEK"]
    E --> C["Ciphertext"]
    W --> WD["Wrapped DEK"]
    C --> B["Backup"]
    WD --> B
    M["Metadata: key ID, version, algorithm"] --> B
    B --> R["Restore process"]
    R --> U["KMS unwrap DEK"]
    U --> P["Giải mã ciphertext"]
    P --> O["Dữ liệu khôi phục"]
~~~

Trong mô hình này, backup cần giữ ciphertext, wrapped DEK và metadata. Khi restore, danh tính được phép phải gọi được thao tác unwrap hoặc decrypt trên đúng KEK. Nếu KEK bị vô hiệu hóa, xóa, mất quyền truy cập hoặc nằm trong một vùng không khả dụng, DEK không thể được mở và dữ liệu không thể giải mã.

Một số hệ thống có nhiều lớp khóa, chẳng hạn khóa của ứng dụng, khóa của database và khóa của storage. Cần vẽ đầy đủ chuỗi phụ thuộc thay vì chỉ ghi “backup encrypted”.

### Bảng kiểm kê khóa cho dữ liệu backup

| Trường | Nội dung cần ghi |
|---|---|
| Data set | Database, bucket, volume, archive hoặc tập dữ liệu |
| Backup identifier | ID, thời điểm, loại full/incremental và vị trí |
| Encryption layer | Storage, database, application hoặc file-level |
| Key identifier | ID/ARN/resource name theo nền tảng, không phải giá trị khóa |
| Key version | Phiên bản cần thiết để giải mã bản backup |
| Key owner | Nhóm chịu trách nhiệm vòng đời khóa |
| Key manager | KMS, HSM, external key manager hoặc cơ chế được phê duyệt |
| Recovery dependency | Identity, policy, region, account, network, HSM quorum hoặc provider |
| Retention requirement | Thời gian cần giữ khóa để giải mã các backup còn hiệu lực |
| Restore evidence | Lần gần nhất đã giải mã và xác minh dữ liệu |

## 4. Phân loại khóa theo vai trò và cách quản lý

Không phải mọi khóa đều có cùng yêu cầu:

| Loại khóa | Mục đích | Điều cần kiểm tra khi restore |
|---|---|---|
| Data encryption key (DEK) | Mã hóa dữ liệu hoặc file | DEK hoặc wrapped DEK có đi kèm backup không; có thể unwrap không? |
| Key encryption key (KEK) | Bọc DEK hoặc khóa cấp dưới | KMS/HSM còn khả dụng và policy cho phép unwrap không? |
| Root/master key | Bảo vệ tầng khóa cao hơn | Cơ chế bảo vệ, recovery, quorum và custody có hoạt động không? |
| Database encryption key | Mã hóa tablespace, volume hoặc backup database | Database engine có thể truy cập đúng key provider và version không? |
| Object/storage key | Mã hóa object, bucket hoặc volume | Tài khoản và key scope có đúng với vị trí backup không? |
| Application-level key | Mã hóa trường dữ liệu hoặc payload | Phiên bản ứng dụng và key mapping có tương thích không? |
| Signing key | Ký artifact, token hoặc sự kiện | Khôi phục có cần private key hay chỉ public key để xác minh? |
| TLS private key | Xác thực endpoint và mã hóa phiên | Certificate, private key và chain có còn hiệu lực không? |

Khóa ký và khóa mã hóa có mục đích khác nhau. Không cấp quyền decrypt chỉ vì một workload cần verify chữ ký; cũng không dùng chung key material giữa môi trường hoặc mục đích khác nhau nếu không có thiết kế và phê duyệt rõ ràng.

## 5. Vòng đời khóa và ảnh hưởng đến backup dài hạn

Vòng đời khóa thường gồm:

1. Tạo khóa hoặc tiếp nhận khóa theo quy trình được phê duyệt.
2. Đăng ký owner, mục đích, thuật toán, phạm vi và chính sách.
3. Cấp quyền sử dụng và quản trị.
4. Dùng khóa để mã hóa hoặc giải mã theo nhu cầu.
5. Theo dõi truy cập, trạng thái và thời hạn.
6. Rotation hoặc thay phiên bản khi đến lịch hoặc có sự cố.
7. Giữ khả năng giải mã dữ liệu cũ trong thời gian retention yêu cầu.
8. Thu hồi hoặc hủy khóa khi không còn nghĩa vụ sử dụng và đã kiểm tra ảnh hưởng.

Rotation không đồng nghĩa có thể xóa phiên bản cũ ngay. Một bản backup tạo cách đây hai năm có thể vẫn cần key version cũ để restore. Nếu xóa hoặc destroy phiên bản đó trước khi hết retention, dữ liệu có thể mất khả năng giải mã vĩnh viễn.

Với mỗi key version, xác định:

- Bản backup hoặc dữ liệu nào đang phụ thuộc.
- Thời điểm cuối cùng dữ liệu cần được giải mã.
- Cách giữ quyền truy cập trong thời gian retention.
- Có thể re-encrypt hoặc migrate dữ liệu sang key mới không.
- Ai phê duyệt disable, schedule deletion hoặc destroy.
- Có cách khôi phục khi key bị disable nhầm hay không.

Nếu key version được phép xóa theo lịch, phải có cảnh báo, thời gian chờ, người phê duyệt và kiểm tra consumer trước khi hủy. Việc hủy key material có thể không thể đảo ngược.

## 6. Những tình huống khẩn cấp có thể làm mất khả năng giải mã

Hãy phân loại các tình huống theo nguyên nhân:

| Tình huống | Triệu chứng | Rủi ro với restore |
|---|---|---|
| KMS outage | API encrypt/decrypt/unwrap timeout hoặc lỗi | Không thể mở DEK trong thời gian sự cố |
| Region outage | Endpoint KMS hoặc storage của vùng chính không truy cập được | Backup ở vùng khác nhưng key không khả dụng |
| Account/project suspension | Workload không gọi được tài nguyên hoặc policy | Không thể truy cập key dù key material còn |
| IAM lockout | Nhóm vận hành hoặc workload mất quyền | Không thực hiện được decrypt hoặc quản trị |
| Key disabled | Key còn tồn tại nhưng không cho phép thao tác | Backup cũ không giải mã được |
| Key scheduled for deletion/destroyed | Phiên bản khóa sắp hoặc đã bị hủy | Mất khả năng giải mã dữ liệu phụ thuộc |
| HSM/quorum failure | Không đủ thiết bị hoặc thành viên để thực hiện thao tác | Không thể mở khóa hoặc thực hiện thao tác nhạy cảm |
| Credential/identity provider outage | Không cấp được token hoặc xác thực | Operator và workload không gọi được KMS |
| Network/DNS failure | Không phân giải hoặc kết nối endpoint key manager | Quy trình restore bị gián đoạn |
| Key policy drift | Policy bị thay đổi, deny hoặc principal sai | Tài khoản đúng vẫn bị từ chối |
| Rotation lỗi | Backup dùng key version không được consumer nhận diện | Restore thất bại hoặc giải mã sai phiên bản |
| Key compromise | Khóa hoặc credential bị nghi ngờ lộ | Cần thu hồi và chuyển đổi có kiểm soát, đồng thời bảo toàn khả năng phục hồi dữ liệu |

Phải phân biệt **key unavailable** với **access denied** và **key material destroyed**. Mỗi tình huống có cách xử lý khác nhau. Retry không giải quyết được một policy deny; mở rộng quyền không giải quyết được key đã bị hủy; và tạo key mới không tự động giải mã được ciphertext cũ.

## 7. Vẽ dependency map cho quy trình decrypt và restore

Với từng backup quan trọng, vẽ các thành phần cần thiết để khôi phục. Ví dụ:

~~~mermaid
flowchart TD
    OP["Operator / Recovery workload"] --> ID["Identity provider / workload identity"]
    ID --> IAM["IAM / key policy"]
    OP --> ST["Backup storage"]
    ST --> C["Encrypted backup + wrapped DEK"]
    OP --> KM["KMS / HSM"]
    IAM --> KM
    KM -->|Unwrap DEK| C
    C --> R["Restore tool / database engine"]
    R --> V["Integrity and application validation"]
    V --> S["Recovered service"]
    N["DNS / network / private endpoint"] -. "Kết nối bắt buộc" .-> ST
    N -. "Kết nối bắt buộc" .-> KM
~~~

Đánh dấu rõ:

- Thành phần nào nằm trong cùng region, account, tenant hoặc failure domain.
- Endpoint nào cần truy cập từ môi trường DR.
- Danh tính nào được dùng cho storage và KMS.
- Policy nào cho phép read backup, decrypt hoặc unwrap.
- Key version và thuật toán nào được yêu cầu.
- Thành phần nào có thể vận hành khi control plane chính lỗi.
- Kênh quan sát, log và liên lạc nào độc lập với môi trường gặp sự cố.

Nếu backup được sao chép sang tài khoản DR nhưng key vẫn chỉ có thể dùng từ tài khoản nguồn, cần có thiết kế multi-account hoặc cross-account access đã được kiểm thử. Nếu dùng external key manager, phải tính cả kết nối và availability của nhà cung cấp đó.

## 8. Tách quyền sử dụng khóa khỏi quyền quản trị khóa

Một trong những kiểm soát quan trọng là tách nhiệm vụ:

- **Key user:** workload hoặc role được phép gọi encrypt/decrypt/unwrap trong phạm vi cụ thể.
- **Key administrator:** quản lý policy, rotation, enable/disable và cấu hình khóa.
- **Backup operator:** quản lý job và vị trí backup, nhưng không mặc định có quyền decrypt mọi dữ liệu.
- **Restore operator:** thực hiện restore theo quy trình được phê duyệt và dùng danh tính có phạm vi tạm thời.
- **Security/audit reviewer:** kiểm tra truy cập, policy và bằng chứng mà không cần xem key material.
- **Break-glass approver:** phê duyệt hoặc kích hoạt quyền khẩn cấp theo cơ chế dual control.

Không nên cấp một role vừa có thể xóa backup, destroy key, thay policy và thực hiện restore mà không có kiểm soát bổ sung. Nếu một danh tính bị xâm phạm, quyền quá rộng có thể làm mất cả dữ liệu lẫn khả năng phục hồi.

### Ma trận quyền tham khảo

| Vai trò | Đọc backup | Decrypt/unwrap | Thay key policy | Disable/destroy key | Phê duyệt quyền khẩn cấp |
|---|---:|---:|---:|---:|---:|
| Backup job identity | Có, đúng vị trí | Theo nhu cầu backup | Không | Không | Không |
| Restore workload | Có, đúng tập backup | Có, đúng key/version | Không | Không | Không |
| Key administrator | Theo nhiệm vụ | Không mặc định | Có, theo quy trình | Có điều kiện và phê duyệt | Không tự phê duyệt chính mình |
| Security auditor | Metadata/log | Không | Đọc policy | Không | Rà soát |
| Incident commander | Theo nhiệm vụ | Không mặc định | Không mặc định | Không mặc định | Điều phối theo RACI |
| Emergency recovery role | Theo thời hạn và phạm vi | Có, đúng tài nguyên | Không mặc định | Không | Được kích hoạt theo dual control |

Ma trận chỉ là mẫu. Nền tảng có thể gộp hoặc tách các hành động khác nhau; phải đối chiếu policy thực tế và quyền hiệu lực được kế thừa.

## 9. Thiết kế quyền tối thiểu cho restore

Quyền giải mã nên được giới hạn theo:

- Principal hoặc workload identity cụ thể.
- Key identifier và key version cần dùng.
- Hành động cụ thể, chẳng hạn decrypt hoặc unwrap.
- Backup set, bucket, database hoặc môi trường.
- Thời gian có hiệu lực, nếu nền tảng hỗ trợ quyền tạm thời.
- Điều kiện network, device, approval hoặc context phù hợp.
- Mục đích và incident/change record liên quan.

Restore workload thường không cần quyền list hoặc decrypt tất cả key trong tổ chức. Nó cần đúng key cho tập dữ liệu đang khôi phục. Không dùng wildcard rộng như “mọi key trong account” chỉ để làm quy trình restore thuận tiện.

Kiểm tra quyền hiệu lực thay vì chỉ xem một policy đơn lẻ:

- Policy gắn trực tiếp vào key.
- IAM role và group membership.
- Resource policy hoặc grant.
- Permission boundary, organization policy và explicit deny.
- Trust relationship của workload identity.
- Điều kiện vùng, account, endpoint và network.
- Token scope và thời hạn.

Thử cả hai trường hợp: danh tính hợp lệ được phép decrypt đúng key; danh tính khác hoặc môi trường khác bị từ chối. Lưu kết quả allow/deny và request ID, không lưu plaintext key hoặc dữ liệu nhạy cảm.

## 10. Xác thực trong tình huống khẩn cấp

Đường xác thực bình thường có thể phụ thuộc vào identity provider, federation, VPN hoặc control plane đang bị lỗi. Quy trình khẩn cấp phải xác định cách operator hoặc recovery workload có thể chứng minh danh tính khi các phụ thuộc này không sẵn sàng.

Các câu hỏi cần trả lời:

- Operator xác thực bằng danh tính cá nhân hay tài khoản dùng chung?
- Workload identity ở vùng DR có thể lấy token khi vùng chính lỗi không?
- MFA hoặc hardware security key có phụ thuộc vào một dịch vụ duy nhất không?
- Credential khẩn cấp được lưu giữ ở đâu, ai có quyền truy cập và cách kiểm kê?
- Có kênh truy cập ngoài băng (out-of-band) được phê duyệt không?
- Quyền tạm thời được cấp bởi ai và tự hết hạn khi nào?
- Làm sao ghi nhận hoạt động nếu hệ thống audit chính không truy cập được?
- Sau khi dùng quyền khẩn cấp, cần rotate hoặc revoke những credential nào?

Đường khẩn cấp phải được kiểm tra độc lập với đường bình thường. Nếu break-glass account vẫn yêu cầu token từ chính identity provider đang outage, nó không giải quyết được tình huống đó.

Không vì lý do khẩn cấp mà bỏ qua xác minh danh tính. Một quy trình không xác thực người sử dụng có thể biến sự cố availability thành sự cố bảo mật nghiêm trọng hơn.

## 11. Break-glass access: quyền khẩn cấp có kiểm soát

Break-glass access là cơ chế truy cập đặc biệt dùng khi quy trình bình thường không thể thực hiện được. Nó có thể cho phép khôi phục quyền, truy cập KMS/HSM, thay đổi policy hoặc thực hiện thao tác restore có rủi ro cao.

Một thiết kế break-glass nên có:

1. **Mục đích giới hạn:** chỉ dùng cho tình huống đã định nghĩa, không dùng như đường truy cập hàng ngày.
2. **Danh sách người được chỉ định:** có owner, người thay thế và kênh liên hệ.
3. **Xác minh mạnh:** MFA, hardware key, xác nhận qua kênh độc lập hoặc quy trình định danh được phê duyệt.
4. **Dual control:** yêu cầu hai người độc lập cho thao tác nhạy cảm khi phù hợp.
5. **Quyền tối thiểu:** chỉ mở tài nguyên và hành động cần thiết.
6. **Thời hạn:** quyền tạm thời tự hết hạn hoặc được thu hồi sau cửa sổ khẩn cấp.
7. **Audit:** ghi người yêu cầu, người phê duyệt, lý do, incident ID, hành động và thời điểm.
8. **Giám sát:** cảnh báo ngay khi quyền được kích hoạt hoặc sử dụng.
9. **Kiểm tra định kỳ:** xác nhận credential còn dùng được, người giữ quyền còn phù hợp và runbook còn chính xác.
10. **Post-incident review:** thu hồi quyền, rotate credential nếu cần và rà soát mọi thao tác.

### Ví dụ quy trình break-glass

~~~text
Incident declared
      |
      v
Normal identity/key path unavailable?
      |
      +-- No --> Use standard restore role
      |
      +-- Yes
            |
            v
Incident commander confirms need
            |
            v
Two authorized people verify identity and scope
            |
            v
Activate time-limited emergency role
            |
            v
Restore only approved backup/key resources
            |
            v
Record actions and validate recovered data
            |
            v
Revoke emergency role, rotate credentials if needed
            |
            v
Review audit trail and close incident actions
~~~

Không lưu mật khẩu, seed, recovery code hoặc private key dạng plaintext trong runbook, wiki, ticket hoặc file chia sẻ. Cơ chế lưu giữ emergency credential phải tuân theo chính sách bảo mật, kiểm soát vật lý và kiểm toán của tổ chức.

## 12. Dual control, quorum và custody

Với key material có mức độ quan trọng cao, một người không nên tự ý khôi phục, export hoặc hủy khóa. Dual control yêu cầu hai người hoặc hai vai trò độc lập tham gia; quorum có thể yêu cầu một số lượng thành viên tối thiểu để thực hiện thao tác.

Các mô hình có thể gặp:

- Hai người cùng phê duyệt một yêu cầu.
- M-of-N custodians cùng tham gia mở thiết bị hoặc kích hoạt thao tác HSM.
- Một người yêu cầu, người khác phê duyệt, hệ thống tự động thực hiện.
- Tách vai trò bảo mật, vận hành và quản trị khóa.

Khi thiết kế quorum, cần xác định:

- Số người tối thiểu để thực hiện thao tác.
- Cách xác minh mỗi người độc lập.
- Cách thay thế khi một custodian vắng mặt.
- Cách xử lý khi không đủ quorum trong sự cố.
- Cách ghi nhận việc sử dụng và kiểm kê sau đó.
- Cách bảo vệ bản sao hoặc thành phần được phân chia.

Quorum quá thấp làm tăng nguy cơ lạm dụng; quorum quá cao có thể khiến restore không thể thực hiện ngoài giờ hoặc khi nhiều người cùng bị ảnh hưởng. Cần cân bằng với RTO, lịch trực và phân bố địa lý.

## 13. Khôi phục khóa trong KMS hoặc HSM

Khả năng khôi phục phụ thuộc loại dịch vụ:

### Managed KMS

Với managed KMS, nhà cung cấp thường chịu trách nhiệm bảo vệ key material trong hạ tầng dịch vụ. Người dùng quản lý key resource, policy, trạng thái, version hoặc replication theo tính năng được hỗ trợ.

Kiểm tra:

- KMS có hỗ trợ multi-region, replica key hoặc cross-account use không?
- Region dự phòng có thể gọi đúng key version không?
- Policy và grant có được đồng bộ hoặc phải cấu hình riêng?
- Account suspension hoặc organization policy có ảnh hưởng cả hai vùng không?
- Có thao tác disable, schedule deletion hoặc cancel deletion nào cần bảo vệ không?
- Nhà cung cấp có quy trình hỗ trợ khi KMS control plane gặp sự cố không?
- Có giới hạn quota hoặc request rate cho decrypt/unwrap khi restore lớn không?

Không giả định có thể export hoặc tải backup key material từ managed KMS. Hãy dựa trên khả năng phục hồi chính thức của dịch vụ và kiểm thử bằng một bản backup thực tế.

### HSM do tổ chức quản lý

Với HSM, cần kiểm tra:

- Thiết bị, firmware, partition và key slot.
- Backup domain hoặc cơ chế sao lưu được nhà sản xuất hỗ trợ.
- Quorum hoặc M-of-N key custodians.
- Smart card, token hoặc thiết bị xác thực của người quản trị.
- Vị trí lưu bản sao, điều kiện vật lý và người giữ.
- Khả năng khôi phục trên thiết bị thay thế hoặc site DR.
- Tính tương thích firmware, partition và policy.
- Quy trình thay thế thiết bị hỏng và thời gian nhà cung cấp hỗ trợ.

Không tự sao chép key material theo cách không được HSM hỗ trợ. Một bản sao không thể import hoặc thiếu quorum không có giá trị phục hồi.

### External key manager / BYOK / HYOK

Nếu tổ chức mang khóa của mình vào cloud hoặc giữ key manager bên ngoài, phải tính thêm:

- Khả năng truy cập từ region/account DR.
- Availability và network dependency của key manager bên ngoài.
- Quyền và trách nhiệm giữa tổ chức với cloud provider.
- Cách xử lý khi key manager hoặc hợp đồng/provider không sẵn sàng.
- Quy trình cập nhật, rotate và thu hồi key.
- Khả năng restore dữ liệu đã mã hóa khi chuyển nền tảng hoặc thay provider.

## 14. Chuẩn bị quyền và khóa trước khi restore

Trước khi bắt đầu restore, thực hiện kiểm tra theo thứ tự:

1. Xác định backup set và thời điểm cần phục hồi.
2. Xác định encryption layer và key identifier/version.
3. Xác nhận key đang enabled và có thể dùng cho decrypt/unwrap.
4. Xác nhận danh tính restore workload/operator có quyền tối thiểu.
5. Xác nhận identity provider, token issuer hoặc break-glass path hoạt động.
6. Xác nhận network, DNS, private endpoint và firewall cho cả storage lẫn KMS.
7. Xác nhận quota và rate limit đủ cho quy mô restore.
8. Xác nhận công cụ restore hỗ trợ format, algorithm và key version.
9. Kiểm tra audit log và alert đang hoạt động hoặc có kênh ghi nhận thay thế.
10. Ghi lại người xác nhận, thời điểm và kết quả trước khi giải mã dữ liệu thật.

Nên thử một thao tác decrypt/unwrap có kiểm soát bằng đúng danh tính và key version cần dùng. Không chỉ thử bằng tài khoản quản trị có quyền rộng; điều đó không chứng minh recovery role thực tế có đủ quyền.

## 15. Quy trình restore có kiểm soát

Một quy trình restore an toàn cần kết hợp kiểm tra dữ liệu, khóa và quyền:

### Giai đoạn A: xác định phạm vi

- Xác định hệ thống, dataset, backup point và mục tiêu RPO.
- Xác định thời gian khôi phục và mục tiêu RTO.
- Chọn môi trường restore, tài khoản, region và storage đích.
- Xác định ai là incident commander, restore operator và key custodian.

### Giai đoạn B: kiểm tra quyền và khóa

- Xác minh danh tính bằng đường chuẩn hoặc break-glass đã phê duyệt.
- Kiểm tra quyền đọc backup và quyền decrypt/unwrap.
- Kiểm tra key ID, version, trạng thái và thuật toán.
- Xác nhận key manager, network và quota có thể phục vụ.
- Ghi lại request ID hoặc audit reference.

### Giai đoạn C: khôi phục

- Đọc backup vào môi trường cách ly phù hợp.
- Giải mã bằng đúng key/version qua cơ chế được phê duyệt.
- Khôi phục dữ liệu và log theo thứ tự cần thiết.
- Giữ nguyên bản gốc và log phục vụ điều tra.
- Tránh mở lưu lượng production khi chưa xác minh tính toàn vẹn.

### Giai đoạn D: xác minh

- Kiểm tra checksum, manifest, record count hoặc integrity check phù hợp.
- Kiểm tra schema, index, transaction log và mốc dữ liệu.
- Đối soát các giao dịch quan trọng và khoảng thời gian có thể mất dữ liệu.
- Chạy synthetic journey hoặc truy vấn nghiệp vụ đại diện.
- Xác nhận ứng dụng dùng đúng credential và key version.

### Giai đoạn E: mở lại và kết thúc

- Chỉ mở quyền ghi khi có một trạng thái dữ liệu có thẩm quyền.
- Mở lưu lượng theo từng bước và theo dõi lỗi.
- Thu hồi quyền tạm thời hoặc break-glass.
- Rotate credential nếu có khả năng bị lộ.
- Lưu bằng chứng restore, thời gian, sai lệch và quyết định.

## 16. Xử lý khi key hoặc quyền không khả dụng

Không xử lý mọi lỗi bằng cách cấp quyền rộng hơn hoặc tạo key mới. Chẩn đoán theo loại lỗi:

| Lỗi | Kiểm tra | Hướng xử lý |
|---|---|---|
| Access denied | Principal, key policy, IAM, explicit deny, condition | Sửa đúng policy qua change/incident process; không cấp wildcard |
| Key disabled | Trạng thái key, lý do disable, người thực hiện | Chỉ enable lại khi xác nhận an toàn và đúng phê duyệt |
| Key scheduled for deletion | Thời điểm hủy, khả năng cancel, backup phụ thuộc | Cancel deletion nếu còn trong cửa sổ và có thẩm quyền; bảo toàn bằng chứng |
| Key destroyed | Key version và cơ chế recovery chính thức | Xác định khả năng phục hồi từ bản sao/key escrow được phê duyệt; không giả định tạo key mới sẽ giải mã được |
| KMS timeout/unavailable | Region, endpoint, network, quota, provider status | Dùng replica/region hoặc quy trình DR đã kiểm thử; áp dụng retry có giới hạn |
| Identity token failure | Issuer, federation, clock, trust relationship | Sửa trust hoặc kích hoạt break-glass có kiểm soát |
| HSM quorum unavailable | Custodian, thiết bị, site và trạng thái backup domain | Kích hoạt custodian thay thế hoặc site recovery theo quy trình |
| Unsupported key version/algorithm | Backup metadata, tool version, provider capability | Dùng tool/engine tương thích; không chuyển đổi tùy tiện dữ liệu gốc |
| Network/DNS failure | Resolver, route, firewall, private endpoint | Dùng đường mạng DR được phê duyệt và xác minh endpoint |
| Quota exceeded | Decrypt request rate, account quota, concurrency | Giới hạn song song, xin quota qua quy trình hoặc chia đợt restore |

Khi nghi ngờ key compromise, ưu tiên quy trình incident response. Việc tiếp tục dùng khóa cũ để restore có thể cần quyết định riêng nhằm bảo toàn dữ liệu; đồng thời phải kiểm soát truy cập và tránh tạo thêm bản sao plaintext không được bảo vệ.

## 17. Bảo vệ quyền khẩn cấp khỏi bị lạm dụng

Quyền khẩn cấp có thể tác động đến toàn bộ dữ liệu đã mã hóa. Cần có các kiểm soát:

- Tài khoản hoặc role riêng cho break-glass, không dùng chung trong vận hành thường ngày.
- MFA và phương thức xác minh độc lập với hệ thống chính khi có thể.
- Quyền tạm thời và giới hạn resource/key cụ thể.
- Dual control cho thao tác nhạy cảm như thay policy, export key hoặc destroy.
- Alert ngay khi kích hoạt hoặc sử dụng quyền.
- Ghi lại incident ID, lý do, người yêu cầu, người phê duyệt và thao tác.
- Cấm lưu secret, password hoặc recovery code dạng plaintext trong tài liệu.
- Kiểm tra định kỳ việc truy cập và thu hồi sau sự cố.
- Rà soát mọi thay đổi policy hoặc quyền được thực hiện trong cửa sổ khẩn cấp.

Nếu tổ chức dùng sealed envelope, hardware token hoặc bản sao credential ngoại tuyến, cần quản lý vị trí, niêm phong, người giữ, thời hạn, điều kiện mở và quy trình kiểm kê sau sử dụng. Cơ chế vật lý cũng cần thử nghiệm, không chỉ ghi trong policy.

## 18. Rotation, versioning và khả năng giải mã backup cũ

Backup có thể tồn tại lâu hơn vòng đời của ứng dụng hoặc một key version. Do đó, quản lý phiên bản khóa phải gắn với retention của dữ liệu.

### Ma trận tương thích backup-key

| Backup period | Key version | Trạng thái key | Restore tool compatibility | Kết quả cần xác nhận |
|---|---|---|---|---|
| Backup tháng hiện tại | v4 | Enabled | Hỗ trợ | Decrypt/restore thành công |
| Backup quý trước | v3 | Retained/usable | Hỗ trợ | Decrypt/restore thành công |
| Backup năm trước | v2 | Retained/usable | Cần xác minh | Có thể giải mã trước khi hết retention |
| Backup hết retention | v1 | Pending retirement | Không còn consumer hợp lệ sau kiểm tra | Chỉ hủy sau khi owner xác nhận |

Các trạng thái và tên version ở đây chỉ là ví dụ. Cần dùng trạng thái thực tế của nền tảng.

### Quy trình rotation an toàn

1. Lập danh sách backup và dữ liệu còn phụ thuộc key version cũ.
2. Tạo hoặc kích hoạt key version mới theo quy trình.
3. Cập nhật luồng tạo backup mới để dùng phiên bản mới.
4. Thử restore từ backup mới và backup cũ.
5. Nếu cần, rewrap DEK hoặc re-encrypt dữ liệu theo cơ chế được hỗ trợ.
6. Giữ phiên bản cũ cho đến khi mọi backup liên quan hết retention hoặc đã được chuyển đổi và xác minh.
7. Thu hồi phiên bản cũ theo quy trình có phê duyệt.
8. Cập nhật inventory, alert và bằng chứng.

Không xóa key version cũ chỉ vì workload hiện tại đã dùng version mới. Bản backup lịch sử vẫn có thể cần phiên bản cũ để giải mã.

## 19. Theo dõi và cảnh báo về khóa, quyền và khả năng restore

Theo dõi cả tình trạng kỹ thuật và khả năng thực hiện quy trình:

| Tín hiệu | Ý nghĩa | Hành động |
|---|---|---|
| Decrypt/unwrap error rate | Khả năng giải mã giảm hoặc policy sai | Phân loại lỗi, kiểm tra key và principal |
| KMS/HSM latency và availability | Dịch vụ khóa có thể thành bottleneck | Kiểm tra endpoint, quota, region và provider |
| Key state/version change | Key bị disable, schedule deletion hoặc rotation | Xác minh change record và consumer phụ thuộc |
| Key expiration hoặc certificate expiry | Có nguy cơ gián đoạn truy cập | Thông báo owner trước hạn |
| Access denied bất thường | Policy drift hoặc truy cập sai | Điều tra principal, resource, nguồn và thời điểm |
| Break-glass activation | Quyền đặc biệt được sử dụng | Cảnh báo, điều phối và rà soát audit |
| Restore test failure | Đường phục hồi không còn đáng tin cậy | Mở finding, owner và kế hoạch thử lại |
| Backup age/retention mismatch | Có thể không đáp ứng RPO hoặc key retention | Kiểm tra lịch backup và vòng đời key |
| Quota usage | Restore lớn có thể bị throttling | Lập capacity/quota plan |
| Identity federation failure | Workload/operator không xác thực được | Kiểm tra trust, token issuer và đường DR |

Audit log nên ghi principal, key identifier, action, thời điểm, nguồn và kết quả allow/deny. Không ghi key material, plaintext DEK, password, token đầy đủ hoặc payload dữ liệu nhạy cảm.

Đảm bảo audit log có retention phù hợp, quyền sửa/xóa bị giới hạn và có thể truy cập khi hệ thống monitoring chính gặp sự cố. Nếu dùng một kênh log thay thế trong tình huống khẩn cấp, cần quy trình đồng bộ và bảo toàn bằng chứng sau đó.

## 20. Kiểm thử khả năng truy cập khẩn cấp

Không chờ đến sự cố thật mới thử break-glass hoặc quyền giải mã. Kiểm tra định kỳ theo nhiều mức:

### Kiểm tra cấu hình

- Rà soát key inventory, policy, principal và version.
- Xác nhận quyền được tách theo môi trường và vai trò.
- Kiểm tra key không bị schedule deletion ngoài kế hoạch.
- Kiểm tra thời hạn credential, certificate và recovery token.

### Kiểm tra truy cập

- Dùng recovery identity thực tế để đọc backup và gọi decrypt/unwrap trong phạm vi thử.
- Xác nhận danh tính không có quyền vượt phạm vi.
- Kiểm tra MFA, dual control và quy trình phê duyệt.
- Thử truy cập từ region hoặc account DR.

### Restore test

- Chọn một backup đại diện, có key version thực tế.
- Thực hiện restore vào môi trường cách ly.
- Đo thời gian lấy quyền, truy cập key, giải mã và khôi phục.
- Xác minh dữ liệu, ứng dụng và hành trình nghiệp vụ.
- Thu hồi quyền tạm thời và rà soát audit.

### Diễn tập mất đường bình thường

- Mô phỏng identity provider hoặc VPN chính không khả dụng trong môi trường kiểm thử phù hợp.
- Dùng đường truy cập khẩn cấp đã phê duyệt.
- Xác minh KMS/HSM có thể được truy cập từ vùng DR.
- Kiểm tra kênh liên lạc, tài liệu và người giữ quyền.
- Ghi nhận thời gian thực tế và điểm phụ thuộc chưa được xử lý.

Không cần gây outage production để chứng minh quyền khẩn cấp. Có thể dùng môi trường cô lập, test key và bản backup đại diện, miễn là đường xác thực, policy và cơ chế phục hồi được kiểm tra tương đương với production.

## 21. Ví dụ: restore database backup khi KMS vùng chính không truy cập được

Giả sử Order database được backup hàng ngày vào object storage ở hai vùng. Backup dùng envelope encryption: DEK mã hóa file, KEK trong KMS vùng chính bọc DEK. Nhóm có một recovery account ở vùng DR và một quy trình break-glass được phê duyệt.

Khi vùng chính gặp sự cố:

1. Nhóm xác định backup point cần dùng và kiểm tra manifest.
2. Recovery workload xác thực bằng workload identity ở vùng DR.
3. Nhóm phát hiện KMS endpoint vùng chính không truy cập được.
4. Nhóm kiểm tra thiết kế key: có multi-region replica hoặc cơ chế sử dụng cross-region đã được hỗ trợ hay không.
5. Nếu key replica có sẵn, kiểm tra trạng thái, key version và policy ở vùng DR.
6. Nếu quyền chuẩn không hoạt động, incident commander kích hoạt break-glass theo dual control.
7. Recovery role chỉ được phép đọc backup đã chọn và gọi decrypt/unwrap trên đúng key.
8. Nhóm giải mã và restore vào môi trường cô lập, kiểm tra checksum, record count và transaction consistency.
9. Owner nghiệp vụ đối soát các đơn và giao dịch thanh toán trong khoảng thời gian có rủi ro.
10. Chỉ mở dịch vụ khi dữ liệu, quyền và năng lực đã được xác minh.
11. Thu hồi break-glass role, kiểm tra audit và rotate credential nếu có nguy cơ lộ.

Nếu thiết kế chỉ có một KMS key trong vùng chính và key không thể được truy cập hoặc phục hồi theo cơ chế nhà cung cấp hỗ trợ, không thể giải quyết bằng cách tạo một key mới ở vùng DR. Key mới không thể giải mã ciphertext đã được bọc bằng key cũ. Đây là một blocker kiến trúc cần phát hiện trong ORR và giải quyết trước khi production phụ thuộc vào backup đó.

## 22. Ví dụ: quyền truy cập bị mất do thay đổi IAM

Một nhóm nền tảng thay đổi policy của KMS để thu hẹp quyền. Policy mới vô tình bỏ role của recovery workload. Backup job vẫn chạy vì dùng một role khác, nên dashboard backup báo xanh. Khi restore test, thao tác unwrap bị từ chối.

Quy trình xử lý:

- Ghi nhận principal, key ID, action và request ID trong lỗi access denied.
- Đối chiếu policy hiện tại với change record.
- Xác minh role recovery có đúng scope và còn được trust không.
- Khôi phục policy tối thiểu qua quy trình change/incident có phê duyệt.
- Thử decrypt/unwrap bằng đúng recovery identity.
- Thực hiện lại restore test và xác minh dữ liệu.
- Bổ sung test quyền restore vào quy trình thay đổi policy.
- Cảnh báo khi policy key thay đổi hoặc recovery role bị loại khỏi quyền.

Tình huống này cho thấy backup job thành công không chứng minh restore có thể chạy. Phải kiểm tra quyền đọc backup và quyền giải mã bằng chính danh tính sẽ dùng khi khẩn cấp.

## 23. Khi key bị nghi ngờ lộ hoặc bị thu hồi

Sự cố bảo mật có thể buộc tổ chức disable hoặc rotate key ngay cả khi dữ liệu cũ vẫn cần được phục hồi. Cần phối hợp giữa security owner, key owner, service owner và incident commander.

Các bước cần cân nhắc:

1. Xác định key/version và phạm vi dữ liệu, workload, account bị ảnh hưởng.
2. Xác định có thể giữ lại một đường giải mã được kiểm soát cho backup hợp lệ hay không.
3. Thu hồi credential hoặc quyền truy cập bị lộ tại nơi xác thực.
4. Ngăn truy cập trái phép nhưng không vô tình destroy key version cần cho restore.
5. Nếu phải thay key, rewrap hoặc re-encrypt dữ liệu theo quy trình đã kiểm thử.
6. Điều tra audit log và các thao tác decrypt bất thường.
7. Đánh giá backup có thể đã bị sao chép hoặc giải mã ngoài phạm vi hay không.
8. Cập nhật key inventory, access policy, alert và risk register.

Disable key, revoke một principal và destroy key material là những hành động khác nhau. Chúng có mức độ ảnh hưởng và khả năng đảo ngược khác nhau. Runbook phải chỉ rõ ai có quyền thực hiện và bước xác minh trước khi thao tác không thể hoàn tác.

## 24. RTO/RPO và thời gian lấy quyền giải mã

RTO không chỉ gồm thời gian copy dữ liệu. Với backup mã hóa, tổng thời gian phục hồi còn bao gồm:

- Thời gian phát hiện và quyết định.
- Thời gian xác thực operator hoặc workload.
- Thời gian xin phê duyệt và kích hoạt break-glass nếu cần.
- Thời gian truy cập KMS/HSM và kiểm tra key version.
- Thời gian đọc backup và giải mã.
- Thời gian restore dữ liệu, replay log và xác minh.
- Thời gian đối soát và mở lại hành trình nghiệp vụ.

Đo từng phần để tìm nơi có thể vượt mục tiêu. Nếu lấy quyền khẩn cấp mất 90 phút vì phải liên hệ custodian ở nhiều múi giờ, cần đưa thời gian đó vào RTO thực tế hoặc cải thiện cơ chế trực và phê duyệt.

RPO phụ thuộc vào backup point, log shipping, replication và khả năng giải mã bản backup tương ứng. Một backup mới nhưng key version không thể truy cập không giúp cải thiện RPO. Cần xác định **điểm khôi phục gần nhất có thể giải mã và xác minh**, không chỉ điểm backup gần nhất.

## 25. Hồ sơ và bằng chứng cần có trong ORR

| Hồ sơ | Nội dung cần chứng minh |
|---|---|
| Backup/key inventory | Dataset, backup ID, key ID/version, encryption layer, owner và retention |
| Key hierarchy diagram | DEK, KEK, wrapping, KMS/HSM và dependency |
| Key lifecycle policy | Tạo, rotation, retention, disable, deletion và destroy |
| Access matrix | Principal, resource, action, environment, condition và approver |
| Recovery identity map | Workload identity, operator role, trust relationship và quyền DR |
| Break-glass procedure | Người được chỉ định, xác minh, dual control, thời hạn và audit |
| KMS/HSM recovery design | Multi-region, backup domain, quorum, custody và provider dependency |
| Network/access path | Endpoint, DNS, private connectivity, firewall và kênh ngoài băng |
| Restore runbook | Các bước kiểm tra key, quyền, giải mã, restore, xác minh và cleanup |
| Restore test evidence | Backup point, key version, identity, thời gian và kết quả dữ liệu |
| Audit/alert evidence | Decrypt/unwrap, access denied, policy change, break-glass và expiry |
| Risk register | Khoảng trống, tác động, owner, deadline và người chấp nhận |

Không lưu key material, DEK plaintext, recovery code hoặc credential vào hồ sơ ORR. Dùng key ID, version, policy reference, audit event ID và kết quả kiểm thử để làm bằng chứng.

## 26. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Backup cần những key nào để giải mã? | Có inventory và key version map |
| Key hierarchy có được mô tả không? | Biết DEK, KEK, wrapping và KMS/HSM dependency |
| Key còn tồn tại trong toàn bộ retention không? | Có policy giữ version cũ và kiểm soát deletion |
| Recovery identity có thể truy cập key không? | Đã thử bằng đúng role/workload ở môi trường DR |
| Quyền decrypt có theo least privilege không? | Đúng principal, resource, action, version và environment |
| Quyền quản trị và quyền sử dụng có được tách không? | Workload restore không tự sửa policy hoặc destroy key |
| KMS/HSM có đường phục hồi khi region hoặc control plane lỗi không? | Có thiết kế được hỗ trợ và bằng chứng thử |
| Break-glass có hoạt động khi identity bình thường lỗi không? | Có MFA/dual control, owner, thời hạn và audit |
| Custody/quorum có đủ người và thiết bị không? | Có người thay thế và kiểm kê định kỳ |
| Restore có xác minh dữ liệu sau giải mã không? | Có checksum, integrity và kiểm tra nghiệp vụ |
| RTO/RPO có tính thời gian lấy quyền và key không? | Có số đo thực tế và điểm khôi phục giải mã được |
| Quyền khẩn cấp có được thu hồi sau sử dụng không? | Có cleanup, audit review và rotation khi cần |
| Có cảnh báo key/policy thay đổi và quyền bất thường không? | Alert có owner và runbook |

Nếu nhóm không thể chứng minh rằng recovery identity có thể giải mã backup thực tế trong failure domain dự kiến, phần backup-and-restore chưa đủ cơ sở để được chấp nhận. Một policy trên giấy hoặc một bản backup xanh không thay thế được restore test có dùng đúng key và đúng quyền.

## 27. Những sai lầm thường gặp

**Cho rằng backup thành công đồng nghĩa restore được.** Backup job có thể không kiểm tra quyền decrypt hoặc key version. Thực hiện restore test bằng đúng recovery identity.

**Chỉ lưu key ID mà không giữ khả năng dùng key version.** Metadata không thay thế key material hoặc dịch vụ KMS. Theo dõi trạng thái và retention của từng version.

**Nghĩ tạo key mới sẽ giải mã được backup cũ.** Ciphertext và wrapped DEK phụ thuộc key đã dùng khi mã hóa. Cần giữ hoặc chuyển đổi key theo cơ chế được hỗ trợ.

**Xóa key cũ ngay sau rotation.** Backup lịch sử có thể vẫn cần key version cũ. Chỉ retire sau khi xác minh retention và migration.

**Dùng một admin role có toàn quyền cho mọi thao tác.** Quyền rộng làm tăng blast radius. Tách key user, key admin, backup operator và restore operator.

**Break-glass phụ thuộc vào identity provider đang gặp sự cố.** Đường khẩn cấp phải được kiểm tra độc lập nhưng vẫn xác minh danh tính và audit.

**Một người có thể tự khôi phục hoặc hủy khóa nhạy cảm.** Dùng dual control/quorum phù hợp và quy trình custody rõ.

**Chỉ kiểm tra quyền từ tài khoản quản trị.** Tài khoản admin có thể che giấu lỗi của recovery workload. Thử bằng đúng principal sẽ dùng trong DR.

**Không tính quota và network vào thời gian giải mã.** Restore lớn có thể bị throttling hoặc không truy cập endpoint KMS từ vùng DR. Đo end-to-end.

**Không thu hồi quyền khẩn cấp sau sự cố.** Break-glass tồn tại lâu dài làm tăng rủi ro. Có thời hạn, cảnh báo và cleanup bắt buộc.

**Lưu recovery code hoặc private key trong runbook.** Tài liệu vận hành thường được chia sẻ rộng. Dùng cơ chế custody được phê duyệt và chỉ ghi hướng dẫn truy cập.

## 28. Tiêu chí hoàn tất kiểm tra khóa giải mã và quyền khẩn cấp

Bước đánh giá có thể được xem là hoàn tất khi:

- Mỗi backup quan trọng có inventory chỉ rõ encryption layer, key ID/version, owner và retention.
- Key hierarchy và dependency từ ciphertext đến KMS/HSM được mô tả đầy đủ.
- Có bằng chứng key version cần thiết vẫn có thể được sử dụng trong toàn bộ thời gian backup còn hiệu lực.
- Recovery workload/operator có danh tính và quyền tối thiểu để đọc backup và decrypt/unwrap đúng khóa.
- Quyền sử dụng khóa được tách khỏi quyền quản trị, disable, deletion và destroy.
- KMS/HSM, region/account DR, network và identity có phương án được hỗ trợ khi đường chính lỗi.
- Break-glass, dual control, quorum và custody có owner, kiểm tra định kỳ và audit.
- Restore test dùng backup thực tế, đúng key version và đúng recovery identity; kết quả dữ liệu được xác minh.
- RTO/RPO tính cả thời gian xác thực, phê duyệt, lấy khóa, giải mã, restore và đối soát.
- Rotation, retention, disable, deletion và key compromise có quy trình cùng người chịu trách nhiệm.
- Dashboard, cảnh báo và runbook theo dõi được key state, policy drift, access denied, KMS/HSM outage và break-glass use.
- Quyền tạm thời được thu hồi sau khi dùng; bằng chứng và finding được lưu để ORR xem xét.

Khi nhóm có thể chứng minh bản backup nào cần khóa nào, recovery identity có quyền giải mã trong failure domain dự kiến, đường khẩn cấp hoạt động có kiểm soát và dữ liệu đã được restore test xác minh, dịch vụ mới có đủ bằng chứng để tin rằng backup thực sự có thể phục hồi khi sự cố xảy ra.
