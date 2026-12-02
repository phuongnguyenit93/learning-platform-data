# Hashing trên nhiều node: tính nhất quán và an toàn của mật khẩu trong hệ thống phân tán

Khi một dịch vụ xác thực chuyển từ một tiến trình sang **nhiều node** sau load balancer, việc tạo và xác minh password hash vẫn dựa trên những nguyên tắc mật mã quen thuộc: **mật khẩu không được lưu dạng plaintext, hash phải do password KDF được phê duyệt tạo ra với salt riêng và work factor phù hợp, và verify phải dùng đúng thông số của bản ghi đã lưu**. Nhưng hệ thống phân tán bổ sung những vấn đề khó hơn: **phiên bản thư viện không đồng nhất, database replica đọc dữ liệu cũ, rehash chạy đồng thời với reset, giới hạn tài nguyên được áp dụng không đều, pepper/key service bị gián đoạn và trạng thái thu hồi phiên lan truyền chậm**.

**Hashing trên nhiều node** không phải một thuật toán mật mã mới, cũng không phải việc “chia mật khẩu thành nhiều mảnh rồi tính hash phân tán” cho mọi đăng nhập. Trong bài này, thuật ngữ chỉ cách **nhiều máy chủ ứng dụng cùng thực hiện tạo/verify password hash và cùng quản lý một kho credential** mà vẫn đáp ứng các bất biến bảo mật khi có cạnh tranh, lỗi và triển khai cuốn chiếu.

Bài thuộc chương **Hệ thống phân tán** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Phạm vi module là cách lưu/xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, dùng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Bài kết nối những kiến thức đó với kiến trúc nhiều node, consistency, availability và vận hành an toàn ở quy mô lớn.

**Thông điệp chính:** một password hash do node A tạo phải được node B xác minh chính xác theo **metadata đã lưu**; đồng thời không node nào được ghi đè một credential mới hơn, cấp quyền dựa trên trạng thái xác thực đã bị thu hồi, hoặc giảm work factor để né quá tải. Những bảo đảm này cần phối hợp **cryptography, database transaction, rate limiting, session management và deployment policy**.

## 1. Bất biến bảo mật phải đúng trên mọi node

Trước khi thiết kế, hãy xác định những điều **không được thay đổi** khi số lượng node tăng từ một lên hàng trăm.

1. **Một chính sách tạo hash có thẩm quyền:** hash mới dùng thuật toán và work factor do server phê duyệt; client không quyết định cost, salt hoặc algorithm.
2. **Salt riêng mỗi lần tạo:** node nào tạo hash cũng sử dụng CSPRNG phù hợp để sinh salt mới, không phụ thuộc hostname hay timestamp.
3. **Verify theo record:** node nào verify cũng sử dụng salt, cost, thuật toán và encoding policy **đã lưu**, không dùng tham số tạo hash mới để đoán cách verify bản ghi cũ.
4. **Không lưu plaintext:** không đưa password vào queue, shared cache, tracing, logs hoặc sự kiện để node khác hash “khi rảnh”.
5. **Chống cập nhật cũ ghi đè mới:** rehash/change/reset được phối hợp bằng credential version và cập nhật có điều kiện.
6. **Thực thi trạng thái account:** khóa tài khoản, force reset, MFA và thu hồi phiên phải có hiệu lực trên mọi điểm chấp nhận quyền truy cập.
7. **Giới hạn tải tổng thể:** tăng số node không cho phép một bot thử vô hạn mật khẩu hoặc ép toàn cụm cạn RAM KDF.
8. **Tương thích khi rolling deployment:** node cũ phải đọc được format được node mới ghi, hoặc việc ghi format mới phải đợi triển khai đủ khả năng verify.
9. **Đánh giá lỗi theo mức rủi ro:** network partition, KMS lỗi, replica lag không được tự biến thành lý do bỏ MFA, bỏ pepper hay tạo hash yếu.
10. **Quan sát không lộ bí mật:** thống kê lỗi, độ trễ, policy version và xung đột mà không xuất mật khẩu hoặc token.

Các bất biến này quan trọng hơn lựa chọn framework hoặc orchestrator. Một cụm Kubernetes, hệ thống VM và môi trường serverless đều có thể vi phạm nếu chính sách không được thực thi đồng nhất.

## 2. Vì sao nhiều node tạo ra lớp rủi ro mới?

Trong ứng dụng một tiến trình, mọi request có thể dùng cùng phiên bản code và cùng cấu hình tại một thời điểm. Trong ứng dụng phân tán:

- Request đăng ký có thể vào **node A**, request đăng nhập vào **node B**.
- Node A đã nâng Argon2id work factor nhưng B vẫn chạy **thư viện hoặc policy cũ**.
- Node C verify trên database **replica chưa nhận password reset**.
- Node D có local rate limit nhưng bot phân tán request qua tất cả node.
- Node E chạy rehash tốn RAM trong lúc node F đang xử lý reset hàng loạt.
- KMS có thể sẵn sàng ở một vùng nhưng timeout ở vùng khác.
- Session JWT do node G phát hành có thể vẫn được node H chấp nhận dù account vừa bị thu hồi.

### Kiến trúc tham chiếu

~~~mermaid
flowchart TD
    U["Người dùng / Client"] --> EDGE["TLS endpoint + WAF / gateway"]
    EDGE --> LB["Load balancer"]
    LB --> A["Auth node A"]
    LB --> B["Auth node B"]
    LB --> C["Auth node C"]
    A --> RL["Distributed abuse / rate-limit service"]
    B --> RL
    C --> RL
    A --> KMS["KMS / HSM / Secret manager nếu dùng pepper"]
    B --> KMS
    C --> KMS
    A --> DBP["Credential authoritative store / primary"]
    B --> DBP
    C --> DBP
    DBP --> DBR["Read replica có thể trễ"]
    A --> SESS["Session / revocation state"]
    B --> SESS
    C --> SESS
    DBP --> O["Transactional outbox"]
    O --> N["Notification worker"]
~~~

Không phải sản phẩm nào cũng cần tất cả thành phần. Nhưng sơ đồ làm rõ **trách nhiệm**:

- **Node ứng dụng:** nhận request, chuẩn hóa đầu vào theo policy, chạy KDF có giới hạn, thực thi login/MFA.
- **Credential store:** cung cấp bản ghi và cập nhật nguyên tử; bảo vệ phiên bản credential.
- **Shared risk controls:** rate limit/abuse state đủ rộng để không bị vượt qua bằng cách đổi node.
- **Session service hoặc cơ chế epoch:** làm cho reset/revocation được thực thi ở các API tiếp nhận token.
- **KMS/HSM:** quản lý bí mật bổ sung như pepper nếu kiến trúc sử dụng.
- **Outbox:** đảm bảo sự kiện/thông báo liên quan thay đổi credential không bị mất hoặc phát trước commit.

**Load balancer không phải cơ chế bảo mật password hash.** Sticky session có thể giảm độ phức tạp một luồng, nhưng không thay thế persistent state, CAS, shared rate limiting hay kiểm tra epoch.

## 3. Hash cùng mật khẩu trên hai node: giống hay khác?

Giả sử cùng một plaintext password `P` được gửi tới node A và node B:

~~~text
Node A:
  salt_A = secureRandom(16 bytes)
  hash_A = Argon2id(P, salt_A, m, t, p)

Node B:
  salt_B = secureRandom(16 bytes)
  hash_B = Argon2id(P, salt_B, m, t, p)
~~~

**`hash_A` và `hash_B` thường khác nhau**, vì `salt_A` và `salt_B` độc lập. Đây là hành vi mong đợi. Việc tạo hash mới **không phải một phép tính đồng nhất đầu ra giữa các node** nếu nó tự sinh salt.

Nếu node B cần verify bản ghi do node A tạo:

~~~text
stored = {
  algorithm: Argon2id,
  salt: salt_A,
  params: {m, t, p},
  digest: hash_A
}

Node B:
  prepared = preparePassword(candidate, stored.encodingPolicyId)
  valid = verifyKdf(stored.algorithm, prepared, stored.params, stored.salt, stored.digest)
~~~

Nếu candidate đúng và record không bị hỏng, phép verify phải thành công trên B dù B đang có **tham số mặc định tạo hash mới khác A**. Điều kiện là node B **hỗ trợ và chấp nhận format/thuật toán/tham số đã lưu**.

### Hai loại tính nhất quán

| Loại | Câu hỏi | Điều kiện cần |
|---|---|---|
| **Nhất quán xác minh** | Node B có verify được hash A đã tạo không? | Cùng quy tắc byte, format, thuật toán, salt và tham số từ record |
| **Nhất quán chính sách tạo mới** | Hai node cùng thời điểm có tạo hash đúng target policy không? | Cấu hình/version được phân phối và rollout có kiểm soát |

Đừng dùng test “`hashA === hashB`” để kiểm tra tính đồng nhất giữa node. **Test đúng** là “hash được tạo ở A phải verify ở B; hash được tạo ở B phải verify ở A”, với thông tin đầu vào và metadata hợp lệ.

