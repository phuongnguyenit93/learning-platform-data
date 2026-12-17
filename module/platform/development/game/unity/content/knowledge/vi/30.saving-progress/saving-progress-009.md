# Bảo vệ dữ liệu nhạy cảm và đánh giá giới hạn chống sửa dữ liệu cục bộ

## Mục tiêu học tập

Một game Unity có thể lưu checkpoint, cấp độ, inventory và tùy chọn âm thanh vào thiết bị người chơi. Khi file save bị cắt giữa lúc ghi, người chơi có thể mất tiến trình; khi file chứa token hoặc thông tin cá nhân, dữ liệu có thể bị lộ; khi vàng hoặc thành tích được quyết định hoàn toàn từ file trên máy người chơi, một bản save bị chỉnh sửa có thể biến thành lợi thế không công bằng.

Những rủi ro này cần **ba nhóm giải pháp khác nhau**: **khôi phục khi lỗi**, **bảo mật dữ liệu**, và **xác thực tiến trình/thành tích**. Việc mã hóa một file không mặc nhiên giải quyết cả ba.

Bài thuộc chương **Lưu tiến trình** của module **GAME_UNITY**: phát triển và phát hành game trong Unity bằng scene, GameObject/prefab, C# và MonoBehaviour, kết hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Phân loại dữ liệu lưu và xây dựng **mô hình mối đe dọa** phù hợp game offline/online.
2. Giải thích vì sao `PlayerPrefs`, `Application.persistentDataPath`, checksum và mã hóa không tự tạo môi trường lưu trữ đáng tin.
3. Phân biệt **SHA-256 không có khóa**, **HMAC**, **chữ ký số** và **mã hóa có xác thực (AEAD)**.
4. Xác định nơi nên lưu **khóa, token, dữ liệu cá nhân** và khi nào server phải có quyền quyết định.
5. Xây một lớp save C# có **phiên bản định dạng, giới hạn dữ liệu, kiểm tra lỗi và bản sao dự phòng**, đồng thời không gọi nhầm nó là giải pháp chống gian lận.
6. Đánh giá **replay/rollback, copy save sang tài khoản khác, sửa runtime, mất khóa, hỏng file và mất điện khi ghi**.
7. Lập ma trận kiểm thử trên Editor và build PC/Android/iOS, phân biệt kết quả đã kiểm tra với bảo đảm chưa có.

> **Kết luận thiết kế cần nhớ:** nếu một người kiểm soát thiết bị, file và tiến trình chạy của game, thì **client cục bộ không thể tự chứng minh tuyệt đối rằng dữ liệu của mình chưa từng bị sửa**. Các lớp bảo vệ ở client chủ yếu giảm tai nạn, hạn chế lộ dữ liệu và nâng chi phí tấn công. Những phần thưởng/cân bằng liên quan người chơi khác cần một **nguồn thẩm quyền độc lập**, thường ở server.

---

## 1. Trước khi chọn thuật toán: bảo vệ điều gì, khỏi ai?

Câu hỏi “Save có được bảo vệ chưa?” quá rộng. Phải tách thuộc tính và đối tượng tấn công.

| Mục tiêu | Câu hỏi | Ví dụ | Giải pháp chính |
| --- | --- | --- | --- |
| **Confidentiality – bí mật** | Người khác có đọc được nội dung không? | Token phiên, dữ liệu người dùng. | Giảm dữ liệu lưu; secure storage; mã hóa đúng cách. |
| **Integrity – toàn vẹn** | Dữ liệu có bị thay đổi ngoài dự kiến không? | HP hoặc vàng bị sửa; file hỏng. | Checksum cho lỗi ngẫu nhiên; MAC/chữ ký cho sửa đổi có chủ ý. |
| **Authenticity – nguồn gốc** | Dữ liệu có thật sự do nguồn được tin cậy tạo không? | Phần thưởng từ backend. | Chữ ký số/MAC với khóa được bảo vệ ngoài phạm vi kẻ sửa. |
| **Availability – khả dụng** | Game có load được sau crash/mất điện không? | Save bị cắt nửa file. | Ghi temp, backup, xác minh, phương án khôi phục. |
| **Freshness – tính mới** | Bản save hợp lệ này có phải phiên bản mới nhất không? | Khôi phục save cũ để lấy lại vật phẩm đã tiêu. | Revision/nonce ở server, kiểm tra rollback, giải quyết xung đột. |
| **Privacy – quyền riêng tư** | Có lưu quá nhiều dữ liệu không? | Email, chat, vị trí, thông tin trẻ em. | Data minimization, thời hạn lưu/xóa, quy trình quyền riêng tư. |

### Mô hình kẻ tấn công theo cấp độ

| Đối tượng | Khả năng | Phạm vi bảo vệ thực tế |
| --- | --- | --- |
| **Lỗi ghi, mất điện, storage đầy** | Làm file thiếu hoặc hỏng byte. | Phát hiện nội dung lỗi, backup và giao diện phục hồi. |
| **Người dùng tò mò** | Mở JSON, thay một vài con số bằng text editor. | Kiểm tra schema/giá trị, HMAC với khóa phù hợp có thể tăng rào cản. |
| **Người dùng có quyền truy cập file/app data** | Sao chép, thay, rollback file. | File ở app sandbox chỉ giảm mức độ truy cập; không bảo đảm chống sửa. |
| **Người có root/jailbreak hoặc sửa runtime** | Hook phương thức, patch DLL/IL2CPP, thay bộ nhớ hoặc bỏ qua hàm kiểm tra. | Kiểm tra thuần client có thể bị vượt qua; không đáng tin cho phần thưởng cạnh tranh. |
| **Attacker phía mạng** | Nghe lén/thay request nếu truyền không bảo vệ. | HTTPS/TLS, backend authentication/authorization, kiểm tra phía server. |

**Ví dụ phân biệt:** người chơi sửa một save offline để chơi thử mod thường là hành vi trong môi trường riêng. Ngược lại, tự báo số vàng đã chỉnh sửa để nhận vật phẩm được mua bán hoặc tranh bảng xếp hạng là vấn đề **công bằng/server trust**. Cách chống gian lận phải phù hợp thiết kế sản phẩm và không trừng phạt nhầm người chơi chỉ vì save bị hỏng.

## 2. Phân loại dữ liệu trước khi chọn nơi lưu