## 4. Salt CSPRNG trên toàn cụm: không cần một bộ phát salt trung tâm

Salt là giá trị **ngẫu nhiên, không cần giữ bí mật**, thường được lưu ngay trong encoded hash. Từng node có thể sinh salt riêng bằng CSPRNG từ hệ điều hành hoặc thư viện password hashing được phê duyệt.

**Không nên:**

- Dùng `nodeId + timestamp` thay cho entropy.
- Dùng email/account ID làm salt.
- Dùng chung một salt cho toàn cluster để “mọi node cho cùng kết quả”.
- Sinh salt qua pseudo-random generator không an toàn và seed bằng thời gian.
- Buộc mọi node phải gọi một API cấp salt trung tâm không cần thiết, tạo điểm nghẽn và single point of failure.

Nếu dùng salt 128 bit sinh độc lập, xác suất trùng thấp trong một hệ thống thực tế. Có thể nhắc tới xác suất đụng độ theo *birthday bound* xấp xỉ:

\[
\Pr[\text{salt collision}] \approx \frac{n(n-1)}{2^{129}}
\]

với `n` lần tạo salt và giả định lấy mẫu đều, độc lập từ không gian 128 bit, trong miền xác suất nhỏ. Không cần quét toàn database để bảo đảm tính duy nhất tuyệt đối ở mỗi lần tạo hash.

**Salt không phải pepper.** Salt thường công khai; pepper là bí mật riêng phía máy chủ, cần cơ chế phân phối và quản lý khóa khác hẳn. Không sử dụng một “cluster salt bí mật” để thay pepper hoặc salt riêng từng record.

## 5. Định dạng hash và metadata phải tự mô tả

Một cụm hỗn hợp có thể lưu Argon2id, bcrypt, scrypt và PBKDF2 trong thời gian migration.

| Thuật toán | Metadata cần biết khi verify | Điểm nhạy cảm trong cluster |
|---|---|---|
| **Argon2id** | Version, memory `m`, time `t`, parallelism `p`, salt, digest | Node mới/cũ phải hiểu PHC string, không vượt RAM |
| **bcrypt** | Prefix/version, cost, salt, digest | Thư viện có thể khác hành vi 72 byte và encoding |
| **scrypt** | `N/r/p`, `dkLen`, salt, digest, schema | Một node không được chấp nhận cost tùy tiện gây OOM |
| **PBKDF2-HMAC** | PRF, iterations, `dkLen`, salt, digest | Legacy verifier phải đọc iterations cũ thay vì mặc định mới |

Ví dụ dạng PHC minh họa:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt-encoded>$<digest-encoded>
~~~

Chuỗi trên chỉ mô tả cấu trúc, không phải hash hợp lệ. Metadata ngoài PHC có thể gồm `encodingPolicyId`, `pepperKeyVersion`, `credentialVersion` và `hashPolicyVersion`.

### Một hợp đồng record đủ rõ

~~~text
AccountCredential:
  accountId
  encodedPasswordHash
  encodingPolicyId
  hashPolicyVersion
  pepperKeyVersion            # nếu có
  credentialVersion
  changedAt
~~~

Không nên lưu duy nhất một digest hex không rõ thuật toán hoặc salt. Khi chạy nhiều phiên bản ứng dụng, thiếu metadata khiến node B **không thể biết cách xác minh** bản ghi do node A tạo.

### Guard trước KDF

Một chuỗi hash hoặc record bị hỏng có thể khai memory cost cực lớn, iterations bất thường hoặc định dạng không được hỗ trợ. Trước khi cấp RAM/CPU, verifier phải:

1. Xác thực kích thước và cú pháp record.
2. Kiểm tra thuật toán/version nằm trong allowlist.
3. Kiểm tra thông số cost, salt/digest length trong giới hạn cho phép.
4. Chọn đúng implementation cho format đã lưu.
5. Giới hạn suất KDF và phản hồi lỗi đăng nhập chung.

Metadata của record ở database không có nghĩa **luôn đáng tin tuyệt đối**. Nếu có xâm nhập dữ liệu hoặc bug ghi record, attacker có thể khai thác phép verify đắt để gây DoS.

## 6. Mỗi node phải áp dụng cùng quy tắc password → byte

Password KDF làm việc với byte, không phải hình ảnh ký tự trên màn hình. Hai chuỗi Unicode nhìn tương tự có thể có byte khác nhau.

Ví dụ:

~~~text
"é" dạng dựng sẵn:  U+00E9        -> UTF-8 C3 A9
"e" + dấu:         U+0065 U+0301 -> UTF-8 65 CC 81
~~~

Nếu node A dùng `NFC` nhưng B dùng raw UTF-8, cùng người dùng có thể đăng ký trên A rồi bị từ chối đăng nhập tại B. Nếu A tự `trim` còn B giữ nguyên khoảng trắng, mật khẩu có thể bị thay ngoài ý muốn.

**Quy tắc bắt buộc:**

- Có **encoding/normalization policy được phiên bản hóa**; ví dụ `utf8_raw_v1` hay `utf8_nfc_v2`.
- Verify theo policy **của record đã lưu**, không theo default policy mới của node.
- Create/change/reset theo target policy hiện hành được server phê duyệt.
- Không tự `trim`, lowercase, xóa dấu, bỏ ký tự zero-width hay đổi NFC/NFKC khi chưa có chính sách rõ.
- Không để frontend hoặc một node tự chỉ định version verify của bản ghi.
- Kiểm tra input length theo byte và hành vi của thư viện; với bcrypt lưu ý nhiều triển khai **chỉ xử lý 72 byte đầu**, không phải 72 ký tự.

### Rủi ro khi thay thư viện cùng một lúc với thay policy

Một phiên bản thư viện bcrypt hoặc password hasher có thể xử lý input/encoding khác phiên bản cũ. Nếu vừa chuyển từ bcrypt sang Argon2id, vừa đổi NFC/NFKC, rất khó tách lỗi do KDF với lỗi do byte policy. **Tách thay đổi theo giai đoạn nếu có thể** và dùng test vector xuyên node để bảo đảm tương thích.

## 7. Rolling deployment: triển khai reader trước writer

Một lỗi rất thường gặp:

~~~text
Node A (v2): tạo hash Argon2id mới.
Node B (v1): chỉ có bcrypt verifier.
User đăng ký trên A -> sau đó login vào B -> không verify được.
~~~

Để tránh, hãy tách **khả năng đọc/verify** khỏi **quyết định ghi hash mới**.

### Giai đoạn an toàn hơn

1. **Inventory:** biết tất cả thuật toán/format đang lưu và target mới.
2. **Deploy reader:** tất cả node có thể verify target format, nhưng vẫn tạo hash theo policy hiện hành chưa chuyển.
3. **Contract test:** xác minh hash tạo từ thư viện mới có thể verify trên mọi phiên bản node đang phục vụ.
4. **Bật writer có kiểm soát:** chuyển create/change/reset sang thuật toán mới ở một tỷ lệ nhỏ.
5. **Rehash sau xác thực:** nâng bản ghi cũ bằng salt mới với CAS.
6. **Tăng rollout:** theo dõi tỷ lệ lỗi verify, p95/p99, CPU/RAM và credential version conflicts.
7. **Loại bỏ legacy:** chỉ khi có kế hoạch cho những record còn lại và recovery được phê duyệt.

### Tình huống rollback

Rollback có thể **tắt ghi hash mới** để dừng phát sinh record không tương thích. Nhưng rollback không có nghĩa **đổi các hash đã nâng cấp về thuật toán yếu**. Các node rollback phải tiếp tục verify được những record mới đã commit; nếu không, cần giữ verifier có khả năng tương thích và kiểm soát triển khai.

**Feature flag chỉ điều khiển policy tạo/rehash mới**, không nên vô hiệu khả năng verify format đã tồn tại trong database khi người dùng còn cần đăng nhập.

## 8. Lưu trữ phân tán: primary, replica và stale credential

Một database replica có thể trễ vài mili giây hoặc lâu hơn trong lỗi mạng. Với dữ liệu giao dịch ít nhạy cảm, đọc eventual consistency đôi khi chấp nhận được. Với credential, stale read có thể phá giả định an ninh.

### Ví dụ nguy hiểm

~~~text
T0: Node A đọc version=5 từ replica, password P_old.
T1: Người dùng reset thành P_new ở primary, version=6.
T2: Replica chưa áp dụng update.
T3: Node B verify P_old từ replica -> thành công.
T4: B cấp full session nếu không kiểm tra trạng thái có thẩm quyền.
~~~

Ngay cả khi database primary đã cập nhật hash, **việc cấp phiên theo dữ liệu cũ** vẫn có thể xảy ra nếu node chấp nhận replica stale làm nguồn quyết định cuối.

### Cách giảm rủi ro

- Ưu tiên **authoritative read** cho credential/security state ở điểm quyết định xác thực, hoặc cung cấp bảo đảm freshness tương đương đã được thiết kế và kiểm chứng.
- Không coi cache/replica là nguồn sự thật cuối khi **thay mật khẩu, force reset hoặc revocation**.
- Recheck **credential version/account security epoch** ở điểm cấp phiên để bảo đảm kết quả verify còn giá trị.
- Nếu dùng optimistic read/cache, xác định đường fallback primary khi version stale và hành vi khi primary không khả dụng.
- Tránh replica lag làm hệ thống chấp nhận mật khẩu đã bị thu hồi trong cửa sổ nguy cơ cao.

**Một lần verify thành công chỉ chứng minh password khớp với record được kiểm tra tại thời điểm đó**, chưa tự chứng minh account vẫn được cấp quyền tại thời điểm phát session. Hệ thống phải gắn quyết định cấp quyền với trạng thái bảo mật mới nhất theo mô hình consistency đã chọn.

## 9. Cache hash và credential version trên nhiều node

Cache local hoặc shared cache giúp giảm round-trip database nhưng có thể giữ **hash cũ và cờ tài khoản cũ**.

| Loại cache | Lợi ích | Rủi ro |
|---|---|---|
| In-process credential cache | Độ trễ thấp | Node không biết node khác vừa đổi password |
| Redis/shared credential cache | Dùng chung nhiều node | Stale entry, phân quyền truy cập cache, lan truyền invalidation |
| Read replica | Tăng thông lượng đọc | Replica lag sau reset |
| Cache account/MFA state | Giảm query | Có thể cấp phiên dù MFA đã thay/force reset đã bật |
| Cache session revocation | Giảm latency | Cửa sổ chấp nhận token đã thu hồi |

**Mật khẩu plaintext không được cache**. Password hash cũng là dữ liệu xác thực nhạy cảm: cache phải có phân quyền, TTL và đường invalidation phù hợp, không đẩy hash vào cache dùng chung với dữ liệu nghiệp vụ không liên quan.

### Những mô hình khả thi

1. **Không cache credential ở điểm login:** đọc authoritative store và trả giá về latency để đơn giản hóa correctness.
2. **Cache có version và invalidation:** dùng sự kiện thay đổi credential để xóa cache; **không coi event bất đồng bộ là bảo đảm đồng bộ tức thì**.
3. **Read-through với final authoritative check:** có thể verify trên record cache, nhưng trước cấp quyền phải kiểm tra credential/security epoch còn hiệu lực; chi phí và tính đúng cần đo thực tế.
4. **Session ngắn và thu hồi hiệu lực ở downstream:** giảm tác động nếu chấp nhận một cửa sổ consistency đã được policy hóa, nhưng không được mô tả “thu hồi ngay” khi thực tế còn trễ.

Với hành động rủi ro cao, ưu tiên **correctness bảo mật** hơn vài mili giây từ cache.

## 10. Rehash đồng thời trên nhiều node: nguyên tắc CAS

Khi đổi work factor hoặc chuyển bcrypt/PBKDF2/scrypt sang Argon2id, nhiều node có thể cùng xác minh một account rồi cùng muốn rehash.

### Race kinh điển

~~~text
T1: Node A verify P_old, đọc credential version=7.
T2: Node B bắt đầu reset password thành P_new.
T3: B commit new hash, version=8.
T4: A tạo hash Argon2id của P_old với salt mới.
T5: Nếu A ghi đè vô điều kiện -> password cũ bị hồi sinh.
T6: Nếu A UPDATE WHERE version=7 -> 0 row, hash tạm bị bỏ.
~~~

Việc hash Argon2id có thể mất thời gian đáng kể. Không nên giữ **transaction khóa credential** trong suốt phép KDF để tránh lock contention và kéo dài thời gian giao dịch.

### Mô hình cập nhật đúng

~~~sql
UPDATE account_credential
SET encoded_hash = :new_encoded_hash,
    hash_policy_version = :target_policy_version,
    encoding_policy_id = :target_encoding_policy_id,
    credential_version = credential_version + 1
WHERE account_id = :account_id
  AND credential_version = :observed_version
  AND hash_policy_version = :observed_policy_version;
~~~

- **1 dòng cập nhật:** rehash được commit, subject to transaction hoàn tất.
- **0 dòng cập nhật:** bản ghi đã đổi hoặc không còn thỏa điều kiện; **không retry bằng update không điều kiện**.
- Sau CAS conflict, nếu sắp cấp phiên, phải kiểm tra lại security state để không dựa trên password cũ vừa bị reset.

### Rehash không bắt buộc mọi request đăng nhập đều phải ghi

Với nhiều node, nếu mỗi lần verify thành công đều rehash dù record đã đạt policy, cluster sẽ tốn KDF, tăng write load và gây xung đột không cần thiết. Dùng `needsRehash(storedHash, currentPolicy)` hoặc bộ quyết định metadata tương ứng, nhưng **hàm needsRehash không thay cho password verify**.

## 11. Đổi mật khẩu và reset: tính nguyên tử giữa các dịch vụ

Một thay đổi credential có thể liên quan nhiều trạng thái:

- Password hash và credential version.
- Trạng thái `RESET_REQUIRED` hoặc `ACCOUNT_LOCKED`.
- Recovery challenge chưa dùng.
- Session epoch/revocation.
- Thông báo người dùng và audit event.

Đừng giả định một transaction SQL đơn giản có thể **nguyên tử xuyên database credential, Redis session store, dịch vụ email và KMS**. Cần phân tách:

1. **Quyết định có thẩm quyền** và dữ liệu bắt buộc thay đổi có thể commit cùng transaction trong một store.
2. **Các tác động ngoài transaction** qua outbox hoặc giao thức đáng tin.
3. **Biện pháp bảo vệ quyền truy cập** không phụ thuộc việc gửi email hoàn tất.

### Luồng reset an toàn

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Auth node A
    participant DB as Authoritative credential DB
    participant KDF as KDF worker có quota
    participant S as Session / epoch checks
    participant O as Outbox notification
    participant B as Auth node B

    U->>A: POST reset token + password mới (TLS)
    A->>DB: Đọc challenge và credential version
    DB-->>A: Trạng thái/purpose/expiry hiện tại
    A->>A: Rate limit + kiểm tra password policy
    A->>KDF: Hash password mới, salt CSPRNG
    KDF-->>A: Encoded hash theo policy
    A->>DB: Transaction recheck token, consume, CAS credential, advance epoch, outbox
    alt Commit thành công
        DB-->>A: New credential version + security epoch
        A->>S: Bảo đảm chính sách thu hồi được thực thi
        A-->>U: Kết quả reset an toàn
        O-->>U: Thông báo bảo mật qua kênh tin cậy
        U->>B: Đăng nhập lại qua node B
        B->>DB: Verify theo record mới
    else Hết hạn / token đã dùng / conflict
        DB-->>A: Rollback, không thay password
        A-->>U: Hướng dẫn thử lại/recovery an toàn
    end
~~~

### Ghi nhận commit và tính chính xác của thông báo

Chỉ tuyên bố “mật khẩu đã đổi” sau **commit thành công**. Một email được ghi outbox hoặc API nhà cung cấp email trả accepted **không chứng minh email đã tới người dùng**. Đường gửi thư có thể retry/idempotency; không được tạo credential khác chỉ vì gửi mail lỗi.

**Đặc biệt:** yêu cầu thu hồi phiên phải được enforce tại các điểm xác thực/tiêu thụ token. Việc ghi một `revoke_request` vào queue mà chưa có hiệu lực không đủ để hứa rằng **mọi phiên đã hết hiệu lực**.

## 12. Token reset, TTL và đồng hồ giữa các node

Reset token cần entropy cao, TTL, scope đúng account/purpose và **single-use**. Trong cụm phân tán, một token có thể được tạo ở node A, mở ở node B và submit ở node C.

**Không lưu token reset còn sống chỉ trong memory của node tạo token**, trừ khi hệ thống có mô hình điều phối/khả dụng đã được thiết kế riêng; nếu pod restart hoặc request chuyển node, người dùng sẽ mất khả năng reset.

### Chính sách time-based

Một điều kiện khả dụng:

\[
\mathrm{usable} = (\mathrm{trustedNow} < \mathrm{expiresAt}) \land
\neg\mathrm{consumed} \land \neg\mathrm{revoked} \land \mathrm{purposeValid}.
\]

Trong môi trường nhiều node:

- Chọn **nguồn thời gian có thẩm quyền** cho kiểm tra cuối (ví dụ thời gian của store/transaction theo thiết kế), không tin giờ client.
- Đồng bộ đồng hồ hạ tầng và theo dõi clock skew.
- Không gia hạn token do lệch giờ giữa node mà không có policy rõ.
- Recheck expiry và single-use tại **transaction commit**, vì token có thể hết hạn khi đang tính KDF.
- Dùng CAS hoặc transaction để hai node không thể consume cùng token đồng thời.

### Email scanner và GET

Một hệ thống email có thể tự mở đường link để kiểm tra an toàn. **GET không được tự consume token hoặc đổi credential**. Việc thay mật khẩu chỉ diễn ra sau hành động có chủ ý được server xác minh trong luồng POST/transaction.

### Không lộ token qua kênh khác