| Loại | Ví dụ | Nơi lưu nên cân nhắc | Có tin dữ liệu đó để quyết định thưởng không? |
| --- | --- | --- | --- |
| **Tùy chọn ít nhạy cảm** | Âm lượng Music, ngôn ngữ, graphics preset. | `PlayerPrefs` hoặc file cấu hình. | Không áp dụng. |
| **Save gameplay offline** | Checkpoint, kỹ năng, vật phẩm offline. | File trong `persistentDataPath`, validation/backup; có thể bảo vệ thêm. | Chỉ trong phạm vi offline. |
| **Nội dung cá nhân** | Tên tùy chỉnh, lịch sử hội thoại, dữ liệu profile. | Lưu tối thiểu, cần thiết mới giữ, bảo vệ thích hợp. | Không dựa vào đây để xác thực người dùng. |
| **Access/refresh token** | Token phiên đăng nhập backend. | Kho bảo mật nền tảng hoặc kiến trúc token được backend hỗ trợ. | Backend vẫn phải xác thực mỗi request. |
| **Phần thưởng/mua hàng có giá trị** | Currency online, entitlement, vật phẩm trade. | **Backend authoritative** và dữ liệu giao dịch. | Không tin giá trị khai báo từ save cục bộ. |
| **Bảng xếp hạng/thi đấu** | Best time, score, win/loss. | Server kiểm tra luật, replay/telemetry khi phù hợp. | Không tin client tự ký xác nhận thành tích. |

### Không lưu nếu không cần

Với **GAME_UNITY**, dữ liệu save của Player thường chỉ cần **ID checkpoint, lượng HP, inventory item IDs, flags nhiệm vụ, playtime và phiên bản schema**. Nó không cần chứa mật khẩu, secret API key, full payment details hoặc profile đầy đủ đã có trên backend.

Nếu một UI hiển thị email/nickname, chỉ lưu cache khi có nhu cầu thật; có chính sách xóa khi logout/xóa tài khoản. Không ghi token, thông tin cá nhân hoặc plaintext bí mật vào `Debug.Log`, crash reports, ảnh screenshot, analytics events và file backup.

## 3. PlayerPrefs và persistentDataPath không phải “secure vault”

### 3.1. PlayerPrefs

`PlayerPrefs` tiện để lưu `int`, `float`, `string` giữa các lần chạy:

~~~csharp
PlayerPrefs.SetFloat("MusicVolume", 0.75f);
PlayerPrefs.SetInt("LanguageIndex", 1);
PlayerPrefs.Save();
~~~

Nhưng Unity ghi rõ **PlayerPrefs được lưu cục bộ, không mã hóa; không dùng cho dữ liệu nhạy cảm**. Đổi key name thành chuỗi khó đoán, mã hóa Base64 hoặc xáo trộn số vàng không làm nó trở nên đáng tin.

Dùng PlayerPrefs cho **settings** là hợp lý. Đừng cho game online quyết định “đã mua DLC” hoặc “số tiền còn lại” chỉ từ một `PlayerPrefs.GetInt`.

### 3.2. Application.persistentDataPath

`Application.persistentDataPath` cung cấp thư mục lưu file giữa những lần chạy, nhưng:

- **Nó không tự mã hóa hoặc xác thực file**.
- Đường dẫn và quyền truy cập khác theo nền tảng; trên Android thường nằm ở thư mục dữ liệu ngoài dành riêng cho app, không mặc nhiên là vùng bí mật như Android Keystore.
- Trên iOS, nội dung Documents nằm trong app container; phải xem xét backup/exposure và Data Protection của nền tảng.
- Trên WebGL, persistence dựa vào môi trường trình duyệt/IndexedDB; cache và khả năng xóa phụ thuộc trình duyệt/host.
- Trên một số nền tảng như tvOS, API có thể không cung cấp đường dẫn lưu file thông thường; cần cơ chế riêng.
- Việc giữ **Bundle Identifier** ổn định ảnh hưởng khả năng tìm lại dữ liệu sau update trên mobile.

Ví dụ dùng đường dẫn cố định:

~~~csharp
using System.IO;
using UnityEngine;

string savePath = Path.Combine(
    Application.persistentDataPath, "slot0.save.json");
~~~

**Không cho một chuỗi tên file từ dữ liệu save chưa được tin cậy chảy trực tiếp vào `Path.Combine` hoặc API thao tác tệp**. Nếu dữ liệu chứa `checkpointId`, dùng nó làm **lookup key trong danh sách cho phép** của game, không lấy nó làm path/scene address tùy ý.

Tài liệu Unity: [PlayerPrefs](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playerprefs), [Application.persistentDataPath](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/application/persistentdatapath).

---

## 4. Checksum, hash, HMAC, chữ ký và encryption: mỗi loại làm được gì?

| Biện pháp | Giúp phát hiện file hỏng ngẫu nhiên? | Chống sửa có chủ ý? | Giữ bí mật? | Điều kiện/rủi ro |
| --- | --- | --- | --- | --- |
| **CRC32 / checksum đơn giản** | Có | **Không** | Không | Người sửa có thể tính lại checksum. |
| **SHA-256(data)** | Có | **Không** | Không | Người sửa thay data rồi tính lại hash. |
| **HMAC-SHA256(key,data)** | Có | Có, **khi key thực sự bí mật với kẻ tấn công** | Không | Key lộ hoặc client bị hook thì có thể giả MAC/bỏ kiểm tra. |
| **Chữ ký số** | Có | Có, khi **private key** nằm ở nơi tin cậy | Không | Public key có thể phân phối cùng game; không đặt private key ký giải thưởng trong client. |
| **AES-GCM / ChaCha20-Poly1305 (AEAD)** | Có, qua authentication tag | Có, khi khóa/nonce được quản lý đúng | **Có** | Mất khóa ⇒ không đọc được; cùng khóa/nonce dùng lại có thể phá an toàn. |
| **Obfuscation, Base64, XOR** | Không phải cơ chế đáng tin | Không | Không | Chỉ che hình thức, dễ đảo ngược. |
| **Server-authoritative validation** | Có thể | **Bảo vệ quyết định phía server** | Tùy hệ thống | Cần xác thực user, quyền và chống replay/rollback. |

### 4.1. SHA-256 không phải chữ ký

Nếu file chứa:

~~~json
{
  "progress": {"coins": 150, "checkpointId": "forest_03"},
  "sha256": "HASH_CUA_PROGRESS"
}
~~~

Game kiểm `SHA256(progress) == sha256` có thể phát hiện **byte bị lỗi**, nhưng người biết cấu trúc file dễ đổi `coins:150` thành `coins:9999` rồi tính lại SHA-256. Vì hash **không có secret**, đây không phải chứng thực nguồn gốc.

**Bài học thiết kế:** đừng đặt tên tính năng này là `AntiCheatSave`. Gọi đúng: **corruption detection** hoặc **checksum verification**.

### 4.2. HMAC cần một bí mật có ý nghĩa

HMAC nhận dữ liệu và **secret key**:

\[
tag = \operatorname{HMAC}_{K}
(\text{version}\,\|\,\text{accountId}\,\|\,\text{slotId}\,\|\,\text{revision}\,\|\,\text{payload})
\]

Các trường được ghép bằng **một định dạng byte rõ ràng, không nhập nhằng** (ví dụ length-prefix/serializer xác định), không phải nối tùy tiện các chuỗi không có phân cách.