Token reset không được ghi raw vào log/tracing, analytics, query history không kiểm soát, cache công khai hoặc support ticket. Có thể lưu digest/HMAC của token ngẫu nhiên đủ entropy để đối chiếu trong store, với thời hạn và quyền đọc được kiểm soát.

## 13. Rate limiting phân tán: local counter thường không đủ

Một node có giới hạn `10 lần thử/phút` theo account. Với **20 node**, nếu bot có thể luân phiên gửi request, chỉ dựa vào bộ đếm local có thể cho số lần thử lớn hơn nhiều mức dự kiến.

~~~text
Node 1: 10 attempts/min
Node 2: 10 attempts/min
...
Node 20: 10 attempts/min

Nếu phân phối đều và không có giới hạn chung:
  tiềm năng tới ~200 attempts/min cho cùng một target.
~~~

Đây là ví dụ minh họa, không phải throughput đảm bảo vì phụ thuộc load balancing, chính sách và mạng. Bài học là **giới hạn cục bộ không tương đương giới hạn toàn cụm**.

### Mô hình nhiều lớp

| Tầng | Vai trò | Hạn chế |
|---|---|---|
| Gateway/edge | Giảm bot traffic, giới hạn theo nguồn/IP/route | IP có thể chia sẻ NAT hoặc bị phân tán |
| Rate limit shared | Kiểm soát theo account/identifier/luồng và toàn cluster | Phụ thuộc availability/atomicity của backend rate limit |
| Per-node admission control | Giới hạn CPU/RAM KDF tại từng instance | Không tự giới hạn tổng số phép đoán trên toàn cụm |
| Global KDF budget | Giới hạn tổng cost/khả năng chịu tải khi cần | Cần phối hợp hệ thống và độ trễ |
| MFA/risk checks | Hạn chế khai thác credential đúng | Không ngăn offline cracking hoặc chi phí KDF sai mật khẩu |

**Phân loại các loại yêu cầu**: login sai, reset token request, resend email, đăng ký, đổi password và rehash có chi phí/tính khẩn khác nhau. Không áp dụng một bộ đếm thô khiến người dùng hợp lệ bị chặn liên tục vì người khác cùng IP.

### Atomic update trong shared limiter

Nếu hai node cùng đọc counter rồi tăng không nguyên tử, cả hai có thể được cho qua dù giới hạn đã hết. Cần thao tác atomic/transaction hoặc thuật toán kiểm soát có bảo đảm phù hợp. Với key dùng email/account, tránh phơi lộ PII không cần thiết trong telemetry; có thể dùng **HMAC với secret ứng dụng** để biến identifier đã chuẩn hóa thành key chia sẻ, theo chính sách quản lý khóa.

### Khi shared limiter bị lỗi thì sao?

Không có một cấu hình “fail open” phù hợp mọi hệ thống:

- Với login, nếu lỗi limiter mà cho phép thử mật khẩu vô hạn, cửa sổ brute-force có thể xuất hiện.
- Nếu luôn fail closed, một sự cố limiter có thể khóa toàn bộ người dùng hợp lệ.
- Có thể thiết kế **chế độ suy giảm an toàn**: giới hạn local chặt hơn, global KDF admission, risk tiers, fail closed cho chức năng nhạy cảm và giám sát rõ.

Phải quyết định từ trước, kiểm thử chaos và không để lỗi mạng bất ngờ biến thành bỏ qua mọi kiểm soát.

## 14. Memory-hard KDF và ngân sách tài nguyên toàn cụm

Argon2id và scrypt cố ý dùng bộ nhớ để làm tấn công dò đoán ngoại tuyến đắt đỏ hơn. Khi chạy nhiều node, tài nguyên có thể bị cạn **trên từng node** trước cả khi cluster hết công suất tổng.

### Ví dụ tính công suất

Giả sử mỗi phép Argon2id cấu hình `m = 65_536 KiB`, tức khoảng **64 MiB** vùng làm việc. Một node cho phép tối đa **6** phép đồng thời:

\[
M_{\mathrm{KDF,node}} \approx 6 \times 64\ \mathrm{MiB} = 384\ \mathrm{MiB}.
\]

Với **8 node**, tổng ngân sách vùng làm việc cấu hình nếu tất cả chạy đủ suất:

\[
M_{\mathrm{KDF,cluster}} \approx 8 \times 384\ \mathrm{MiB}
= 3072\ \mathrm{MiB}\;(3\ \mathrm{GiB}).
\]

Đây là **ước tính lý thuyết của riêng vùng làm việc KDF**. RSS thực còn gồm heap/runtime, native allocator, các buffer HTTP, stack, cache và overhead; khả năng chịu tải cũng phụ thuộc CPU và **băng thông bộ nhớ**. Không xem 3 GiB là đủ RAM để cluster vận hành.

### Các cấp giới hạn nên có

1. **HTTP request size limit** và kiểm tra loại dữ liệu trước KDF.
2. **Rate limit ở gateway/shared store** trước khi chạy phép verify đắt.
3. **Semaphore KDF cho mỗi node**, có hàng đợi hữu hạn và timeout.
4. **Cấp suất riêng cho rehash** để migration không chiếm hết năng lực login hợp lệ.
5. **Global budget/circuit breaker** nếu một vụ tấn công có thể làm toàn cluster bão hòa.
6. **Giới hạn cost từ stored record** để không tự cấp nhiều RAM cho metadata bị sửa.
7. **Đo p50/p95/p99 và RAM/RSS**, không chỉ độ trễ của một phép hash đơn lẻ.

### Những quyết định sai khi quá tải

- **Không tự giảm work factor** trên các node đang bị tải cao. Hash mới tạo ở những node ấy sẽ có mức bảo vệ yếu hơn, và một bot có thể cố gây tải để kích hoạt downgrade.
- **Không đổi từ Argon2id sang SHA-256 trực tiếp** vì một cụm đang thiếu RAM.
- **Không đẩy plaintext password vào queue bền vững** để node khác xử lý hàng giờ sau; nó mở rộng phạm vi secret sang broker, backup và logs.
- **Không tạo một hàng đợi vô hạn trong RAM** giữ hàng nghìn request còn chứa mật khẩu.

Scale-out giúp tăng capacity, nhưng không thay thế giới hạn về **chi phí mỗi phép đoán online** hoặc bảo vệ chống bot.

## 15. Pepper trên nhiều node: secret distribution và KMS/HSM

**Pepper** là một bí mật phía server, khác với salt công khai. Nếu dùng, mọi node được phép verify cùng tập credential phải có **khả năng thực hiện đúng giao thức pepper tương ứng với record**, nhưng không có nghĩa mỗi node phải được nhận **raw key**.

### Một số kiến trúc

| Kiến trúc | Ưu điểm | Hạn chế/rủi ro |
|---|---|---|
| Pepper tải từ secret manager rồi cache trên mỗi node | Đơn giản, ít round-trip | Raw secret có thể xuất hiện trong heap/core dump của nhiều node |
| Pepper theo vùng, cùng key version | Giảm dependency liên vùng | Phân phối/rotation phải đồng bộ; node lệch version gây verify fail |
| HMAC qua KMS/HSM với key không xuất thô | Giới hạn nơi có raw key | Tăng latency, quota và sự phụ thuộc service |
| Key version trong metadata credential | Hỗ trợ verify record cũ khi rotate | Cần quản lý key cũ và điều kiện decommission |

**KMS không tự bảo đảm pepper không có trong memory ứng dụng.** Nếu API trả raw key cho node, bí mật vẫn có thể bị dump. Nếu HSM/KMS thực hiện MAC với khóa không xuất, ranh giới khác nhưng request input và output vẫn phải được bảo vệ.

### Xoay pepper và rolling deployment

Nếu node A sử dụng pepper version 2 để tạo credential mới còn B chỉ biết version 1, B có thể không verify được. Cần:

- Version hóa chính xác cách dùng pepper/KDF và mapping record.
- Deploy **khả năng verify version mới** trước khi bật tạo record sử dụng version đó.
- Bảo vệ quyền sử dụng key, audit và thời gian giữ key cũ theo migration.
- **Fail closed** khi key không có hoặc KMS lỗi, không tự bỏ pepper.
- Không đặt pepper ở database cùng credential hoặc ghi vào log.

Không tự ghép chuỗi `password + pepper` cho mọi thuật toán mà thiếu đánh giá encoding, giới hạn bcrypt 72 byte và mô hình prehash/posthash. Cách tích hợp phải được phê duyệt và kiểm thử tương thích xuyên node.

## 16. Quản lý phiên, MFA và thu hồi trên nhiều node

Password hash tốt không ngăn đối thủ sử dụng **session token đã bị lấy**. Trong một cụm, phiên được cấp ở node A có thể được chấp nhận ở node B hoặc tại một API downstream không truy vấn lại credential.

### MFA pending phải có quyền hạn chế

~~~text
Password verify thành công ở node A
    -> tạo challenge/pre-auth có scope cực hẹp
    -> người dùng hoàn thành MFA ở node B
    -> B kiểm tra challenge, account và security epoch
    -> chỉ sau đó cấp session đầy đủ quyền
~~~

Không tạo JWT đầy đủ scope **ngay sau password đúng** rồi chỉ hiển thị form MFA ở frontend. Nếu MFA provider lỗi ở một vùng, không được mặc định cấp password-only session khi policy yêu cầu MFA.

Pre-auth state có thể nằm trong shared store hoặc là một challenge/token đã ký và ràng buộc đúng account, purpose, TTL và phiên bản bảo mật, với cơ chế chống replay theo phương thức. **Sticky session không thay thế** điều kiện chống replay và quyền hạn chế.

### Revocation và account security epoch

Một mô hình:

~~~text
Account security epoch hiện tại = 12
Session được cấp trước reset có epoch = 11

API nhận token:
  if session.epoch < authoritativeAccountEpoch:
      reject / require reauthentication
~~~

**Chỉ tăng epoch trong database chưa đủ** nếu API B không bao giờ kiểm tra/được cập nhật epoch. JWT tự chứa được xác minh chữ ký vẫn có thể được chấp nhận cho tới khi hết hạn nếu không có revocation/epoch enforcement. Thiết kế phải nói rõ **cửa sổ propagation** có thể tồn tại và những yêu cầu nào cần kiểm tra trạng thái tức thời.

### Đăng xuất sau password reset

Với reset do nghi chiếm quyền, có thể cần:

- Thu hồi refresh token/session khác.
- Vô hiệu remembered devices hoặc partial-auth sessions theo policy.
- Giữ hoặc khôi phục yêu cầu MFA đúng quy trình, không tự tắt MFA chỉ vì mật khẩu đổi.
- Kiểm tra hoạt động đổi email/kênh recovery gần đây.
- Thông báo bảo mật qua kênh đáng tin, không gửi mật khẩu.

Khả năng thực thi phải áp dụng **mọi node và downstream services**, không chỉ node xử lý reset.

## 17. Phân tách authentication service và dedicated KDF worker?

Một số hệ thống muốn chuyển password hashing sang một nhóm service chuyên dụng để kiểm soát CPU/RAM. Điều này **có thể** hợp lý trong một kiến trúc cụ thể, nhưng thay đổi ranh giới bí mật.

### Hash tại auth node

**Ưu điểm:** plaintext đi qua ít dịch vụ hơn, đơn giản hơn về network và tính nhất quán; có thể dùng KDF semaphore local. **Đổi lại:** node xác thực phải có tài nguyên RAM/CPU phù hợp và được giới hạn concurrency.

### Hash tại service nội bộ chuyên dụng

**Ưu điểm:** tách workload, cấp ngân sách riêng, dễ benchmark và scale độc lập. **Đổi lại:** mật khẩu plaintext phải đi qua kết nối nội bộ tới service KDF trong thời gian xử lý; cần mTLS, xác thực service, quyền tối thiểu, request size bounds, không log, giới hạn hàng đợi, timeout và chính sách không lưu plaintext.

| Câu hỏi | Ý nghĩa bảo mật |
|---|---|
| Service nào được phép nhận plaintext password? | Giới hạn trust boundary |
| Kết nối nội bộ có TLS/mTLS và xác thực danh tính workload không? | Không giả định mạng nội bộ tự đáng tin |
| Queue có giữ plaintext sau request không? | Nếu có, phạm vi bí mật và thời gian sống tăng |
| KDF service có tự chọn salt/cost hay caller quyết định? | Server policy phải được bảo vệ, không để client ép yếu |
| Có retry khi timeout không? | Retry có thể chạy nhiều KDF và tạo hash khác salt |
| Nếu trả hash nhưng DB chưa commit? | Hash mới chưa đồng nghĩa credential đã thay |
| Nếu KDF service quá tải? | Phải có admission control, không fallback sang hash nhanh |

**Không bắt buộc xây một “hashing microservice” để hệ thống phân tán an toàn.** Đối với nhiều sản phẩm, thư viện KDF cấp cao chạy trong auth node được giới hạn tốt là lựa chọn đơn giản và ít đường phơi nhiễm hơn.

## 18. Retry, idempotency và kết quả hash không xác định chuỗi

Do salt được sinh ngẫu nhiên, hai lần gọi `hash(P)` tạo **hai encoded hashes khác nhau** theo kỳ vọng. Trong môi trường phân tán, timeout giữa client và server khiến request được retry. Không được quyết định “hai request giống nhau” dựa trên việc **encoded hash phải trùng**.

### Ví dụ retry change password

~~~text
Request 1:
  node A hash P_new với salt_1
  DB commit credential version=22
  Response thất lạc

Client retry:
  node B có thể hash P_new với salt_2
  Nếu UPDATE không có điều kiện -> version=23 không cần thiết
  Nếu endpoint không có cơ chế idempotency -> có thể gây rối phiên/thông báo
~~~

**Cách làm:** dùng operation ID/idempotency semantics cho thao tác nhạy cảm khi phù hợp, kiểm tra trạng thái commit trong store đáng tin và dùng credential version/transaction có điều kiện. Không lưu plaintext trong idempotency store; chỉ lưu metadata và kết quả an toàn cần thiết. Idempotency key là một yếu tố chống retry trùng, **không thay thế xác minh quyền hoặc token reset single-use**.

### Không dùng hash string làm key khử trùng lặp

Vì salt khác nhau, hai bản ghi hash của cùng mật khẩu có thể khác. Không dùng digest/encoded hash làm khóa xác định một thao tác business “đã xảy ra” hay mật khẩu đã đổi hay chưa. Nếu chính sách cấm dùng lại password cũ, cần verify candidate với credential cũ theo đúng policy, không so hai encoded hashes có salt khác.

## 19. Mã giả: login xuyên node với readback trạng thái bảo mật

~~~text
function loginOnAnyNode(identifier, candidatePassword, request):
    enforceTLSRequestSizeAndRateLimits(request, identifier)
    normalizedId = normalizeIdentifier(identifier)
    account, credential = authoritativeCredentialLookup(normalizedId)
    record = credential if account else approvedDummyCredential
    requireAllowedHashFormatAndBoundedCost(record)

    preparedBytes = prepareByStoredEncodingPolicy(
        candidatePassword, record.encodingPolicyId
    )
    withBoundedLocalKdfPermit():
        passwordMatched = verifierFor(record.algorithm).verify(
            record.encodedHash, preparedBytes
        )

    if not account or not passwordMatched:
        return genericLoginFailure()

    partial = beginRestrictedAuth(account.id, credential.version)
    if account.requiresMfa:
        requireMfaCompletionWithScopedChallenge(partial)

    current = authoritativeSecurityState(account.id)
    if current.credentialVersion != credential.version:
        # Reset/change có thể đã xảy ra khi password đang verify.
        return requireFreshAuthentication()
    if current.accountDisabled or current.resetRequired:
        return restrictedRecoveryOrFailure()
    if not current.policyAllowsSession:
        return genericLoginFailure()

    # Rehash không được làm hồi sinh password cũ.
    if needsRehash(record, approvedCurrentPolicy):
        withBoundedMigrationKdfPermit():
            replacement = currentHasher.hash(preparedBytes)
        result = credentialStore.compareAndSwap(
            account.id,
            expectedVersion = credential.version,
            newEncodedHash = replacement,
            newHashPolicy = approvedCurrentPolicy.version
        )
        if result == COMMITTED:
            current = authoritativeSecurityState(account.id)
        else if result == CONFLICT:
            return requireFreshAuthenticationIfStateChanged()

    return issueSessionBoundToCurrentSecurityState(current)
~~~

**Đây là mã giả, không phải code production.** Điểm chính là:

- Một node phải xác minh mật khẩu với hash được phép và **encoding policy của record**.
- MFA được thực thi phía server; partial state không được gọi API nhạy cảm.
- **Recheck credential version/security state** trước khi cấp quyền; nếu thay đổi cạnh tranh, không phát phiên dựa trên dữ liệu cũ.
- Rehash với salt mới và CAS; không giữ transaction DB xuyên KDF.
- Một bản triển khai thật cần tránh **TOCTOU giữa recheck và phát hành phiên**, bằng ràng buộc phiên với epoch/version có thẩm quyền và kiểm tra ở điểm tiêu thụ token hoặc transaction/consistency protocol phù hợp.

**Không xem một lần recheck không nguyên tử là phép màu loại bỏ mọi race.** Quyền truy cập cuối cùng phải gắn với một giao thức nhất quán và được các dịch vụ downstream thực thi.

## 20. Ví dụ Node.js: API hash/verify dùng được trên nhiều node

Đoạn này sử dụng `argon2` trong Node.js để minh họa **giao thức hash tự mô tả**. Mỗi node chạy cùng contract và có thể đọc chuỗi PHC lưu ở database. Chính sách admission control được biểu diễn ở tầng gọi, không tự triển khai Redis hay database trong ví dụ.

~~~javascript
import argon2 from 'argon2';