- Nếu **khóa HMAC được hardcode trong C#**, đưa vào asset, IL2CPP binary hoặc tạo từ SystemInfo.deviceUniqueIdentifier, người phân tích app có thể tìm/giả mạo.
- Nếu Android Keystore/iOS Keychain bảo vệ khóa theo thiết bị, việc trích xuất khóa khó hơn; nhưng attacker kiểm soát runtime vẫn có thể **đưa dữ liệu cần ký cho ứng dụng ký**, hook thao tác hoặc bỏ qua bước kiểm.
- Một **HMAC do server tạo bằng khóa chỉ server biết** có thể cho server xác thực một gói dữ liệu chính server phát hành; nhưng client không thể tự tạo MAC mới cho thay đổi offline hợp lệ mà không nhờ server.

OWASP khuyến nghị kiểm tra toàn vẹn bằng MAC với khóa lưu trong **keystore** phù hợp khi cần bảo vệ dữ liệu trên thiết bị, đồng thời cảnh báo MAC chỉ là **defense-in-depth** nếu attacker có thể sửa runtime.

Nguồn: [OWASP – Implementing storage integrity checks](https://mas.owasp.org/MASTG/best-practices/MASTG-BEST-0066/).

### 4.3. Chữ ký số phù hợp cho dữ liệu do server phát hành

Ví dụ backend tạo một **reward receipt** chứa:

~~~text
accountId, itemId, quantity, rewardEventId,
serverRevision, issuedAt, expiresAt
~~~

Server ký payload bằng **private key**; game có thể xác minh bằng **public key** công khai. Client **không có private key**, nên không thể tự tạo receipt hợp lệ mới theo thiết kế mật mã.

**Nhưng:** hacker vẫn có thể patch hàm verify trong client để **tự hiển thị** vật phẩm. Nếu reward có giá trị online, **server cũng phải tự kiểm tra chữ ký, account, revision và luật giao dịch** trước khi trao quyền thực tế. Chữ ký chỉ mang tính xác thực nội dung, **không tự ngăn một receipt cũ bị phát lại**.

### 4.4. Mã hóa nên đi cùng xác thực

Khi thực sự cần bảo mật file chứa thông tin nhạy cảm, ưu tiên **mã hóa có xác thực – AEAD**, dùng library/platform API được kiểm chứng:

~~~mermaid
flowchart TD
    P["SaveData đã validate"] --> S["Serialize và đóng gói version/account/slot"]
    S --> E["AEAD Seal<br/>key bảo vệ + nonce duy nhất + AAD"]
    E --> F["Envelope: version, keyId, nonce,<br/>ciphertext, tag"]
    F --> D["Lưu file và backup theo policy"]
    D --> R["Read envelope + kiểm giới hạn"]
    R --> O{"AEAD Open / verify tag"}
    O -- Không --> Reject["Reject, báo lỗi / bản sao dự phòng"]
    O -- Có --> V["Deserialize + Validate gameplay"]
~~~

**Các quy tắc bắt buộc:**

1. **Không tự viết cipher/crypto mode.** Chọn API đã được kiểm thử, chẳng hạn AES-GCM theo nền tảng và phiên bản runtime hỗ trợ; hoặc lớp native bảo mật tương ứng.
2. Tạo **nonce/IV mới và không lặp với cùng khóa**, dùng nguồn ngẫu nhiên mật mã khi cần. Không dùng `UnityEngine.Random` cho khóa/nonce mật mã.
3. Xác thực cả metadata có ý nghĩa như **formatVersion, accountId, slotId, revision** bằng AAD hoặc đưa chúng vào plaintext được mã hóa/xác thực.
4. Kiểm **tag thành công trước khi tin plaintext**; từ chối file sai, không cố parse một bản giải mã thất bại.
5. Lưu **keyId/version** để hỗ trợ đổi khóa. **Không** lưu key cùng ciphertext, cũng không in key ra log.
6. Mã hóa có xác thực **không tự chống rollback**: một file cũ có nonce/tag hợp lệ vẫn có thể được chép lại nếu không có bộ đếm/nguồn mới hơn nằm ngoài chính file đó.

**Lưu ý Unity/IL2CPP:** mức hỗ trợ `System.Security.Cryptography.AesGcm`, native keystore và các library thay đổi theo Unity runtime, scripting backend và nền tảng. Đừng sao chép đoạn dùng API crypto .NET bất kỳ rồi coi là portable PC/Android/iOS; hãy thử đúng player build và plugin, đặc biệt khi dùng hardware-backed keys.

Nguồn: [OWASP Mobile Application Security](https://cheatsheetseries.owasp.org/cheatsheets/Mobile_Application_Security_Cheat_Sheet.html), [OWASP Mobile App Cryptography](https://mas.owasp.org/MASTG/0x04g-Testing-Cryptography/).

## 5. Khóa và dữ liệu bí mật nên nằm ở đâu?

| Nền tảng/kiến trúc | Lựa chọn phù hợp | Điều không nên làm |
| --- | --- | --- |
| **Android** | Android Keystore cho khóa/crypto operations; ưu tiên phần cứng khi có và đúng chính sách. | Hardcode key trong Unity C#, SharedPreferences hoặc file cạnh save. |
| **iOS** | Keychain Services cho khóa/token nhỏ, Data Protection/file protection thích hợp. | Lưu token trong PlayerPrefs hoặc JSON không bảo vệ. |
| **PC** | Kho bảo mật của hệ điều hành hoặc SDK đã kiểm chứng cho user-specific secrets. | Dùng một mật khẩu cố định chung cho mọi bản game. |
| **WebGL** | Xem JavaScript/browser là môi trường có thể đọc/sửa; backend quyết định những dữ liệu có giá trị online. | Đặt secret dài hạn trong JavaScript asset hoặc local storage. |
| **Backend/cloud** | Server quản lý private key, giao dịch, entitlement, revision. | Tin những giá trị client tự báo mà không xác minh quyền. |

**Android Keystore** có thể giữ key không xuất ra tiến trình app, giúp giảm rủi ro bị trích key khỏi package hoặc bản sao lưu. Nhưng một attacker điều khiển tiến trình app có thể **yêu cầu dùng khóa** hoặc hook kết quả kiểm tra; Keystore không biến client thành server tin cậy.

**iOS Keychain** chuyên chứa bí mật nhỏ; không nên dồn toàn bộ file world state nhiều MB vào Keychain. Bảo vệ file save bằng cơ chế mã hóa file và quản lý key riêng, đồng thời xét backup/restore/uninstall.

### Khi mất khóa thì sao?

- Người dùng **gỡ cài đặt app**, chuyển điện thoại, restore cloud backup hoặc thay tài khoản có thể làm dữ liệu Keychain/Keystore không còn khớp file save.
- File được mã hóa bằng khóa thiết bị cũ không tự giải mã trên thiết bị mới.
- Nếu thiết kế có **cloud cross-device**, cần cơ chế khóa/account migration được backend hỗ trợ hoặc giữ bản save theo chính sách sync có xác thực.
- Nếu không thể phục hồi, game phải **thông báo rõ**, không xóa/cập nhật file đã lỗi trước khi người dùng quyết định.

Nguồn: [Android Keystore](https://developer.android.com/privacy-and-security/keystore), [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain-services), [OWASP Key Storage](https://mas.owasp.org/MASWE-0003/).

## 6. Định dạng save nên tách dữ liệu gameplay và envelope

Một mẫu cấu trúc file an toàn hơn so với lưu trực tiếp các field thành string rời rạc:

~~~json
{
  "formatVersion": 2,
  "profileId": "profile-opaque-id",
  "slotId": "slot0",
  "revision": 42,
  "protection": {
    "algorithm": "AEAD_IMPLEMENTATION_CHOSEN",
    "keyId": "device-key-v2",
    "nonce": "BASE64_NONCE",
    "ciphertext": "BASE64_CIPHERTEXT",
    "tag": "BASE64_TAG"
  }
}
~~~

**Đây là sơ đồ định dạng, không phải ciphertext hoặc implementation hợp lệ.** Nếu dùng AEAD, tất cả metadata có ảnh hưởng quyền/trạng thái phải được xác thực, và `revision` phải được so với nguồn tin cậy hơn nếu muốn chống rollback. Nếu không cần bí mật, có thể lưu dữ liệu JSON thông thường **không mã hóa** cùng checksum để chẩn đoán lỗi.

### Năm bước load bắt buộc

1. **Kiểm giới hạn file trước khi đọc hết:** kích thước hợp lý theo slot, không cho một save dài hàng GB làm cạn RAM.
2. **Parse envelope với schema version**; từ chối định dạng không nhận biết.
3. **Kiểm integrity/authentication** trước khi tin dữ liệu, nếu có MAC/AEAD. Với checksum, hiểu đó chỉ là phát hiện lỗi ngẫu nhiên.
4. **Parse gameplay snapshot và validate:** phạm vi số, định dạng ID, danh sách item, quan hệ checkpoint/level, phiên bản migration.
5. **Commit vào gameplay sau khi toàn bộ bước trước PASS**; không cập nhật Player/Inventory từng field rồi mới phát hiện file hỏng.

### Ví dụ validation

| Trường | Ví dụ kiểm tra | Lý do |
| --- | --- | --- |
| `schemaVersion` | Chỉ nhận phiên bản đã hỗ trợ/migrate. | Tránh hiểu sai field khi update game. |
| `health` | 0 đến max health hợp lệ của gameplay. | Giảm crash/UI sai; không phải kiểm chứng gian lận. |
| `coins` | Không âm, không vượt giới hạn dữ liệu hợp lý. | Tránh overflow/hỏng, nhưng **không xác thực phần thưởng**. |
| `checkpointId` | Thuộc danh sách checkpoint đã ship/mở khóa. | Không cho string tùy ý đi tới SceneManager/Addressables. |
| `inventoryItemIds` | Chỉ ID đã tồn tại, số lượng không âm. | Tránh reference asset thiếu và item bất hợp lệ. |
| `playSeconds` | Hữu hạn, không âm, không NaN/Infinity. | Tránh phép tính/hiển thị hỏng. |
| `profile/account` | Đúng tài khoản hiện tại khi có backend. | Không dùng nhầm save/tài khoản khác. |

**Validation chỉ chứng minh dữ liệu trong miền hợp lệ, không chứng minh nguồn gốc.** Một giá trị `coins = 9999` có thể nằm trong khoảng cho phép nhưng vẫn là vàng gian lận.

---

## 7. C# hoàn chỉnh: save offline có checksum và bản sao dự phòng

Ví dụ dưới đây dùng **JsonUtility + SHA-256** để **phát hiện lỗi/cắt file**, cùng **file .tmp/.bak** để có đường khôi phục. Nó **không mã hóa**, **không có khóa bí mật**, **không chống người cố ý tính lại hash**. Chính tên class `LocalSaveWithChecksum` cũng thể hiện giới hạn.

Tạo file `LocalSaveWithChecksum.cs`. Mẫu lưu **một slot**, đồng bộ trên main thread và phù hợp snapshot nhỏ của game offline; với save lớn/streaming cần kiến trúc I/O riêng.

~~~csharp
using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

[Serializable]
public sealed class ProgressSnapshot
{
    public int schemaVersion = 1;
    public string checkpointId = "start";
    public int levelIndex = 1;
    public int health = 100;
    public int coins = 0;
    public float playSeconds = 0f;
}

[Serializable]
public sealed class SaveEnvelope
{
    public int formatVersion = 1;
    public string payloadJson;
    public string sha256Base64;
}

public static class LocalSaveWithChecksum
{
    private const int SchemaVersion = 1;
    private const int FormatVersion = 1;
    private const long MaxFileBytes = 64 * 1024;

    private static string MainPath =>
        Path.Combine(Application.persistentDataPath, "slot0.save.json");

    private static string BackupPath => MainPath + ".bak";
    private static string TempPath => MainPath + ".tmp";

    // Dữ liệu gameplay phải lấy từ nguồn nội bộ của game;
    // đoạn này kiểm tính hợp lệ về cấu trúc/phạm vi.
    private static bool Validate(ProgressSnapshot data)
    {
        if (data == null || data.schemaVersion != SchemaVersion ||
            data.levelIndex < 1 || data.levelIndex > 200 ||
            data.health < 0 || data.health > 100 ||
            data.coins < 0 || data.coins > 1000000 ||
            float.IsNaN(data.playSeconds) ||
            float.IsInfinity(data.playSeconds) ||
            data.playSeconds < 0 || data.playSeconds > 100000000f ||
            string.IsNullOrEmpty(data.checkpointId) ||
            data.checkpointId.Length > 32)
            return false;

        foreach (char c in data.checkpointId)
        {
            bool allowed =
                (c >= 'a' && c <= 'z') ||
                (c >= 'A' && c <= 'Z') ||
                (c >= '0' && c <= '9') ||
                c == '_' || c == '-';

            if (!allowed)
                return false;
        }

        // Trong game thật, đối chiếu checkpointId với danh sách
        // checkpoint thuộc level và đã được mở khóa.
        return true;
    }

    private static string Checksum(string payloadJson)
    {
        byte[] bytes = Encoding.UTF8.GetBytes(payloadJson);
        using (SHA256 sha = SHA256.Create())
        {
            return Convert.ToBase64String(sha.ComputeHash(bytes));
        }
    }

    private static bool TryReadFile(
        string path, out ProgressSnapshot progress)
    {
        progress = null;

        try
        {
            if (!File.Exists(path))
                return false;

            long length = new FileInfo(path).Length;
            if (length <= 0 || length > MaxFileBytes)
                return false;

            string json = File.ReadAllText(path, Encoding.UTF8);
            SaveEnvelope envelope =
                JsonUtility.FromJson<SaveEnvelope>(json);

            if (envelope == null ||
                envelope.formatVersion != FormatVersion ||
                string.IsNullOrEmpty(envelope.payloadJson) ||
                string.IsNullOrEmpty(envelope.sha256Base64))
                return false;

            // Kiểm tra lỗi byte, KHÔNG phải HMAC/chữ ký.
            if (Checksum(envelope.payloadJson) !=
                envelope.sha256Base64)
                return false;

            ProgressSnapshot data =
                JsonUtility.FromJson<ProgressSnapshot>(
                    envelope.payloadJson);

            if (!Validate(data))
                return false;

            progress = data;
            return true;
        }
        catch (Exception error) when (
            error is IOException ||
            error is UnauthorizedAccessException ||
            error is ArgumentException)
        {
            return false;
        }
    }

    public static bool TrySave(
        ProgressSnapshot progress, out string error)
    {
        error = null;

        if (!Validate(progress))
        {
            error = "Snapshot không hợp lệ.";
            return false;
        }

        if (string.IsNullOrEmpty(Application.persistentDataPath))
        {
            error = "Platform không cung cấp save directory.";
            return false;
        }

        string payloadJson = JsonUtility.ToJson(progress);
        var envelope = new SaveEnvelope
        {
            formatVersion = FormatVersion,
            payloadJson = payloadJson,
            sha256Base64 = Checksum(payloadJson)
        };

        try
        {
            Directory.CreateDirectory(
                Application.persistentDataPath);

            // 1. Viết file tạm, không ghi trực tiếp đè main.
            File.WriteAllText(
                TempPath, JsonUtility.ToJson(envelope),
                new UTF8Encoding(false));

            // 2. Xác minh file vừa ghi có thể đọc lại.
            if (!TryReadFile(TempPath, out _))
            {
                error = "Không xác minh được file tạm.";
                return false;
            }

            // 3. Chỉ backup main khi nó còn hợp lệ.
            // Nếu main đã hỏng, đừng đè bản backup tốt.
            if (File.Exists(MainPath) &&
                TryReadFile(MainPath, out _))
            {
                File.Copy(MainPath, BackupPath, true);
            }

            // 4. Copy có thể bị ngắt giữa chừng; backup
            // giúp khôi phục nhưng KHÔNG đảm bảo atomic.
            File.Copy(TempPath, MainPath, true);
            File.Delete(TempPath);
            return true;
        }
        catch (Exception exception) when (
            exception is IOException ||
            exception is UnauthorizedAccessException)
        {
            // Không log JSON, token hoặc nội dung nhạy cảm.
            error = "Không ghi được save: " +
                    exception.GetType().Name;
            return false;
        }
    }

    public static bool TryLoad(
        out ProgressSnapshot progress,
        out bool recoveredFromBackup)
    {
        recoveredFromBackup = false;

        if (string.IsNullOrEmpty(Application.persistentDataPath))
        {
            progress = null;
            return false;
        }

        if (TryReadFile(MainPath, out progress))
            return true;

        if (TryReadFile(BackupPath, out progress))
        {
            recoveredFromBackup = true;
            return true;
        }

        progress = null;
        return false;
    }
}
~~~

### Cách dùng từ checkpoint

~~~csharp
// Đoạn gọi trong hệ thống lưu checkpoint có owner riêng.
// Không gọi trong Update mỗi frame.
var snapshot = new ProgressSnapshot
{
    schemaVersion = 1,
    checkpointId = "forest_03",
    levelIndex = 2,
    health = 75,
    coins = 150,
    playSeconds = 360f
};

if (!LocalSaveWithChecksum.TrySave(snapshot, out string error))
    Debug.LogWarning(error);

// Khi Continue:
if (LocalSaveWithChecksum.TryLoad(
        out ProgressSnapshot loaded, out bool usedBackup))
{
    if (usedBackup)
        Debug.LogWarning("Đang dùng bản save dự phòng.");

    // Sau đó đối chiếu level/checkpoint với danh sách hợp lệ
    // và chỉ commit vào Player/Inventory khi toàn bộ PASS.
}
~~~

**Vì sao đây là ví dụ thực hành tốt nhưng không phải giải pháp bảo mật?**

- Dữ liệu nằm ở **file JSON có thể đọc và sửa**.
- SHA-256 bảo đảm **payload đang lưu khớp giá trị hash**, nhưng người sửa hoàn toàn có thể **tính lại SHA-256 sau khi sửa coins**.
- `MaxFileBytes` chặn một số dữ liệu quá lớn; validation giới hạn giá trị và ký tự checkpoint; game thật cần thêm kiểm **quan hệ giữa item/quest/level**.
- File được ghi trước vào `.tmp` rồi kiểm tra, sau đó mới copy sang main. Nếu crash khi copy, main có thể hỏng, nhưng `.bak` có thể dùng để phục hồi.
- **Đây không phải atomic write**: `File.Copy` không hứa main luôn là một trong hai phiên bản hoàn chỉnh sau mất điện. Muốn atomic hơn, dùng cơ chế rename/replace/journal được hỗ trợ và kiểm thử riêng theo Windows/Android/iOS.
- Nếu main bị hỏng, `TryLoad` thử backup; **không tự ghi đè/xóa main hỏng**. Nên có UI thông báo người chơi đã khôi phục từ bản nào.
- `.tmp` còn lại sau crash không tự được tin là save đã commit. Có thể cung cấp công cụ recovery riêng để người chơi chọn nếu thật sự cần.
- I/O đồng bộ của ví dụ phù hợp save rất nhỏ, không phải quy tắc cho world state vài chục MB. Với save lớn, tạo snapshot an toàn trên main thread rồi dùng kiến trúc worker I/O phù hợp nền tảng; **không đụng GameObject/Transform từ worker thread**.

**Chưa có chống gian lận:** nếu game online quyết định cộng currency từ snapshot này, đó là **lỗi kiến trúc** dù checksum luôn PASS.

## 8. Ghi an toàn hơn, backup và xử lý crash thực tế

Khi save đủ quan trọng, cần thêm các yếu tố:

### 8.1. Ghi một snapshot nhất quán

Đừng đọc HP, inventory và quest flags vào những thời điểm khác nhau trong lúc gameplay tiếp tục thay đổi; có thể sinh save logic mâu thuẫn. Dùng một **snapshot** tại checkpoint/tạm dừng, giữ dữ liệu bất biến trong lúc serialize rồi ghi.

~~~mermaid
flowchart TD
  E["Checkpoint / Save request"] --> Snapshot["Chụp state nhất quán"]
  Snapshot --> Validate["Validate nội dung"]
  Validate --> Serialize["Serialize + (Seal nếu bảo mật)"]
  Serialize --> Tmp["Write temp + flush theo platform"]
  Tmp --> Verify["Readback temp / xác minh"]
  Verify --> Commit["Atomic replace nếu platform hỗ trợ<br/>hoặc best-effort + backup"]
  Commit --> Confirm["Thông báo Save thành công"]
  Verify -- Lỗi --> Keep["Giữ save/backup cũ; báo lỗi"]
~~~

**Tách “đã lưu” khỏi “đã yêu cầu lưu”.** Không báo thành công trước khi file đã ghi và xác minh; với cloud, còn phải chờ backend xác nhận bản revision tương ứng.

### 8.2. Bản backup có vòng đời riêng

- Giữ **ít nhất một bản đã xác minh** trong trường hợp chính bị hỏng.
- Không tự overwrite backup đang tốt bằng main đã hỏng.
- Cân nhắc nhiều thế hệ, chẳng hạn `slot0.bak1`/`bak2`, nếu game có quá trình lưu thường xuyên.
- Backup **phải được bảo vệ tương đương main** nếu chứa dữ liệu nhạy cảm; không mã hóa main nhưng để plaintext backup.
- File tạm, crash report, debug export và cloud snapshot cũng là bản sao dữ liệu cần quản lý theo chính sách quyền riêng tư.
- Khi key rotation hoặc schema migration, đừng xóa file cũ trước khi bản mới đã mở/xác minh thành công.

### 8.3. Trường hợp xung đột cloud

Nếu local có revision 42 nhưng cloud có revision 44:

- Xác định **nguồn thẩm quyền**. Với online entitlement/inventory, backend quyết định phiên bản hợp lệ.
- Với game offline có cloud sync, có thể cho người chơi xem hai bản cùng timestamp/progress rồi chọn, nhưng **client timestamp có thể bị thay đổi**; không dùng nó làm bằng chứng chống gian lận.
- Không âm thầm chọn file “nhiều coins nhất” nếu coins có giá trị giao dịch.
- Gửi lên server bằng idempotency key/revision thích hợp; backend phát hiện cập nhật lặp và cập nhật dựa trên stale revision.

## 9. Chống rollback và replay: “save cũ hợp lệ” vẫn có thể gây lỗi

Xét một game offline có save **sau khi đã tiêu 500 vàng**. Người chơi có thể chép lại save cũ trước khi mua đồ, giữ lại vàng và vật phẩm theo tình huống. Nếu save cũ có HMAC/AEAD tag hợp lệ, **kiểm tra mật mã vẫn PASS**.

| Tấn công | Vì sao checksum/MAC không tự giải quyết | Biện pháp khi cần tin cậy |
| --- | --- | --- |
| **Rollback** | File cũ đã được ký/mã hóa hợp lệ. | Counter/revision đáng tin ở nơi khác; với online là server. |
| **Replay reward** | Receipt hợp lệ bị gửi nhiều lần. | Server giữ `rewardEventId` đã dùng, reject duplicate. |
| **Copy slot/account** | File bảo vệ nhưng không gắn chủ thể vào tag. | Xác thực accountId/slotId trong payload/AAD + backend authorization. |
| **Clock tampering** | Người dùng đổi giờ thiết bị để lấy daily reward. | Server time và quy tắc event/reward ở server. |
| **Runtime patch** | Attacker bỏ qua hàm verify hoặc sửa state sau verify. | Server quyết định thay đổi có giá trị, giảm quyền client. |

**Không dùng PlayerPrefs để lưu “latestRevision” rồi xem như bộ đếm bảo mật:** người sửa file save thường có thể sửa cả PlayerPrefs. Một counter trong secure hardware có khả năng chống rollback cần được **hệ điều hành/hardware hỗ trợ thật**, với giới hạn thiết bị cụ thể; không giả định Android Keystore/Keychain thông thường tự cung cấp monotonic counter cho mọi ứng dụng.

### Online authority tối thiểu

~~~text
Client đề nghị: "Hoàn thành màn Forest, nhận 100 vàng"
  ↓ HTTPS + authenticated session
Backend:
  - Xác thực account/session.
  - Kiểm luật hoàn thành và điều kiện reward.
  - Kiểm rewardEventId chưa được nhận.
  - Ghi transaction + revision một lần.
  - Trả lại số vàng đã được server chấp nhận.
  ↓
Client cập nhật UI và lưu cache cục bộ.
~~~

Điểm mấu chốt: **server không nhận yêu cầu kiểu “coins = 999999” rồi tin kết quả**. Nó nhận **hành động/claim** và tự quyết định phần thưởng dựa trên luật, event và quyền đã biết. Với game PvP cần xử lý thêm cheat trong gameplay simulation, không chỉ save files.

## 10. Vì sao anti-tamper thuần client có giới hạn rõ ràng?

Các biện pháp phổ biến có thể tăng công tấn công, nhưng không tương đương server authority:

| Biện pháp | Có ích ở đâu? | Giới hạn |
| --- | --- | --- |
| **Obfuscation/IL2CPP** | Khiến việc đọc code trực tiếp khó hơn. | Binary vẫn có thể disassemble, patch hoặc hook. |
| **App signature / binary integrity check** | Phát hiện một số trường hợp package bị thay ngoài ý muốn. | Kẻ kiểm soát runtime có thể can thiệp luồng kiểm tra. |
| **Root/jailbreak detection** | Tạo tín hiệu rủi ro. | Có false positive/false negative, thường có thể bypass. |
| **Keystore/Keychain** | Bảo vệ key/token tốt hơn lưu file/plaintext. | Không bảo đảm logic game/runtime đã đáng tin. |
| **HMAC hoặc AEAD local** | Phát hiện một số sửa đổi, bảo mật nội dung khi quản lý key đúng. | Không tự ngăn replay/rollback hoặc hook. |
| **Remote attestation** | Bổ sung tín hiệu mức độ tin cậy thiết bị/app. | Có giới hạn nền tảng và rủi ro vận hành; server vẫn kiểm luật. |
| **Server-authoritative economy** | Bảo vệ giao dịch/vật phẩm có giá trị online. | Cần mạng, backend, xử lý downtime và đồng bộ dữ liệu. |

**Thiết kế thân thiện với offline game:** cho phép import/export save, modding hoặc cheat mode có nhãn rõ nếu đó là lựa chọn sản phẩm; tránh xóa tiến trình chỉ vì một checksum sai. Với mode thi đấu online, tách **dữ liệu không đáng tin của người dùng** khỏi các kết quả đã được server xác nhận.

## 11. Kiểm thử nhiều loại lỗi và tấn công ở mức QA

| ID | Thử nghiệm | Tiêu chí PASS |
| --- | --- | --- |
| **C01** | Ghi save hợp lệ, thoát ứng dụng, mở lại. | Load đúng snapshot, không mất checkpoint. |
| **C02** | Cắt đôi file main ở bản thử nghiệm. | Từ chối file hỏng, có đường khôi phục backup. |
| **C03** | Thay coins trong JSON nhưng không đổi SHA-256. | Checksum phát hiện lệch, không dùng dữ liệu. |
| **C04** | Thay coins và tính lại SHA-256. | Bài demo **phải ghi nhận có thể vượt qua checksum**; không báo đã chống cheat. |
| **C05** | Main hỏng nhưng backup đúng. | Đọc được backup, thông báo rõ nguồn khôi phục. |
| **C06** | Main và backup đều hỏng. | Không crash, không âm thầm reset nếu người dùng cần quyết định. |
| **C07** | File quá giới hạn hoặc JSON sai định dạng. | Từ chối trước khi áp dụng gameplay. |
| **C08** | health âm, playSeconds NaN/Infinity, ID sai. | Validation từ chối theo schema/luật. |
| **C09** | Tạo game build mới có schemaVersion khác. | Có đường migrate hoặc thông báo phiên bản không hỗ trợ. |
| **C10** | Ngắt ứng dụng lúc đang ghi main. | Không coi snapshot hỏng là thành công; kiểm backup/recovery. |
| **S01** | Lưu thử dữ liệu nhạy cảm bằng PlayerPrefs. | Kiểm thử chỉ để chứng minh PlayerPrefs **không được mã hóa**; bỏ cách này. |
| **S02** | Xóa/copy key từ thiết bị khác. | Quy trình file mã hóa báo mất/không khớp key; có UX phục hồi. |
| **S03** | Sửa authenticated envelope không cập nhật tag. | AEAD/HMAC có key đúng từ chối; không parse plaintext lỗi. |
| **S04** | Copy một ciphertext/tag hợp lệ cũ. | Đánh giá rõ hệ thống local có thể nhận rollback; online phải reject stale revision. |
| **S05** | Phát lại reward receipt cùng ID. | Server xử lý một lần, không cộng vàng lặp. |
| **S06** | Đổi accountId/slotId trong metadata ngoài ciphertext. | Xác thực metadata, không cấp nhầm quyền. |
| **S07** | Kiểm log và crash exports. | Không lộ token/key/PII/plaintext nhạy cảm. |
| **P01** | Android/iOS/PC Player Build trên thiết bị đích. | API file/crypto hoạt động đúng, không giả định chỉ Editor. |
| **P02** | Uninstall/reinstall, đổi máy, khôi phục backup. | Tài liệu hóa chính xác việc save/key có tồn tại và có đọc được. |
| **P03** | Máy hết dung lượng/không có quyền ghi. | Báo lỗi, giữ tiến trình cũ nếu có; không hiện “Saved” giả. |
| **P04** | Save lớn trong lúc combat/scene load. | Không gây hitch vượt ngân sách; I/O được lên lịch phù hợp. |
| **P05** | Cloud mất mạng và reconnect. | Cache/sync theo revision, không overwrite progress mới bằng bản cũ. |

**Các thử nghiệm có hành vi sửa file nên làm trên bản sao test**, không phá dữ liệu thật của người chơi. Với tình huống không có backend/crypto đã triển khai, ghi **NOT APPLICABLE**, không gán PASS chỉ vì code mẫu chưa có tính năng.

### Hướng kiểm tra hiệu năng

- Đo **kích thước snapshot, thời gian serialize, thời gian ghi/đọc file, số lần save/phút, CPU frame time p95, GC Alloc**.
- Nếu mã hóa, đo overhead AEAD/native keystore riêng với I/O, không quy mọi spike cho SHA-256.
- Không chạy đồng thời hai `TrySave` cho cùng slot nếu chưa có **serialization queue/lock**; thứ tự Save hoàn tất có thể khác thứ tự request.
- Không gọi save đồng bộ mỗi frame hoặc từ `OnApplicationQuit` như cơ chế **duy nhất**: mobile suspend/crash có thể không chạy quit như mong đợi. Dùng checkpoint/OnApplicationPause hợp lý, kiểm thử thực tế.

## 12. Bài thực hành: bảo vệ slot save cho game nhập vai

### Dữ kiện

Một game nhập vai Unity chơi **offline** nhưng có chế độ **đồng bộ tài khoản tùy chọn**:

- Slot local `slot0.save.json` lưu `checkpointId`, `levelIndex`, `health`, `coins` và `playSeconds`.
- Phiên bản schema bài tập là `1`; save thử có `checkpointId="forest_03"`, `levelIndex=2`, `health=75`, `coins=150`, `playSeconds=360`.
- Local file được ghi tại `Application.persistentDataPath` qua code `LocalSaveWithChecksum`.
- Giới hạn file **64 KiB** trong demo; backup `slot0.save.json.bak`.
- Game offline **không có server quyết định coins**; do đó không thể bảo đảm chống người chơi chủ động sửa tiến trình.
- Nếu bật đồng bộ, server sẽ giữ `accountId`, `serverRevision`, ledger currency online và một bảng `rewardEventId` đã sử dụng.
- **Không có khóa HMAC/AEAD hoặc plugin native keystore được cung cấp trong bài**, nên người học không được tuyên bố demo đã mã hóa.
- Mục tiêu hiệu năng giả định: 60 FPS, ngân sách frame lý tưởng khoảng **16,67 ms**; chưa có số đo I/O thực tế.

### Bài tập

1. Xác định dữ liệu trong save nào ít nhạy cảm, dữ liệu nào **không nên lưu**, và dữ liệu nào phải chuyển sang backend nếu có giá trị online.
2. Dùng `LocalSaveWithChecksum.TrySave` ghi snapshot và `TryLoad` đọc lại. Kiểm tra sau khi tắt/mở ứng dụng.
3. Mở file JSON test, đổi `coins` từ 150 sang 9999 nhưng không đổi hash; dự đoán và kiểm tra kết quả.
4. Thử tính lại checksum cho JSON đã chỉnh sửa; **ghi nhận rõ lỗ hổng chống sửa chủ ý của SHA-256**, không coi đây là lỗi implementation.
5. Làm hỏng main, để backup hợp lệ; gọi TryLoad và hiển thị “Đã khôi phục bản dự phòng”, sau đó cho người dùng xác nhận trước khi ghi save mới.
6. Dùng save chứa `health=-1`, `playSeconds=NaN` hoặc checkpoint không có trong danh sách level; nêu lớp validation còn thiếu trong demo.
7. Viết **thiết kế bảo mật** cho phiên bản có tài khoản: lưu access token ở secure storage, server phát hành revision, không chấp nhận `coins` do client tự kê khai.
8. Đề xuất **AEAD envelope** với `formatVersion`, `keyId`, `nonce`, `tag`, metadata xác thực; giải thích mất key và rollback. **Không cần tự viết AES-GCM**.
9. Thử hai tình huống: khôi phục save cũ còn hợp lệ và gửi hai lần một reward event; nêu kiểm tra cần đặt tại server.
10. Đo kích thước file, thời gian save/load, GC Alloc và frame p95 trên Development Build, thử thiết bị có dung lượng thấp nếu có.
11. Lập bảng PASS/FAIL/NOT APPLICABLE cho các ca C01–P05, kèm ảnh/log mô tả lỗi **đã loại bỏ thông tin nhạy cảm**.
12. Viết một trang phân tích: “Biện pháp nào giảm mất save? Biện pháp nào giữ kín dữ liệu? Biện pháp nào giúp server không tin client?”

### Tự đối chiếu

- SHA-256 **phát hiện khác biệt khi checksum không được cập nhật**, nhưng **không chứng minh save không bị giả mạo**.
- Không hardcode khóa trong client; Android Keystore/iOS Keychain giúp bảo vệ bí mật, không tự biến client thành môi trường tin cậy tuyệt đối.
- AEAD vừa mã hóa vừa xác thực nội dung, nhưng một **ciphertext cũ hợp lệ** vẫn có thể bị chép lại nếu không kiểm tính mới.
- Backup bảo vệ khả năng khôi phục khi lỗi file; bản backup cũng phải tuân thủ bảo mật/quyền riêng tư tương đương main.
- Client offline không được làm nguồn thẩm quyền cho leaderboard/currency có giá trị online.
- Tất cả dữ liệu ngoài bản save đều có thể bị lỗi: đồng bộ backend cần policy conflict, idempotency và revision.
- Số đo frame time/I/O phải lấy từ thiết bị thật; không dùng ngân sách **16,67 ms** làm kết quả đo.

## 13. Checklist triển khai và phát hành

- [ ] Có mô hình đe dọa và phân loại dữ liệu; không thu thập/lưu dữ liệu không cần thiết.
- [ ] Không lưu mật khẩu, secret key hoặc access token nhạy cảm trong PlayerPrefs/JSON.
- [ ] Dùng `persistentDataPath` đúng platform nhưng **không gọi nó là secure vault**.
- [ ] Save có schema version, bounds check, allowlist cho ID và migration plan.
- [ ] Ghi qua temp/backup hoặc storage API có bảo đảm phù hợp; không báo thành công khi write chưa hoàn thành.
- [ ] Kiểm tra và phục hồi main/backup khi crash/corruption, không overwrite bản tốt bằng bản lỗi.
- [ ] Không quảng cáo SHA-256/CRC là anti-cheat; phân biệt checksum, HMAC, signature, AEAD.
- [ ] Key crypto không hardcode; nonce không lặp lại với cùng key; metadata quan trọng được xác thực.
- [ ] Có chính sách mất key khi reinstall/chuyển máy và cloud recovery.
- [ ] Không tin save cục bộ để cấp currency/entitlement/leaderboard online.
- [ ] Backend kiểm account, authorization, revision, idempotency và replay khi có giao dịch.
- [ ] Không ghi token/PII/payload nhạy cảm vào logs, analytics, backups không bảo vệ.
- [ ] Đã thử file hỏng, truncate, đầy ổ, không có quyền, mất điện và bản build thật.
- [ ] Không save mỗi frame; không đọc/ghi GameObject từ background I/O thread.
- [ ] Có lựa chọn phục hồi/khởi tạo mới hợp lý, tránh mất tiến trình ngoài ý muốn.

## 14. Kết luận và tài liệu tham khảo

Một hệ thống save tốt phải **phục hồi được khi gặp sự cố**, **giảm dữ liệu nhạy cảm bị lộ**, và **không nhầm dữ liệu từ thiết bị người chơi là bằng chứng của phần thưởng/thành tích**. JSON cộng SHA-256 có thể đủ để phát hiện hỏng file trong game offline; nó không chống sửa chủ ý. HMAC, chữ ký và AEAD có ý nghĩa khi **khóa và metadata được quản lý đúng**; vẫn phải đánh giá **rollback và runtime patching**. Với vật phẩm/tiền/leaderboard online, server là nơi xác minh hành động và lưu trạng thái có giá trị.

**Tài liệu tham khảo chính thức và hướng dẫn bảo mật:**

1. Unity, [PlayerPrefs — Unity 6](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playerprefs): lưu cấu hình không mã hóa, không chứa dữ liệu nhạy cảm.
2. Unity, [Application.persistentDataPath — Unity 6](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/application/persistentdatapath): nơi lưu file theo platform và giới hạn hỗ trợ.
3. Unity, [JsonUtility](https://docs.unity3d.com/ScriptReference/JsonUtility.html) và [FromJson](https://docs.unity3d.com/ScriptReference/JsonUtility.FromJson.html): cấu trúc JSON tuân quy tắc Unity serialization.
4. Unity, [Script serialization rules](https://docs.unity3d.com/Manual/script-serialization-rules.html): field/schema và giới hạn serializer.
5. OWASP, [Mobile Application Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Mobile_Application_Security_Cheat_Sheet.html): data minimization, client trust và mã hóa lưu trữ.
6. OWASP, [Implementing Storage Integrity Checks](https://mas.owasp.org/MASTG/best-practices/MASTG-BEST-0066/): HMAC, key management và giới hạn trước runtime compromise.
7. OWASP, [Mobile App Cryptography](https://mas.owasp.org/MASTG/0x04g-Testing-Cryptography/): không hardcode key, chọn thuật toán và tham số đúng.
8. OWASP, [Sensitive Data Stored Unencrypted](https://mas.owasp.org/MASWE-0001/) và [Keys Outside Platform Keystore](https://mas.owasp.org/MASWE-0003/): hậu quả lưu secrets không đúng nơi.
9. Android Developers, [Android Keystore System](https://developer.android.com/privacy-and-security/keystore): non-exportable keys và giới hạn sử dụng khi app compromised.
10. Apple, [Keychain Services](https://developer.apple.com/documentation/security/keychain-services): nơi lưu secrets nhỏ trên Apple platforms.
11. Microsoft, [SHA256](https://learn.microsoft.com/en-us/dotnet/api/system.security.cryptography.sha256) và [HMACSHA256](https://learn.microsoft.com/en-us/dotnet/api/system.security.cryptography.hmacsha256): API và phân biệt hash có/không khóa.
12. Unity, [Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo CPU/GC, frame time khi serialize/save/load.

> **Phạm vi:** mã C# trong bài là ví dụ **phát hiện file hỏng và phục hồi đơn giản cho offline**, không phải implementation mã hóa, chống sửa file hoặc giao thức cloud production. Ghi file chưa bảo đảm atomic trên mọi hệ điều hành; tên API/crypto support phụ thuộc Unity version và scripting backend. Cần kiểm thử Editor và Player Build đúng PC/Android/iOS, kiểm tra luồng lỗi và quyền riêng tư. Content QA học thuật chuyên sâu thuộc STEP 6.