const TARGET_HASH_POLICY = Object.freeze({
  type: argon2.argon2id,
  memoryCost: 65536,   // KiB; chỉ minh họa, cần benchmark.
  timeCost: 3,
  parallelism: 1,
  hashLength: 32,
});

function assertSafeInput(password) {
  if (typeof password !== 'string') {
    throw new TypeError('Password must be a string');
  }
  const byteLength = Buffer.byteLength(password, 'utf8');
  if (byteLength === 0 || byteLength > 4096) {
    throw new Error('Password size outside supported policy');
  }
}

export async function createNewPasswordHash(newPassword, withPermit) {
  assertSafeInput(newPassword);
  return withPermit(() => {
    // Thư viện tự sinh salt CSPRNG khác nhau ở mỗi node.
    return argon2.hash(newPassword, TARGET_HASH_POLICY);
  });
}

export async function verifyStoredPassword(storedHash, candidate, withPermit) {
  assertSafeInput(candidate);
  // Trong sản phẩm thật, validate PHC/algorithm/cost bounds trước KDF.
  return withPermit(async () => {
    return argon2.verify(storedHash, candidate);
  });
}

export function hashNeedsUpgrade(storedHash) {
  // Dùng sau validate; đây không phải password verification.
  return argon2.needsRehash(storedHash, TARGET_HASH_POLICY);
}
~~~

**Giới hạn của ví dụ:**

1. `withPermit` là callback **chưa được triển khai**; production cần semaphore/queue hữu hạn, timeout và xử lý release cả khi lỗi.
2. `assertSafeInput` dùng kích thước byte minh họa, chưa gồm Unicode policy version, breached-password screening hoặc legacy encoding.
3. `verifyStoredPassword` chỉ bao phủ Argon2id tương thích; nếu database còn bcrypt/scrypt/PBKDF2, cần verifier router có allowlist/cost bounds.
4. Kết quả hash là chuỗi tự mô tả được lưu bền vững; **không được gửi plaintext password vào shared queue/log** để chạy KDF ở node khác.
5. Bộ xử lý đăng ký/đổi/reset phải dùng **CAS/transaction và quyền phù hợp**, không được gọi hàm hash thành công rồi cho rằng credential đã cập nhật.
6. Cấu hình 64 MiB/time 3 không tự mặc định phù hợp mọi phần cứng hay tiêu chuẩn; cần benchmark và giám sát.

### Contract test xuyên node

Với tài khoản và mật khẩu **giả lập**:

~~~text
1. Node A tạo hash_X cho password P.
2. Persist hash_X cùng encodingPolicyId và version.
3. Node B verify(P, hash_X) -> true.
4. Node B verify(P_wrong, hash_X) -> false.
5. Node C tạo hash_Y cho P với salt mới.
6. Node A verify(P, hash_Y) -> true.
7. Không assert(hash_X == hash_Y).
8. Lặp với Unicode, legacy records, cost bounds, lỗi KMS và rolling versions.
~~~

Đó là phép thử chính xác cho khả năng tương thích giữa node, thay vì thử ép mọi node tạo cùng một digest.

## 21. Failure modes: node, database, limiter, KMS và phân vùng mạng

Hệ thống phân tán cần kịch bản khi mỗi dependency không sẵn sàng. Những lỗi có thể ảnh hưởng **xác thực**, **rehash** và **khôi phục** theo cách khác nhau.

| Lỗi | Rủi ro | Hành vi an toàn cần thiết |
|---|---|---|
| Một auth node crash giữa KDF | Request thất bại, secret có thể còn ở artifact debug | Không lưu plaintext để retry tùy tiện; bảo vệ heap/core dump |
| DB primary không khả dụng | Không có trạng thái credential mới nhất | Không cấp full session từ replica stale theo cách phá revocation |
| Read replica lag | Password cũ vẫn verify được | Authoritative check trước cấp quyền, hoặc consistency guarantee tương đương |
| Shared limiter timeout | Có thể bypass rate limit hoặc chặn người dùng | Chế độ suy giảm an toàn có giới hạn và quan sát |
| KMS/pepper không khả dụng | Không verify/tạo hash theo policy có pepper | Fail closed; không tự bỏ pepper |
| Node mới triển khai lỗi format | Cross-node login thất bại | Reader-before-writer, canary và rollback không downgrade |
| Queue/outbox email bị trễ | Người dùng chưa nhận cảnh báo | Enforce account state độc lập với delivery |
| Session revocation store trễ | Token cũ có thể còn hiệu lực | Epoch enforcement/TTL và policy rõ về cửa sổ hiệu lực |
| Network partition giữa region | Hai miền có trạng thái credential lệch | Chính sách consistency và failover được phê duyệt, không split-brain update |
| Đồng hồ node lệch | Reset token bị nhận sau hạn hoặc từ chối sớm | Nguồn thời gian có thẩm quyền khi commit, giám sát clock skew |

### Bảo mật và tính sẵn sàng là trade-off có chủ đích

Không nên che giấu trade-off bằng phát biểu “luôn fail open” hoặc “luôn fail closed” cho mọi nhánh. Ví dụ khi DB primary mất kết nối:

- **Không được** mặc định chấp nhận credential từ replica cũ nếu tài khoản vừa bị buộc reset và hệ thống hứa thu hồi ngay.
- **Có thể** sử dụng degraded mode cho một số chức năng không nhạy cảm đã được thiết kế rõ, nhưng điều kiện cấp quyền phải được xác minh.
- Với tài khoản quyền cao, hoạt động khôi phục và thay yếu tố có thể yêu cầu tính nhất quán mạnh hơn login thông thường.

Policy phải mô tả khi nào yêu cầu bị từ chối, khi nào chỉ có quyền hạn chế, khi nào thử lại và thông báo gì cho người dùng. Không để một lập trình viên xử lý exception bằng `return true` cho bước verify hay MFA.

## 22. Multi-region và failover: tránh hai nguồn sự thật

Khi có nhiều region, tính sẵn sàng có thể đòi hỏi replica hoặc cơ chế multi-primary. **Credential là dữ liệu nhạy với cạnh tranh**, nên việc hai region cùng cập nhật password cho một account phải có thứ tự hoặc điều kiện thắng rõ.

### Ví dụ split-brain

~~~text
Region East: credential version=9
Region West: credential version=9

East nhận change password -> P_A
West nhận reset password -> P_B

Nếu mỗi region commit độc lập version=10:
  Trạng thái được đồng bộ sau đó có thể chọn một bản ghi
  mà không phản ánh đúng security intent hoặc token revocation.
~~~

**Không dùng “last-write-wins theo timestamp node” một cách máy móc cho credential**. Đồng hồ lệch hoặc thứ tự cập nhật có thể khiến yêu cầu khôi phục hợp lệ bị ghi đè, hoặc hồi sinh secret cũ.

Những thiết kế có thể xem xét:

- Một **authoritative writer** cho mỗi tài khoản, kể cả khi các region đọc/verify qua đường được phép.
- Phân vùng dữ liệu theo account với routing ổn định và giao thức failover có fencing/version rõ.
- Quorum/transaction phù hợp để quyết định credential version mới khi cần.
- Khi mất quorum hoặc không có nguồn sự thật tin cậy, hạn chế những hành động nhạy cảm thay vì chấp nhận cập nhật xung đột mù.

Thời gian chờ failover không được giải quyết bằng việc cho mọi region dùng salt cố định hoặc bỏ xác minh. **Tính nhất quán của credential thuộc lớp lưu trữ/giao dịch**, không thuộc việc chọn salt.

## 23. Observability: thấy lỗi mà không thu thập bí mật

Hệ thống cần phân biệt **lỗi mật khẩu sai**, **lỗi định dạng hash**, **lỗi policy lệch giữa node**, **thiếu capacity KDF**, **replica lag** và **CAS conflict** mà không ghi plaintext.

| Metric/log field | Có ích cho việc gì? | Lưu ý |
|---|---|---|
| Hash algorithm và policy version tổng hợp | Theo dõi fleet/legacy migration | Không xuất toàn bộ encoded hash |
| Login success/failure theo code không nhạy cảm | Phát hiện bất thường | Chống account enumeration trong phản hồi công khai |
| KDF duration p50/p95/p99 | Hiệu năng từng thuật toán/cost | Không dùng độ trễ để quyết định hạ cost tự động |
| KDF queue depth / rejection | Quá tải từng node | Đo cả global overload |
| Process RSS / native memory | Tài nguyên memory-hard KDF | Không chỉ xem managed heap |
| CAS conflict rate | Đồng thời rehash/change/reset | Không tự retry bằng ghi đè |
| Credential read consistency/version mismatch | Phát hiện stale replica/cache | Không log password hoặc secret |
| KMS/key-version failure | Pepper distribution/rotation | Không ghi key material |
| Rate-limit backend availability | Rủi ro fail-open/false lockout | Có runbook rõ |
| Session epoch rejection rate | Thu hồi phiên thực thi | Không log raw session token |

### Không nên log

- Password plaintext, kể cả “để debug Unicode”.
- Salt không phải bí mật, nhưng **không cần đẩy cả record hash/salt** vào analytics.
- Pepper, secret TOTP, recovery code, raw reset token, session/refresh token.
- Full request body của các endpoint login/reset/registration.
- Heap dump production trong kênh ticket/chat không có bảo vệ.

Đối với ID người dùng trong telemetry, cần giới hạn quyền đọc, retention và cân nhắc pseudonymization/keyed hash cho những metric phân tán; không để rate-limit key trở thành một kho thông tin cá nhân truy cập rộng.

## 24. Các sai lầm thiết kế thường gặp

| Sai lầm | Hậu quả | Thiết kế đúng |
|---|---|---|
| Dùng cùng salt trên mọi node cho kết quả “đồng nhất” | Mất salt riêng, dễ tái sử dụng phép tính | Salt CSPRNG mới trên từng lần hash |
| Hash mới ở A rồi đòi B tạo cùng encoded hash | Salt ngẫu nhiên khiến hash khác | B verify theo record của A |
| B verify bằng default cost của B | Legacy hash không khớp | Đọc salt/cost từ stored record |
| Deploy writer format mới trước khi reader có trên toàn fleet | Người dùng bị khóa ngẫu nhiên theo node | Reader before writer |
| Thay Unicode policy ở một node | Password có dấu/emoji fail khi chuyển node | EncodingPolicyId lưu cùng record |
| Dùng local login rate limiter trên N node | Cho phép nhiều lần thử hơn dự kiến | Shared limiter + per-node KDF budget |
| Để Redis rate limiter lỗi thì bỏ mọi giới hạn | Cửa sổ brute-force/DoS | Chế độ suy giảm an toàn có policy |
| Mỗi node chạy Argon2id không giới hạn | Cạn RAM/CPU khi bot tấn công | Semaphore, queue hữu hạn, capacity |
| Hạ Argon2id cost ở node quá tải | Ghi hash yếu, lệch policy | Giảm tải/scale, không downgrade |
| Rehash không dùng CAS | Hồi sinh mật khẩu cũ sau reset | Credential version và transaction có điều kiện |
| Đọc credential từ replica stale rồi cấp phiên | Chấp nhận password đã bị đổi | Authoritative/freshness check và epoch |
| Chỉ xóa local session khi reset | Node khác vẫn chấp nhận token cũ | Revocation/epoch áp dụng toàn hệ thống |
| Lưu pre-MFA state bằng full JWT | Bypass MFA ở API khác | Restricted partial session |
| KMS lỗi rồi bỏ pepper | Hạ mức bảo mật âm thầm | Fail closed và quản lý key version |
| Đẩy plaintext vào queue để hash trên node khác | Tăng nơi lưu và lifetime secret | Hash trong ranh giới có kiểm soát |
| Timestamp node chọn winner khi multi-region write | Split-brain/lost update | Version/fencing/authoritative writer |
| So hash string để biết password đã đổi | Salt khác cho digest khác | Verify theo policy nếu cần so bí mật |
| Xem email reset đã gửi là hoàn tất đổi password | Credential chưa commit | Trạng thái commit làm nguồn sự thật |
| Bỏ MFA khi provider lỗi ở một vùng | Bypass xác thực | Fail closed hoặc recovery được duyệt |
| Log raw hash/password để so node | Tạo sự cố rò rỉ mới | Test vector giả và metric không bí mật |

## 25. Tình huống thực hành

### Tình huống A — Đăng ký trên node A, đăng nhập trên B thất bại

Node A vừa nâng Argon2id với định dạng PHC mới; node B vẫn chạy thư viện không hiểu version đó.

**Phân tích:** Không phải do salt khác giữa node, mà do **khả năng đọc format chưa được triển khai đồng bộ**. Deploy verifier/reader mới toàn fleet, kiểm thử tương thích rồi mới bật ghi hash mới. Không đổi sang SHA-256 để “dễ verify”.

### Tình huống B — Hai node tạo hash khác nhau cho cùng mật khẩu

QA thấy node A và B trả encoded hash khác nhau từ cùng test password, kết luận cluster thiếu tính nhất quán.

**Phân tích:** Salt ngẫu nhiên mới là hành vi đúng. Cần kiểm tra A verify được hash B, B verify được hash A theo metadata, không đòi hai kết quả tạo hash trùng nhau.

### Tình huống C — Bot đi qua nhiều node để vượt rate limit

Hệ thống giới hạn 10 lần login/phút theo account trong RAM mỗi instance. Bot gửi request qua 30 node và có nhiều lần thử hơn dự kiến.

**Phân tích:** Cần giới hạn phân tán atomic theo target/nguồn/chính sách, rate limit ở edge và giới hạn KDF tại node. Không khóa mọi người cùng IP NAT vô thời hạn.

### Tình huống D — Password reset đã commit nhưng node khác còn cache cũ

Sau khi reset ở node A, người dùng thử password cũ ở node B; B verify với hash được cache trước reset và phát session.

**Phân tích:** Lỗi consistency/revocation, không phải lỗi Argon2id. Cần invalidation và **authoritative credential/security epoch check** trước cấp quyền; không dựa cache cũ khi trạng thái security đã thay.

### Tình huống E — Rehash song song với reset mật khẩu

Node A verify password cũ và đang tính hash để nâng cost. Node B reset password và commit trước, A ghi sau.

**Phân tích:** A phải CAS theo credential version cũ và bỏ kết quả khi conflict; không ghi đè plaintext mới bằng hash của plaintext cũ. Session được phát cũng phải phù hợp security epoch mới.

### Tình huống F — Chỉ một region mất KMS

Region East có thể dùng pepper version 2, region West không gọi được KMS nên thay sang hash không pepper.

**Phân tích:** Đó là hạ cấp bảo mật và gây record không nhất quán. Giữ policy key version, fail closed hoặc dùng đường được phê duyệt; không tự thay giao thức hash chỉ vì dependency không sẵn sàng.

### Tình huống G — Argon2id làm một pod OOM

Cluster có nhiều pod nhưng một pod nhận nhiều login đồng thời, mỗi phép Argon2id dùng 64 MiB. Pod thiếu KDF semaphore và OOM.

**Phân tích:** Tổng số pod không bảo đảm từng pod an toàn. Giới hạn concurrency/local queue/RSS, phối hợp global abuse controls và không giảm cost âm thầm.

### Tình huống H — Token reset được tạo trên node A chỉ có trong memory A

Người dùng mở link reset qua node B rồi bị báo token không tồn tại. Nhóm muốn bắt sticky session để sửa.

**Phân tích:** Token/challenge cần được lưu ở nguồn tin cậy hoặc được thiết kế để verify xuyên node với chống replay/TTL; sticky session không giải quyết lỗi crash/failover và single-use concurrent.

### Tình huống I — Node khác nhau xử lý tiếng Việt có dấu

Node A chuẩn hóa NFC; node B dùng raw UTF-8. Người dùng đăng ký với dấu kết hợp rồi thỉnh thoảng đăng nhập thất bại.

**Phân tích:** Encoding/normalization là một phần contract của credential. Lưu version và verify theo policy của bản ghi, không tự đoán hoặc thử nhiều biến thể.

### Tình huống J — Hai region đổi mật khẩu khi mạng partition

East và West cùng nhận password reset cho một tài khoản, cả hai commit version 12. Sau khi mạng hồi phục, hệ thống dùng last-write-wins.

**Phân tích:** Cần authoritative writer/quorum/fencing hoặc quy tắc transaction rõ; timestamp-based last-write-wins có thể ghi đè security intent và hồi sinh credential cũ.

### Tình huống K — Email thông báo thành công nhưng session chưa bị thu hồi

Hệ thống báo “đã đăng xuất mọi thiết bị” ngay khi node A ghi event vào outbox, nhưng node B vẫn chấp nhận refresh token cũ.

**Phân tích:** Không đồng nhất notification với revocation. Cần kiểm tra enforcement ở mọi node/API và mô tả chính xác trạng thái đã hoàn tất.

### Tình huống L — Triển khai microservice hash qua queue

Nhóm lưu plaintext password trong message broker để worker rảnh hash sau vài phút.

**Phân tích:** Broker, backup, telemetry và nhiều worker trở thành nơi có thể lộ plaintext. Thay bằng đường xử lý có quyền và timeout rõ, KDF admission hữu hạn; nếu dùng KDF service, phải truyền bí mật qua kênh bảo mật và không lưu lâu.

## 26. Bộ kiểm thử nghiệm thu trên nhiều node

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Node A hash mật khẩu mới, node B verify | Verify đúng dù salt khác default của B |
| Node B hash cùng mật khẩu, node A verify | Verify thành công với record B |
| Hai lần tạo hash cùng password | Salt ngẫu nhiên độc lập; encoded hash thường khác |
| Password sai trên mọi node | Verify false, không tạo session |
| Legacy bcrypt/PBKDF2/scrypt/Argon2id record | Node được rollout đầy đủ verify theo salt/cost lưu |
| Metadata thuật toán/cost quá lớn hoặc bị sửa | Fail closed trước cấp phát KDF bất thường |
| Node A có target work factor mới | Node B vẫn verify hash A đã tạo theo stored cost |
| Rolling deploy reader trước writer | Không có node phục vụ không hiểu format mới |
| Writer mới bật trước reader trong test lỗi | Canary phát hiện incompatibility và chặn rollout |
| Unicode NFC/NFD, emoji và khoảng trắng | Đồng nhất encodingPolicyId, không trim ngoài policy |
| Bcrypt đầu vào hơn 72 byte | Chính sách xử lý byte rõ và tương thích legacy |
| Client gửi salt/cost/algorithm | Không thể override server policy |
| Salt generator chạy nhiều node | Không dùng seed dễ đoán, salt riêng cho mỗi credential mới |
| Đọc credential từ replica đang lag sau reset | Không phát full session từ hash stale |
| Cache credential trên node khác sau change | Invalidation và authoritative version check bảo vệ |
| Rehash song song trên hai node | CAS không ghi đè record mới |
| Rehash chạy đồng thời với password reset | Không hồi sinh mật khẩu cũ |
| Rehash lỗi DB hoặc CAS conflict | Không tính migrated và không overwrite |
| KDF concurrency vượt ngân sách từng node | Hàng đợi hữu hạn hoặc từ chối an toàn |
| Tổng bot requests phân tán qua nhiều node | Global rate limit/abuse policy còn hiệu lực |
| Shared rate limiter bị lỗi | Degraded policy không mở thử mật khẩu vô hạn |
| KMS/pepper version thiếu ở một region | Không bỏ pepper hoặc cho login yếu |
| KMS rotate khi rolling deployment | Record cũ/mới verify theo key version tương ứng |
| Reset token tạo ở node A, mở ở B, consume ở C | Cross-node TTL/purpose/single-use đúng |
| Hai node submit cùng một reset token | Chỉ tối đa một transaction commit |
| Token hết hạn khi KDF đang chạy | Bị recheck và từ chối tại commit |
| GET link do email scanner mở | Không consume challenge hoặc đổi password |
| Node clock lệch | Store/trusted time kiểm soát expiry |
| Password đúng nhưng MFA chưa xong | Chỉ partial auth scope hẹp, không full session |
| Node A hoàn tất password, B hoàn tất MFA | Challenge ràng buộc account/phiên và chống replay |
| MFA provider lỗi một vùng | Không bypass nếu policy yêu cầu |
| Password reset tăng security epoch | Mọi downstream API không tiếp tục chấp nhận phiên cũ trái policy |
| JWT ký hợp lệ nhưng epoch cũ | Bị từ chối hoặc giới hạn theo policy revocation |
| Retry change password khi response thất lạc | Idempotency/version tránh thay credential lặp không cần |
| Transaction credential commit nhưng outbox worker chậm | Quyền bảo vệ có hiệu lực, thông báo được retry đúng |
| DB primary down, replica stale | Không cấp full session dựa trên trạng thái cũ trái policy |
| Network partition giữa hai region | Không có blind last-write-wins cho credential |
| Rollback sau khi có record hash mới | Không downgrade/hash legacy và fleet vẫn verify được |
| Log/trace/profile ở mọi node | Không có password plaintext, pepper, token hoặc encoded hash không cần |
| Metrics KDF từng node và toàn cluster | Đo CPU/RSS/queue/p95/p99, không dựa số node đơn thuần |

**Kiểm thử nên có cả mức thuật toán lẫn mức hệ thống**: contract test xuyên node với mật khẩu giả, integration test credential store, concurrency test change/reset/rehash, chaos test KMS/limiter/DB partition, load test Argon2id/scrypt và kiểm thử access token sau revocation. Một bài test đăng nhập thành công trên một node đơn lẻ **không chứng minh** toàn cụm đúng.

## 27. Checklist triển khai hashing trong hệ thống phân tán

- [ ] Có **một policy tạo hash được phê duyệt** với version, owner và tham số benchmark.
- [ ] Tất cả node mới tạo hash bằng Argon2id/bcrypt/scrypt/PBKDF2 thích hợp với **salt CSPRNG riêng**.
- [ ] Không dùng salt cố định hoặc node ID/timestamp để “đồng nhất” kết quả hash.
- [ ] Verify luôn dùng salt/cost/thuật toán/encoding của **record đã lưu**, không dựa default node.
- [ ] Chuỗi hash hoặc schema lưu đủ metadata và có validator/allowlist cho cost/algorithm.
- [ ] Có contract test A hash → B verify và B hash → A verify.
- [ ] Đã version hóa Unicode/encoding policy; không trim/lowercase password tùy tiện.
- [ ] Đã xem xét bcrypt 72-byte và legacy behavior của mọi node/version.
- [ ] Khả năng verify format mới được rollout **trước** khi node bắt đầu ghi hash mới.
- [ ] Rollback không làm hạ cấp hash đã commit hoặc xóa verifier cần thiết.
- [ ] Credential store hỗ trợ atomic transaction/CAS và credential version.
- [ ] Rehash và đổi/reset đồng thời không hồi sinh mật khẩu cũ.
- [ ] Không giữ transaction/DB lock lâu trong khi chạy KDF memory-hard.
- [ ] Có authoritative/freshness checks để không cấp session từ credential cache/replica stale.
- [ ] Session/security epoch được thực thi thực tế tại mọi node và API downstream.
- [ ] MFA pending có state/challenge scope hẹp, dùng được xuyên node và chống replay.
- [ ] Reset token CSPRNG có TTL/purpose/single-use, kiểm tra lại ở transaction commit.
- [ ] Đồng hồ/nguồn thời gian có thẩm quyền xử lý token expiry trên các node.
- [ ] Rate limit toàn cụm theo account/nguồn/loại luồng, kết hợp per-node admission.
- [ ] Shared limiter lỗi có degraded mode đã được thiết kế, không bypass tự động mọi giới hạn.
- [ ] Mỗi node giới hạn KDF CPU/RAM concurrency; migration không chiếm hết suất login.
- [ ] Không giảm work factor âm thầm để tăng throughput hoặc xử lý sự cố OOM.
- [ ] Không lưu plaintext password trong broker, queue bền vững, cache hay logs.
- [ ] Nếu dùng KDF service riêng, có mTLS, quyền tối thiểu, size limit và chính sách retry.
- [ ] Pepper/KMS có key version, quyền phù hợp và fail-closed behavior; không lưu pepper cùng hash.
- [ ] Account credential có nguồn ghi có thẩm quyền/fencing khi multi-region failover.
- [ ] Không dùng timestamp last-write-wins không kiểm soát để quyết định credential nào có hiệu lực.
- [ ] Có idempotency/transaction semantics cho retry change/reset, không dựa hash string.
- [ ] Outbox và security notice gắn với commit, không đồng nhất queued email với delivered/actioned.
- [ ] Có dashboards theo từng node/region, hash policy version, KDF latency/RSS, CAS conflict và replica lag.
- [ ] Có runbook/chaos tests cho lỗi node, DB primary, limiter, KMS, clock skew và network partition.
- [ ] Không để trạng thái phụ thuộc địa chỉ node hoặc sticky session như cơ chế bảo mật duy nhất.

## 28. Tổng kết: phân tán công suất, không phân tán trách nhiệm bảo mật

Nhiều node giúp dịch vụ xác thực mở rộng công suất và chịu lỗi, nhưng **không khiến việc lưu/xác minh mật khẩu tự an toàn hơn**. Mỗi node vẫn phải dùng password KDF được phê duyệt với salt ngẫu nhiên và work factor phù hợp; node xác minh phải đọc **đúng metadata của bản ghi**, không đòi hash mới tạo ở các node giống hệt nhau. Rủi ro mới xuất hiện khi **cấu hình lệch, đọc dữ liệu stale, rate limit chỉ local, rehash ghi đè reset, token không được thu hồi trên toàn cụm hoặc failover tạo hai nguồn sự thật**.

Một thiết kế tốt kết hợp **reader-before-writer rollout, credential version và CAS, authoritative/freshness checks, giới hạn KDF per-node và shared abuse control, quản lý pepper/KMS, MFA và session epoch**, cùng khả năng giám sát và thử nghiệm lỗi mạng. Khi thay mật khẩu, **commit và quyền truy cập có hiệu lực** mới là sự kiện cần tin cậy; một lời gọi hàm hash, một email đã xếp hàng hoặc một cache đã xóa ở một node không đủ để kết luận toàn bộ hệ thống an toàn.

**Kết luận:** **Hashing trên nhiều node** là bài toán giữ nguyên các bất biến của password hashing an toàn **trên toàn cụm và xuyên thời gian**. Hãy tạo hash mới với **salt CSPRNG mới, KDF/cost đúng policy**, verify bằng **salt/cost/encoding đã lưu**, ngăn stale read và stale write, giới hạn tổng chi phí xác thực trực tuyến và bảo đảm **mọi node đều thực thi MFA, reset, revocation và chính sách quyền truy cập**. Khi làm được những việc này, việc mở rộng từ một node sang nhiều vùng triển khai không làm yếu đi ranh giới bảo vệ mật khẩu của người dùng.
