# Đồng bộ đám mây và xử lý xung đột khi cần thiết trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, người học phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Lưu tiến trình là một trách nhiệm quan trọng: người chơi không muốn mất màn đã vượt qua khi đổi điện thoại, chơi offline hoặc đăng nhập trên thiết bị thứ hai.

**Đồng bộ đám mây (cloud sync)** giúp đưa bản lưu giữa các thiết bị, nhưng cũng tạo một câu hỏi khó: **điều gì xảy ra khi cả hai thiết bị cùng sửa một bản lưu trước khi kết nối lại?** Nếu chỉ ghi đè bằng file mới gửi lên, tiến trình trên một thiết bị có thể biến mất mà người chơi không hề được cảnh báo.

Sau bài này, bạn có thể:

1. Xác định **khi nào cần cloud sync**, khi nào lưu cục bộ là đủ.
2. Thiết kế dữ liệu gồm **save slot, account, schema version, server revision, baseline và trạng thái dirty**.
3. Phân biệt **mất mạng**, **chưa có bản lưu trên server**, **lỗi xác thực**, **xung đột** và **dữ liệu hỏng**.
4. Dùng **ghi có điều kiện (compare-and-swap, CAS)** dựa trên revision/ETag để tránh ghi đè âm thầm.
5. Chọn chính sách **giữ bản thiết bị, giữ bản đám mây, lưu thành hai ô** hoặc **gộp có điều kiện**.
6. Giải thích **three-way merge** và vì sao tiền tệ, vật phẩm hoặc lựa chọn cốt truyện không được gộp tùy tiện.
7. Đọc ví dụ C# mô phỏng hai thiết bị tranh chấp cùng một bản lưu và kiểm thử trạng thái.
8. Lập quy trình retry, sao lưu, bảo mật, đo tải và kiểm thử trên thiết bị đích.

## 1. Có thật sự cần đồng bộ đám mây không?

Không phải mọi game Unity đều cần cloud save. Tính năng này đáng cân nhắc khi:

- Người chơi có thể đăng nhập và chơi trên **nhiều thiết bị**.
- Tiến trình dài, có chi phí để khôi phục và cần giữ qua cài đặt lại.
- Game cho phép **offline** rồi cần đồng bộ khi có mạng.
- Sản phẩm có nhiều **save slot**, profile, hoặc chuyển từ tài khoản khách sang tài khoản đã đăng nhập.
- Nền tảng/phát hành yêu cầu tích hợp một hệ lưu trực tuyến phù hợp.

Lưu cục bộ có thể đủ cho prototype, game chơi một lần hoặc sản phẩm không có tài khoản và không hứa khả năng khôi phục. Nếu bổ sung cloud save, phải tính thêm **xác thực, chi phí server, quyền riêng tư, xử lý xung đột và hỗ trợ người chơi**.

**Không nhầm cloud save với backup tự động của hệ điều hành.** `Application.persistentDataPath` là thư mục lưu cục bộ của Unity; các cơ chế sao lưu của nền tảng có thể vận hành theo chính sách riêng, không tương đương một hệ đồng bộ theo account mà game kiểm soát.

### Ba mô hình thường gặp

| Mô hình | Ưu điểm | Giới hạn |
| --- | --- | --- |
| **Local-only** | Đơn giản, chạy offline, ít phụ thuộc mạng | Khó chuyển thiết bị/khôi phục khi mất dữ liệu |
| **Cloud-authoritative** | Server kiểm soát trạng thái chính thức; phù hợp dữ liệu kinh tế/giao dịch | Phụ thuộc kết nối cho các thao tác quan trọng; tốn backend |
| **Offline-first + cloud sync** | Chơi được offline, đồng bộ khi kết nối trở lại | Có thể tạo hai nhánh tiến trình, cần giải quyết conflict |

Bài dùng **offline-first** để dạy các tình huống khó nhất. Với game có mua bán, bảng xếp hạng hoặc tiền tệ ảnh hưởng nhiều người chơi, một số phần dữ liệu phải **server-authoritative** thay vì đưa tất cả vào cùng file save tự do sửa offline.

## 2. Những khái niệm phải tách biệt

Một thiết bị có thể giữ ba lớp thông tin:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Local snapshot** | Tiến trình hiện nằm trên thiết bị | Qua màn 4, 120 xu |
| **Cloud snapshot** | Tiến trình server đang giữ cho account và slot | Qua màn 3, 100 xu |
| **Baseline** | Bản chung cuối cùng mà client biết đã đồng bộ | Revision `R7`, màn 3 |
| **Dirty** | Local đã thay đổi kể từ baseline | `true` sau khi qua màn 4 |
| **Server revision** | Token nhận diện một phiên bản đã commit trên server | `R7`, `R8` hoặc ETag opaque |
| **Schema version** | Phiên bản cấu trúc dữ liệu của game | `saveFormatVersion = 3` |
| **Save slot** | Ô lưu độc lập trong một account | `slot-1`, `slot-2` |
| **Sync state** | Trạng thái điều phối upload/download/conflict | `PendingUpload`, `Conflict` |

**Server revision không phải schema version.** Schema version chỉ cho biết dữ liệu gồm những field gì và cần migration nào; revision mô tả **lần commit** của một slot trên server.

**Timestamp không phải bằng chứng ai đúng hơn.** Đồng hồ hai thiết bị có thể lệch, người chơi thay múi giờ, ứng dụng bị treo rồi khôi phục hoặc một nhánh offline được chơi hàng giờ trước khi upload. Thời gian có ích để **hiển thị cho người chơi**, nhưng không an toàn làm quy tắc duy nhất để tự ghi đè.

### Một mô hình lưu đơn giản

```json
{
  "saveFormatVersion": 3,
  "slotId": "slot-1",
  "progress": {
    "highestUnlockedStage": 4,
    "coins": 120,
    "tutorialCompleted": true,
    "storyBranch": "forest"
  }
}
```

Ngoài payload gameplay, client nên quản lý **metadata đồng bộ** ở lớp lưu cục bộ:

```json
{
  "accountScope": "account-current",
  "slotId": "slot-1",
  "baseRevision": "R7",
  "dirty": true,
  "pendingOperationId": null
}
```

Trong ví dụ, `accountScope` chỉ minh họa mối liên hệ giữa slot và account. **Không tin giá trị account ID do client gửi để quyết định quyền truy cập**: server phải dựa trên thông tin xác thực hợp lệ và kiểm tra quyền sở hữu slot.

## 3. Kiến trúc: lưu cục bộ trước, đồng bộ sau

Đối với game offline-first, mỗi lần qua checkpoint không nên phải chờ mạng mới xác nhận thành công.

```text
Gameplay event (checkpoint / quest / save request)
                 │
                 ▼
          SaveData Snapshot
                 │
       Validate + schema version
                 ▼
          Local Save Store
   (ghi an toàn, cập nhật dirty)
                 │
                 ▼
           Sync Coordinator
     ┌───────────┴────────────┐
     │ Có mạng và đã đăng nhập │
     │ Có bản lưu server?      │
     └───────────┬────────────┘
                 ▼
       GET snapshot + revision
                 │
    ┌────────────┼─────────────┐
    ▼            ▼             ▼
   Đồng bộ       Upload có      Conflict
   từ cloud      điều kiện      cần xử lý
                 │
                 ▼
           Cloud Save Backend
     (auth, version, CAS, storage)
```

### Phân quyền rõ giữa các lớp

- **Gameplay Save Collector:** gom trạng thái nhân vật, checkpoint, scene, nhiệm vụ; không trực tiếp gọi HTTP trong từng `MonoBehaviour`.
- **Local Store:** serialize, kiểm tra version và ghi file vào `Application.persistentDataPath`; không tự chọn bản nào thắng khi có conflict.
- **Sync Coordinator:** theo dõi dirty/revision, kiểm tra mạng, backoff, đọc server và quản lý xung đột.
- **Cloud Backend:** xác thực account, đọc snapshot và thực hiện **ghi có điều kiện atomically**.
- **Conflict UI:** trình bày hai phiên bản để người chơi chọn khi hệ không gộp được an toàn.

**Không đưa toàn bộ logic này vào `OnApplicationQuit`.** Ứng dụng mobile có thể bị OS dừng mà không có thời gian upload; game phải lưu local sớm và đồng bộ bất đồng bộ khi có điều kiện.

## 4. Hai thiết bị cùng sửa một ô lưu: vì sao ghi đè xảy ra?

Giả sử máy A và máy B đều đọc bản lưu `slot-1` ở server revision **R7**:

| Thời điểm | Thiết bị A | Thiết bị B | Server |
| --- | --- | --- | --- |
| 1 | Tải R7, màn 3 | Tải R7, màn 3 | R7 |
| 2 | Offline, lên màn 4 | Offline, chọn nhánh truyện khác | R7 |
| 3 | Online, upload thay đổi | Vẫn offline | **R8** chứa tiến trình A |
| 4 | — | Online, muốn upload từ baseline R7 | R8 |
| 5 | — | Phải xử lý conflict | Không được âm thầm mất bản A |

Nếu B thực hiện một lệnh **ghi đè vô điều kiện**, server có thể trở lại “màn 3” dù A đã mở màn 4. Dấu hiệu như “B upload sau nên B mới nhất” **không đủ** để kết luận dữ liệu B là tốt hơn.

### Baseline là điểm mấu chốt

Đối với B:

- `baseRevision = R7`: bản chung gần nhất đã xác nhận.
- `localDirty = true`: B có tiến trình chưa upload.
- `serverRevision = R8`: một thiết bị khác đã commit sau R7.

Vì server không còn ở baseline mà B dựa vào, B **không được upload như một bản thay thế thông thường**. Phải so sánh hoặc yêu cầu quyết định.

Ngược lại, nếu B **không dirty** và server chuyển từ R7 → R8, B có thể tải R8 để bắt kịp; không có tiến trình B cần bảo vệ.

## 5. Quy tắc đồng bộ cơ bản: bốn tình huống

| Local | Server so với baseRevision | Hành động an toàn |
| --- | --- | --- |
| **Không dirty** | Giống baseline | Không làm gì |
| **Không dirty** | Server mới hơn/khác baseline | Download, kiểm tra/migrate, thay local và cập nhật baseline |
| **Dirty** | Server vẫn đúng baseline | **Upload có điều kiện**, rồi đánh dấu clean khi xác nhận |
| **Dirty** | Server khác baseline | **Conflict**: giữ cả hai để giải quyết |

Đây là sơ đồ giản lược: khi có slot chưa tồn tại, tombstone, lỗi xác thực hoặc schema không hỗ trợ, cần nhánh xử lý riêng.

### Không có bản cloud chưa chắc có nghĩa “server trống”

Phải phân biệt:

- **404/NotFound có xác thực và scope đúng:** server xác nhận slot chưa được tạo, tùy API.
- **Timeout, DNS, mất mạng, 5xx:** **không biết** server đang có bản gì.
- **401/403:** cần đăng nhập lại hoặc không có quyền.
- **410/tombstone:** slot đã bị xóa có chủ đích; không được tự “hồi sinh” bản cũ.
- **Lỗi JSON/schema:** có dữ liệu nhưng không đọc được; cần giữ bản gốc để điều tra.

Nếu request thất bại vì mất mạng, **không** tạo “slot cloud mới” rồi ghi đè như thể server đã xác nhận không có dữ liệu.

### Máy còn dirty khi upload lỗi

Chỉ chuyển `dirty = false` sau khi có **xác nhận commit thành công và revision mới** (hoặc quy trình đối chiếu idempotent đã xác nhận server có nội dung mong muốn). Kết nối bị cắt ngay sau khi gửi request không chứng minh upload thất bại; server có thể đã nhận và ghi thành công.

## 6. Ghi có điều kiện: revision, ETag và compare-and-swap

**Compare-and-swap (CAS)** yêu cầu server kiểm tra một điều kiện **ngay trong cùng giao dịch với thao tác ghi**:

> “Chỉ ghi snapshot của tôi nếu revision trên server vẫn bằng revision tôi đã đọc.”

Ví dụ API giả định do dự án tự thiết kế:

```http
GET /api/me/saves/slot-1
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
ETag: "R7"
Content-Type: application/json

{ "saveFormatVersion": 3, "progress": { ... } }
```

Khi ghi từ baseline R7:

```http
PUT /api/me/saves/slot-1
Authorization: Bearer <access-token>
If-Match: "R7"
Content-Type: application/json

{ "saveFormatVersion": 3, "progress": { ... } }
```

Server kiểm tra revision hiện tại vẫn R7. Nếu đúng: commit và trả token mới, ví dụ `"R8"`. Nếu server đã là R8: trả `412 Precondition Failed` hoặc mã **Conflict** theo hợp đồng backend, kèm cách đọc snapshot mới nhất.

**Đây là giao thức minh họa, không phải endpoint Unity hay một dịch vụ cloud có sẵn.** Dấu ETag/`If-Match` là cơ chế HTTP thường dùng; hệ backend hoặc SDK cụ thể có thể dùng field `version`, `generation` hoặc transaction token thay thế. Quan trọng là **kiểm tra và ghi phải atomically ở server**.

### Tạo slot lần đầu

Nếu server xác nhận slot chưa tồn tại, có thể dùng điều kiện tương đương **create-if-absent**, chẳng hạn HTTP `If-None-Match: *`, thay vì gửi lệnh tạo không điều kiện. Nếu hai thiết bị cùng tạo `slot-1`, chỉ một lệnh tạo được chấp nhận; lệnh còn lại phải đọc kết quả và quyết định.

### Vì sao GET rồi PUT thường vẫn chưa đủ?

```text
B GET R7
A GET R7
A PUT vô điều kiện → R8
B PUT vô điều kiện → ghi đè A
```

Kiểm tra revision chỉ trên **client** trước PUT vẫn có cửa sổ race giữa lúc GET và PUT. CAS ở server chặn race đó.

### Timeout sau khi gửi PUT

Nếu request mất kết nối sau khi server commit, client chưa nhận token R8. Retry vô điều kiện có thể tạo commit trùng hoặc phát sinh conflict giả. Hệ thực nên có:

- **Operation ID / idempotency key** được tạo một lần cho một thay đổi và server ghi nhận.
- API kiểm tra trạng thái operation, hoặc đọc lại slot và xác minh revision/nội dung theo hợp đồng.
- Retry có kiểm soát, **không** tăng revision vô hạn vì cùng request bị gửi lại.

## 7. Trạng thái của Sync Coordinator

Một máy trạng thái gọn:

```mermaid
stateDiagram-v2
    [*] --> LocalReady
    LocalReady --> PendingUpload: Gameplay lưu local + dirty
    LocalReady --> CheckingRemote: Sign in / online
    PendingUpload --> CheckingRemote: Có mạng và auth
    CheckingRemote --> Synced: Local clean + remote phù hợp
    CheckingRemote --> Downloading: Local clean + remote khác
    CheckingRemote --> Uploading: Local dirty + same baseline
    CheckingRemote --> Conflict: Local dirty + remote changed
    Downloading --> Synced: Verify + lưu local + cập nhật base
    Uploading --> Synced: CAS accepted + new revision
    Uploading --> Conflict: CAS rejected
    Uploading --> RetryLater: Timeout / 5xx / network
    CheckingRemote --> AuthRequired: 401 / auth invalid
    CheckingRemote --> RetryLater: Timeout / 5xx / network
    RetryLater --> CheckingRemote: Retry with backoff
    Conflict --> Synced: User chooses / safe merge committed
    AuthRequired --> CheckingRemote: Login again
```

**Dữ liệu local không được xóa chỉ vì coordinator vào trạng thái Conflict/RetryLater/AuthRequired.** Những trạng thái này phải để người chơi tiếp tục sử dụng bản local khi luật game cho phép, hoặc hiển thị rõ rằng một số tính năng online tạm bị hạn chế.

### Các trạng thái nên biểu diễn trong UI

| Trạng thái | Thông báo ngắn hợp lý |
| --- | --- |
| Đã đồng bộ | “Tiến trình đã đồng bộ.” |
| Chờ mạng | “Tiến trình đã lưu trên thiết bị; sẽ đồng bộ khi có mạng.” |
| Đang đồng bộ | “Đang đồng bộ tiến trình…” |
| Xung đột | “Có hai phiên bản khác nhau. Hãy chọn cách giữ tiến trình.” |
| Yêu cầu đăng nhập | “Đăng nhập lại để tiếp tục đồng bộ.” |
| Lưu đám mây thất bại | “Bản lưu trên thiết bị còn nguyên. Có thể thử lại.” |

Tránh nói “Đã lưu an toàn trên đám mây” khi chỉ mới ghi file local hoặc request đang chờ.

## 8. Khi conflict xảy ra: giữ bản nào?

Không có một chính sách đúng cho mọi trường dữ liệu. Các lựa chọn:

| Chính sách | Phù hợp khi | Rủi ro |
| --- | --- | --- |
| **Giữ bản thiết bị** | Người chơi xác nhận muốn thay thế cloud bằng nhánh local | Mất tiến trình cloud nếu không sao lưu |
| **Giữ bản đám mây** | Người chơi muốn trở về dữ liệu đã đồng bộ | Bỏ các thay đổi chưa upload trên thiết bị |
| **Lưu thành hai slot** | Backend hỗ trợ nhiều slot và cần bảo vệ hai nhánh | Tăng dung lượng/số slot, UX phức tạp |
| **Gộp tự động có điều kiện** | Những field thực sự độc lập/monotonic, có luật domain | Dễ tạo trạng thái game bất khả thi nếu gộp sai |
| **Hỏi người chơi** | Hai nhánh có lựa chọn truyện/tiến trình không thể gộp | Cần UI rõ ràng và giữ bản dự phòng |
| **Server-authoritative** | Tiền thật, vật phẩm có giao dịch, ranking | Không cho client tự chọn giá trị tùy ý |

### Thiết kế dialog giải quyết conflict

Trình bày:

- Ô lưu, tên nhân vật/slot (nếu có), **checkpoint/level**, thời lượng chơi, trạng thái nhiệm vụ quan trọng.
- Ngày giờ lưu local và server **chỉ để tham khảo**, vì đồng hồ thiết bị có thể sai.
- Tình trạng upload: “Bản trên thiết bị **chưa được đồng bộ**.”
- Các nút mô tả **đích bị thay thế**, ví dụ “Giữ tiến trình trên thiết bị (thay bản cloud)”.
- Một thao tác **Sao lưu cả hai / Giữ bản dự phòng** nếu hạ tầng hỗ trợ.
- Xác nhận thứ hai khi hành động có thể bỏ dữ liệu không thể khôi phục.

**Đừng dùng nhãn mơ hồ** như “Mới nhất”, “Đồng bộ”, “OK” nếu người chơi không biết bản nào sẽ bị thay thế.

### An toàn khi chọn Keep Local

Ngay cả sau khi người chơi chọn “Giữ bản thiết bị”, cloud có thể đã đổi **lần nữa** trong khi dialog đang mở. Lệnh thay thế phải dùng **CAS với revision vừa hiển thị**; nếu CAS thất bại, đọc lại và yêu cầu xử lý tiếp, không tự ghi đè bất chấp trạng thái mới.

### An toàn khi chọn Keep Cloud

Trước khi ghi cloud đè lên local, lưu một **bản sao nhánh local dirty** có thể khôi phục, khi thiết kế/sản phẩm cho phép. Không hủy nhánh local chỉ vì user vừa bấm một lựa chọn có thể bị hiểu nhầm.

## 9. Three-way merge: dùng bản gốc để quyết định

**Three-way merge** cần ba dữ liệu:

- **Base:** snapshot chung đã được xác nhận ở revision R7.
- **Local:** thay đổi từ Base trên thiết bị đang offline.
- **Remote:** thay đổi từ Base trên server (R8).

Ví dụ:

| Trường | Base R7 | Local B | Remote A |
| --- | --- | --- | --- |
| Highest Unlocked Stage | 3 | 3 | **4** |
| Tutorial Completed | false | **true** | false |
| Coins | 100 | 100 | 100 |

Nếu hai trường `Highest Unlocked Stage` và `Tutorial Completed` **độc lập trong luật game**, có thể chọn `(4, true, 100)`: trường nào chỉ đổi ở một phía thì lấy phía đã đổi. Nhưng nếu tutorial flag điều khiển một branch/story condition, phải kiểm tra ràng buộc domain trước khi cho auto-merge.

### Quy tắc cho mỗi field độc lập

```text
local == base và remote == base  → giữ base
local != base và remote == base  → lấy local
local == base và remote != base  → lấy remote
local == remote                  → lấy giá trị chung
local != base và remote != base và local != remote
                               → conflict của trường này
```

Đây là **quy tắc so sánh giá trị**, không phải một giải pháp đầy đủ cho inventory, quest chains hoặc object graphs có quan hệ giữa các field.

### Những trường không được gộp ngây thơ

- **Coins/currency:** lấy max hoặc cộng hai số có thể tạo tiền từ không khí hoặc hoàn tác việc mua vật phẩm. Cần **ledger/giao dịch có idempotency, server validation** hoặc giải quyết nhánh.
- **Inventory:** union danh sách có thể nhân đôi vật phẩm tiêu hao/đã bán. Cần item IDs và lịch sử thay đổi nếu muốn gộp.
- **Quest branch:** nếu A chọn nhánh “Forest”, B chọn “Desert”, không được lấy cả hai nếu game chỉ cho một lựa chọn.
- **Player position + current scene:** lấy position từ B nhưng scene từ A có thể đưa nhân vật vào vị trí không tồn tại.
- **Unlocked level:** `max` chỉ hợp lệ nếu game có tiến trình **đơn điệu**, không có reset/season/nhánh khác.
- **Achievements:** phép OR/union hợp lệ khi thành tựu chỉ có thể được mở, có định danh ổn định và game tin cậy nguồn sự kiện.
- **Purchases/online rewards:** server phải xác minh giao dịch; file offline không phải bằng chứng một giao dịch đã xảy ra.

Cách gộp an toàn hơn với dữ liệu nhiều ràng buộc là **gộp các sự kiện có định danh duy nhất** và xử lý lại bằng luật game/server, thay vì chắp vá hai snapshot tùy ý.

## 10. C# thực hành: mô phỏng hai thiết bị và CAS không cần mạng

Ví dụ dưới đây là một **phòng thí nghiệm cục bộ**, không phải cloud service thật. Nó minh họa cách server kiểm tra revision, cách hai thiết bị nhận dữ liệu giống nhau, và cách request thứ hai bị chặn khi baseline đã cũ. Cả dữ liệu “server” và “client” đều nằm **trong bộ nhớ** của một GameObject để bạn chạy được mà không cần tài khoản hoặc endpoint.

Tạo script `CloudConflictLab.cs`, gắn lên một GameObject trong scene:

```csharp
using System;
using UnityEngine;

public sealed class CloudConflictLab : MonoBehaviour
{
    [Serializable]
    private sealed class SaveData
    {
        public int highestUnlockedStage;
        public int coins;
        public bool tutorialCompleted;
    }

    private sealed class CloudSnapshot
    {
        public string revision;
        public SaveData data;
    }

    private sealed class LocalSlot
    {
        public SaveData data;
        public SaveData baseData;
        public string baseRevision;
        public bool dirty;
    }

    // MOCK ONLY: thay bằng server có giao dịch atomic
    // và auth trong sản phẩm thực tế.
    private sealed class MockCloud
    {
        private int version;
        private SaveData data;

        public CloudSnapshot Read()
        {
            return new CloudSnapshot
            {
                revision = version == 0
                    ? null : "rev-" + version,
                data = Copy(data)
            };
        }

        public bool TryWrite(
            string expectedRevision,
            SaveData candidate,
            out CloudSnapshot latest)
        {
            string actualRevision = version == 0
                ? null : "rev-" + version;

            // CAS: không cho ghi nếu có commit khác.
            if (!string.Equals(
                expectedRevision,
                actualRevision,
                StringComparison.Ordinal))
            {
                latest = Read();
                return false;
            }

            version++;
            data = Copy(candidate);
            latest = Read();
            return true;
        }
    }

    private static SaveData Copy(SaveData source)
    {
        if (source == null) return null;

        return new SaveData
        {
            highestUnlockedStage =
                source.highestUnlockedStage,
            coins = source.coins,
            tutorialCompleted =
                source.tutorialCompleted
        };
    }

    private static LocalSlot FromCloud(
        CloudSnapshot cloud)
    {
        return new LocalSlot
        {
            data = Copy(cloud.data),
            baseData = Copy(cloud.data),
            baseRevision = cloud.revision,
            dirty = false
        };
    }

    private static void MarkCommitted(
        LocalSlot local,
        CloudSnapshot committed)
    {
        local.data = Copy(committed.data);
        local.baseData = Copy(committed.data);
        local.baseRevision = committed.revision;
        local.dirty = false;
    }

    private static bool TryUpload(
        MockCloud cloud,
        LocalSlot local,
        out CloudSnapshot latest)
    {
        if (!local.dirty)
        {
            latest = cloud.Read();
            return true;
        }

        // Trường hợp A và B cùng dựa trên một revision
        // được giải quyết tại lệnh CAS này.
        bool committed = cloud.TryWrite(
            local.baseRevision,
            local.data,
            out latest);

        if (!committed)
            return false; // Giữ local dirty, không mất dữ liệu.

        MarkCommitted(local, latest);
        return true;
    }

    // Chỉ gọi sau khi người chơi xác nhận bỏ nhánh local.
    private static void ChooseKeepCloud(
        LocalSlot local,
        CloudSnapshot selectedCloud)
    {
        MarkCommitted(local, selectedCloud);
    }

    // Chỉ gọi sau xác nhận ghi đè cloud; CAS vẫn chặn race.
    private static bool ChooseKeepDevice(
        MockCloud cloud,
        LocalSlot local,
        CloudSnapshot selectedCloud,
        out CloudSnapshot latest)
    {
        bool committed = cloud.TryWrite(
            selectedCloud.revision, local.data, out latest);

        if (committed)
            MarkCommitted(local, latest);

        return committed;
    }

    private void Start()
    {
        MockCloud server = new MockCloud();

        CloudSnapshot initial;
        bool created = server.TryWrite(
            null,
            new SaveData
            {
                highestUnlockedStage = 3,
                coins = 100,
                tutorialCompleted = false
            },
            out initial);

        if (!created)
            return;

        // Cả hai thiết bị tải cùng bản ban đầu rev-1.
        LocalSlot deviceA = FromCloud(initial);
        LocalSlot deviceB = FromCloud(initial);

        // Thiết bị A qua màn 4 khi đang chơi.
        deviceA.data.highestUnlockedStage = 4;
        deviceA.dirty = true;

        CloudSnapshot resultA;
        bool aUploaded =
            TryUpload(server, deviceA, out resultA);

        Debug.Log(
            "A committed=" + aUploaded +
            "; cloud=" + resultA.revision);

        // Thiết bị B, trên nhánh cũ, hoàn tất tutorial.
        deviceB.data.tutorialCompleted = true;
        deviceB.dirty = true;

        CloudSnapshot resultB;
        bool bUploaded =
            TryUpload(server, deviceB, out resultB);

        Debug.Log(
            "B committed=" + bUploaded +
            "; latest cloud=" + resultB.revision +
            "; local B dirty=" + deviceB.dirty);

        // Mong đợi: B committed=false, B vẫn dirty.
        // KHÔNG tự gọi ChooseKeepCloud/ChooseKeepDevice:
        // sản phẩm thật phải giải quyết conflict có chủ đích.
    }
}
```

### Kết quả cần thấy trong Console

```text
A committed=True; cloud=rev-2
B committed=False; latest cloud=rev-2; local B dirty=True
```

Diễn giải:

1. Server tạo snapshot đầu tiên `rev-1`, hai máy đều biết `baseRevision=rev-1`.
2. A tăng `highestUnlockedStage` lên 4, CAS với `rev-1` thành công → server trả `rev-2`.
3. B vẫn có baseline `rev-1`, nhưng đã bật `tutorialCompleted=true`.
4. B gửi CAS với `rev-1`; server đang `rev-2` → bị từ chối.
5. Dữ liệu B **còn nguyên trong LocalSlot** và `dirty=true`. Đây là kết quả cần thiết trước khi lựa chọn merge hoặc hỏi người chơi.

### Hai hàm Resolve minh họa có ý nghĩa gì?

- `ChooseKeepCloud`: người chơi chấp nhận bỏ nhánh B; local được thay bằng cloud. Trong sản phẩm thực, **backup nhánh B trước**.
- `ChooseKeepDevice`: người chơi xác nhận ghi nhánh B lên server. Lệnh ghi vẫn dùng **revision tại thời điểm chọn**, nên nếu server đã thay đổi tiếp, CAS trả false thay vì ghi đè bất chấp.

**Không chạy tự động hai hàm Resolve chỉ để “hết conflict”.** Ví dụ không có UI xác nhận nên cố ý **để conflict chưa xử lý**. Đây là bằng chứng thiết kế an toàn: phát hiện bất đồng trước, không làm mất dữ liệu để đơn giản hóa code.

### Vì sao ví dụ chưa phải cloud sync production?

- `MockCloud` là object trong RAM, không tồn tại khi đóng game.
- Không có HTTP, identity/auth, retry, idempotency, local disk, tombstone, async cancellation hay schema migration.
- `TryWrite` là một phép kiểm tra và ghi **đồng bộ trong một object** để biểu diễn CAS; trong sản phẩm thật việc đó phải được backend/store bảo đảm **atomic giữa nhiều request concurrent**.
- `SaveData` có ba field độc lập về mặt cú pháp, nhưng trong game thật phải xác minh **ràng buộc gameplay** trước khi auto-merge.
- `ChooseKeepCloud`/`ChooseKeepDevice` giữ ở dạng private utility cho thí nghiệm; UI/service thực cần báo lựa chọn và xác nhận rõ ràng.

## 11. Lưu local an toàn trước khi đồng bộ

Cloud sync **không thay thế** cơ chế lưu cục bộ đúng. Nếu game chết ngay sau checkpoint nhưng trước upload, bản local phải còn nguyên.

### Đường lưu và cấu trúc file

Trong Unity, `Application.persistentDataPath` là điểm bắt đầu thường dùng cho dữ liệu bền vững theo ứng dụng. Một cấu trúc khái niệm:

```text
<persistentDataPath>/
└── saves/
    ├── slot-1.save
    ├── slot-1.backup
    └── slot-1.syncmeta
```

Dữ liệu cần có:

- **Gameplay payload** có `saveFormatVersion` và định danh slot.
- **Local sync metadata** gồm revision đã xác nhận, bản base dùng để merge, dirty, operation đang chờ.
- **Backup** để phục hồi sau crash hoặc trước khi ghi đè một nhánh trong conflict UI.
- **Validation** khi deserialize: version, null fields, giá trị ngoài khoảng, scene ID không hợp lệ, checksum nếu dùng.

### Quy trình ghi cần tránh file hỏng

```text
1. Thu thập snapshot trạng thái gameplay có cấu trúc.
2. Validate, serialize thành dữ liệu tạm.
3. Ghi vào file tạm trong cùng thư mục/volume.
4. Flush dữ liệu phù hợp với nền tảng.
5. Thay thế bản lưu chính bằng thao tác an toàn được
   file system/platform hỗ trợ; giữ backup.
6. Chỉ sau khi local commit thành công mới đánh dấu
   sự kiện gameplay là đã lưu cục bộ.
7. Đánh dấu dirty và lên lịch sync.
```

**Không tuyên bố mọi rename/move file đều atomic trên mọi nền tảng Unity.** `File.Replace`, rename và flush có hỗ trợ/đặc tính khác nhau theo OS, filesystem, sandbox và thiết bị. Phải kiểm thử đường ghi/khôi phục của bản build thực, đặc biệt khi app bị kill giữa chừng.

### Unity serialization cần hiểu

`JsonUtility` hữu ích với những DTO `[Serializable]` có public fields được hỗ trợ, nhưng không biểu diễn mọi kiểu C# như `Dictionary<>` theo cách bạn có thể mong đợi. Không trực tiếp serialize nguyên GameObject, MonoBehaviour graph hoặc reference transient rồi hy vọng sau khi đổi scene/restart có thể phục hồi đầy đủ. Lưu **ID bền vững** của scene/checkpoint/item và dựng lại object theo data model.

Nếu đang đổi schema:

- Giữ `saveFormatVersion`.
- Migrate **bản sao dữ liệu cũ** trước khi áp vào gameplay.
- Đảm bảo rollback/backup nếu migration lỗi.
- Không đồng bộ lên cloud một payload không đọc được hoặc chưa được validate.

## 12. Đồng bộ bất đồng bộ, retry và thời điểm gọi

Một game Unity không nên khóa main thread để chờ HTTP/network disk. Hệ thống nên:

1. Lưu local nhanh khi đến checkpoint hoặc nhận sự kiện quan trọng.
2. Đánh dấu dirty và schedule upload **sau một khoảng debounce** nếu nhiều thay đổi liên tiếp.
3. Khi có network và session auth hợp lệ, đọc snapshot/revision rồi sync.
4. Khi lỗi tạm thời, retry theo **exponential backoff + jitter**.
5. Khi conflict, chuyển sang state riêng; không retry vô hạn cùng revision cũ.
6. Chỉ đụng tới GameObject/UI của Unity trên **main thread** hoặc thông qua cơ chế dispatch phù hợp; xử lý I/O/serialization có thể tách theo hợp đồng API/engine.

### Backoff minh họa

Giả sử khoảng chờ cơ sở 2 giây, hệ số 2, giới hạn 60 giây:

\[
D_n=\min(60,\ 2\times 2^n)\ \text{giây}
\]

Với `n=0,1,2,3`, khoảng chờ cơ sở là **2, 4, 8, 16 giây** trước khi thêm jitter. Jitter giúp nhiều thiết bị không gửi request đồng loạt sau một sự cố server. Khi user vừa kết nối lại mạng, có thể cho phép thử sớm theo policy để UX tốt hơn.

**Không retry như lỗi tạm thời** với 401/403, schema unsupported, conflict (412/409) hoặc dữ liệu hỏng. Chúng cần luồng **đăng nhập, nâng phiên bản hoặc giải quyết conflict**.

### Những lúc hữu ích để đồng bộ

- Sau checkpoint có ý nghĩa, khi local đã lưu xong.
- Khi người chơi vào menu chính hoặc quay lại mạng.
- Khi app trở lại foreground và token/session còn hợp lệ.
- Khi người chơi bấm nút “Đồng bộ ngay”.
- Trước khi chuyển account, đăng xuất hoặc xóa dữ liệu local, nếu UX yêu cầu và mạng sẵn sàng.

`OnApplicationPause` có thể là tín hiệu để **lưu local và yêu cầu sync**, nhưng OS không bảo đảm đủ thời gian để hoàn tất upload khi app vào background. `OnApplicationQuit` cũng không đáng tin làm **cơ chế lưu duy nhất** trên mobile.

### Một request upload bị timeout sau khi server đã ghi

Đây là trường hợp khác với “chắc chắn thất bại”. Cần giữ pending operation ID, thực hiện **read-back/operation-status** trước khi gửi lại, tránh tạo commit lặp. Nếu API backend có idempotency key, dùng **cùng key cho lần retry của cùng thao tác**, không sinh key mới mỗi lần mạng chập chờn.

## 13. Tài khoản, quyền truy cập và bảo mật tiến trình

Cloud save gắn với **người chơi và thiết bị**, nên phải có hợp đồng bảo mật phù hợp.

### Những điều không được đặt niềm tin tuyệt đối vào client

- Client có thể tự sửa file local, JSON, Memory hoặc request HTTP.
- Một request ghi `coins=999999` không tự đáng tin chỉ vì token xác thực hợp lệ.
- `deviceId` không phải bằng chứng quyền sở hữu account; nó có thể đổi hoặc bị giả mạo.
- Hash/checksum dùng để phát hiện file lỗi **không thay** xác thực nguồn/kiểm tra gian lận.
- Mã hóa file local giúp bảo vệ bí mật theo mục đích nhất định, nhưng không làm dữ liệu do client tự gửi trở thành sự thật authoritative.

### Backend cần kiểm tra

- Token/phiên đăng nhập hợp lệ và thời hạn.
- Người dùng có quyền truy cập **slotId thuộc account đã xác thực**.
- Dung lượng và schema của save payload nằm trong giới hạn.
- Revision có CAS và thao tác ghi được thực hiện atomically.
- Rate limits, quota và số lượng save slots.
- Field nhạy cảm như purchase/currency phải qua nghiệp vụ server.
- Chính sách giữ backup, log kiểm toán tối thiểu và xóa dữ liệu theo yêu cầu sản phẩm/quy định áp dụng.

**Không nhúng API secret hoặc khóa backend quản trị vào bản build Unity.** Client là môi trường có thể bị trích xuất. Dùng luồng xác thực phù hợp, TLS và quyền hạn tối thiểu. Với token cần bảo vệ, sử dụng cơ chế secure storage nền tảng khi phù hợp; `PlayerPrefs` không phải kho bí mật.

### Guest-to-account linking

Người chơi có thể chơi offline dưới **guest profile**, rồi đăng nhập account có sẵn cloud save. Đây là **hai nguồn dữ liệu khác nhau**, không được mặc định local guest thắng hoặc cloud account thắng.

Cần hiển thị khả năng:

- Giữ cloud account.
- Giữ tiến trình guest nếu người chơi xác nhận và server cho phép.
- Tạo slot riêng từ guest nếu sản phẩm hỗ trợ.
- Merge nếu domain có luật an toàn.

Tuyệt đối tránh trộn dữ liệu giữa **hai account khác nhau** chỉ vì cùng thiết bị hoặc có tên nhân vật giống nhau.

## 14. Xóa ô lưu, nhiều slot và vòng đời dữ liệu

Một thiết kế “không có dữ liệu trên server → upload local” sẽ bị lỗi khi người chơi **chủ đích xóa slot từ thiết bị khác**.

### Tombstone để không hồi sinh save đã xóa

Thay vì xóa hoàn toàn mọi dấu vết, backend có thể lưu một **tombstone** gắn revision:

```json
{
  "slotId": "slot-1",
  "revision": "R12",
  "deleted": true
}
```

Thiết bị đang offline có baseline R10. Khi online, nó đọc `deleted=true, R12` và phải hỏi/tuân theo policy: giữ xóa, phục hồi nhánh local thành **slot mới**, hoặc yêu cầu xác nhận đặc biệt. **Không** tạo lại `slot-1` bằng snapshot cũ mà người chơi tưởng đã xóa.

### Slot ID và account scope

- `slotId` là định danh ổn định, không dựa trên tên file do người dùng nhập chưa được kiểm tra.
- Quyền truy cập là tổ hợp account + slot, nhưng server xác định account từ authentication.
- Một slot có **revision riêng**; thay slot 2 không nên ép conflict ở slot 1 nếu backend thiết kế theo từng slot.
- Khi đổi account, phải xóa/đóng cache của account cũ theo chính sách quyền riêng tư, tránh hiển thị nhầm tiến trình.
- Nếu cloud provider chỉ cho một blob save, có thể cần một revision cho cả blob; khi đó hai thao tác ở hai slot cũng có thể tranh revision. Đây là quyết định kiến trúc cần biết trước.

### Save thumbnails và metadata

Ảnh preview của slot, thời gian chơi, tên chapter có thể được dùng cho UI conflict. Chúng phải gắn đúng revision với payload tương ứng; nếu thumbnail tải từ R7 nhưng progress từ R8, người chơi có thể chọn nhầm.

## 15. Những lỗi phổ biến và cách khoanh vùng

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Qua màn trên PC, mở điện thoại mất tiến trình | Một máy chưa upload; hoặc điện thoại còn cache cũ | Kiểm tra dirty, revision, account và thời điểm sync |
| B chơi offline, lên mạng thì mất dữ liệu | Ghi đè không có CAS hoặc auto Keep Cloud | Bảo vệ dirty branch, dùng revision và conflict UI |
| Upload bị lặp sau timeout | Không có operation ID/read-back | Idempotency/reconcile request |
| Hai thiết bị upload cách nhau 1 giây vẫn mất dữ liệu | GET rồi PUT vô điều kiện tạo race | CAS atomic trên server |
| “Cloud chưa có save” sau khi mất mạng | Timeout bị diễn giải thành 404 | Phân biệt lỗi mạng, auth, not-found |
| Người chơi xóa slot nhưng bản cũ xuất hiện lại | Client stale upload sau delete | Tombstone có revision |
| Đổi account hiển thị save người khác | Cache không gắn account scope hoặc kiểm tra server yếu | Tách cache theo account và auth |
| Coins nhân đôi sau merge | Dùng max/sum/union không có ledger | Dữ liệu kinh tế server-authoritative |
| Cùng tên slot nhưng progress lẫn nhau | Dùng display name làm ID | Slot ID ổn định và namespace account |
| Game khởi động lại thấy save hỏng | Ghi file trực tiếp, crash giữa write | File tạm, backup, validate/migration |
| Dữ liệu sau update app không đọc được | Đổi schema nhưng thiếu migration | `saveFormatVersion` + migration |
| Đồng bộ gây khựng gameplay | I/O hoặc JSON/HTTP trên main thread | Async I/O, debounce, giảm payload |
| Khi app vào background không upload kịp | Dựa duy nhất vào Quit/Pause callback | Local-first, sync sớm khi foreground |
| Bản “mới hơn” nhưng cũ tiến trình hơn | Tin vào device timestamp | Revision + baseline + policy |
| Giữ local nhưng mất thay đổi cloud mới | Không CAS lại sau khi người chơi chọn | Commit với revision vừa xem, lặp conflict khi cần |
| PlayerPrefs chứa token đăng nhập | Lưu bí mật trong nơi không phù hợp | Secure storage và auth flow chuẩn |
| Test Editor đạt, Android lỗi | Khác filesystem, background policy, mạng/SDK | Test player build và network loss |

**Trình tự điều tra:** account/slot → local snapshot & dirty → baseline revision → response server & status → CAS result → save/migration → UI policy → platform lifecycle. Ghi log **ID phi bí mật** như slot, revision, operation ID và trạng thái; không ghi access token hay toàn bộ dữ liệu cá nhân.

## 16. Ma trận kiểm thử đồng bộ và xung đột

Dùng hai phiên local độc lập hoặc hai thiết bị thật, chung một account test và cùng `slot-1`. Khi chưa có backend, chạy `CloudConflictLab` để xác minh quy tắc CAS; các ca network cần hệ thử nghiệm có server thực sự.

| Mã | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| SV-01 | Tạo save local rồi mất mạng | Local còn nguyên, dirty=true |
| SV-02 | Online, server chưa có slot | Tạo có điều kiện; nhận revision |
| SV-03 | Local clean, server đổi từ R7 → R8 | Download, cập nhật baseline, không tự tạo conflict |
| SV-04 | Local dirty, server vẫn R7 | Upload CAS thành công; nhận R8 |
| SV-05 | A và B cùng base R7, A ghi trước | B bị chặn CAS và giữ bản local dirty |
| SV-06 | B chọn Keep Cloud có xác nhận | B được thay bằng cloud; nhánh cũ có backup nếu policy cho phép |
| SV-07 | B chọn Keep Device với remote revision mới | CAS bảo vệ trước người ghi thứ ba |
| SV-08 | Local/remote đổi các field độc lập | Three-way merge theo luật domain, commit CAS |
| SV-09 | Hai phía sửa coins/quest branch trái nhau | Không tự gộp sai; yêu cầu xử lý domain/người chơi |
| SV-10 | Network timeout sau request đã commit | Read-back/idempotency không tạo commit trùng |
| SV-11 | Server trả 401 | Cần đăng nhập lại; không xóa local |
| SV-12 | Server trả 5xx hoặc không có mạng | Retry backoff + jitter; local giữ nguyên |
| SV-13 | Server xác nhận slot bị xóa | Tombstone không bị stale client hồi sinh âm thầm |
| SV-14 | Guest login vào account đã có save | Không tự ghi đè cả hai nhánh |
| SV-15 | Save local bị hỏng do app kill khi ghi | Có backup/recovery hoặc báo lỗi an toàn |
| SV-16 | App cập nhật schema phiên bản mới | Migration không xóa mất bản gốc |
| SV-17 | Đổi account trên cùng thiết bị | Không lẫn cache/slot giữa hai account |
| SV-18 | Save payload quá lớn/quota vượt mức | Báo lỗi và giữ local; không đánh dấu synced giả |
| SV-19 | Bấm sync liên tiếp 10 lần | Không gửi 10 commit không cần thiết; có idempotency/in-flight guard |
| SV-20 | Player build trên desktop/mobile đích | Local save, network retry, auth và conflict UI hoạt động ổn định |

**Đừng ghi PASS cho các ca server/network chỉ vì ví dụ `MockCloud` chạy được.** Bài mô phỏng chứng minh nguyên tắc revision; kiểm thử tích hợp thật cần backend, auth, filesystem, mạng chập chờn và thiết bị mục tiêu.

## 17. Bài tập tổng hợp và tự đối chiếu

**Bối cảnh:** trò chơi **GAME_UNITY** có ô lưu `slot-1`, một tài khoản test, hai thiết bị A/B. Cả hai tải snapshot R7:

```json
{
  "highestUnlockedStage": 3,
  "tutorialCompleted": false,
  "coins": 100,
  "storyBranch": "none"
}
```

Sau đó hai thiết bị offline:

- **A:** mở màn 4, giữ tutorial=false, coins=100, storyBranch="none".
- **B:** hoàn tất tutorial, giữ màn 3, coins=100, storyBranch="none".
- A online trước và commit thành R8.
- B online sau với `baseRevision=R7` và `dirty=true`.

### Yêu cầu thực hành

1. Vẽ sơ đồ baseline R7, nhánh A và nhánh B, chỉ ra nơi chúng phân kỳ.
2. Giải thích vì sao B phải nhận conflict dù hai thay đổi hiện có vẻ không đụng cùng field.
3. Mô tả một request CAS của B và response khi server đang R8.
4. Với giả định `highestUnlockedStage` và `tutorialCompleted` độc lập, đề xuất payload three-way merge.
5. Nêu tại sao payload merge vẫn phải **CAS với R8** và điều gì xảy ra nếu server đã lên R9 trước khi merge được ghi.
6. Thay dữ kiện: A dùng 20 coins để mua vật phẩm; B offline nhận 30 coins từ nhiệm vụ. Giải thích vì sao không nên chỉ lấy max hoặc cộng coins.
7. Thiết kế dialog gồm các lựa chọn Keep Device, Keep Cloud, giữ hai slot nếu hỗ trợ; viết rõ lựa chọn nào sẽ thay thế dữ liệu nào.
8. Chạy `CloudConflictLab` trong Unity, đối chiếu log A thành công và B bị từ chối.
9. Mở rộng ý tưởng: khi server báo 5xx, giữ `dirty=true` và retry với backoff 2, 4, 8, 16 giây cộng jitter; **không** diễn giải 5xx thành not-found.
10. Giả sử người chơi xóa slot từ thiết bị A khi B offline; đề xuất tombstone và chính sách không tự phục hồi.
11. Thiết kế đường lưu local vào `persistentDataPath` với backup và `saveFormatVersion`; mô tả cách test kill app giữa lúc ghi.
12. Lập kế hoạch chạy các ca SV-01 đến SV-20 trên thiết bị đích; đánh dấu rõ ca không có backend thật là chưa kiểm chứng.

### Đáp án tự đối chiếu

**A. B gửi bản nào làm điều kiện ghi?**

B gửi **expectedRevision=R7**. Server đã là **R8** nên phải từ chối. Client B vẫn giữ dữ liệu local và `dirty=true`.

**B. Nếu người chơi chọn merge an toàn theo giả định hai field độc lập, kết quả là gì?**

`highestUnlockedStage=4` từ A, `tutorialCompleted=true` từ B, `coins=100` và `storyBranch="none"`. Đây là **kết quả điều kiện**, không phải lời khẳng định mọi game cho phép gộp hai field đó.

**C. Merge với dữ liệu R8 có thể upload thẳng không?**

Không. Phải commit có điều kiện với **expectedRevision=R8**. Nếu một thiết bị thứ ba đã đổi server sang R9, CAS lại bị từ chối; cần đọc R9 và tái giải quyết.

**D. Vì sao timestamp không đủ để chọn bản thắng?**

Vì đồng hồ thiết bị và thời điểm online khác thời điểm người chơi thực sự tạo thay đổi. Một bản được upload sau không nhất thiết có tiến trình tốt hơn.

**E. Nếu request upload timeout, có nên gửi ngay một bản ghi đè vô điều kiện?**

Không. Server có thể đã commit trước khi kết nối đứt. Dùng operation ID/idempotency hoặc read-back để xác định kết quả rồi mới quyết định retry.

**F. Nếu xóa slot trên A, B upload bản cũ thì sao?**

Nếu server có **tombstone R9**, B sẽ thấy revision khác baseline và không được tự tạo lại slot theo cách ghi vô điều kiện. Có thể cho phép người chơi khôi phục thành slot mới sau xác nhận.

**G. Đối với coins, vì sao không lấy max(80,130) hoặc cộng hai nhánh?**

Vì 80 có thể phản ánh việc mua hàng hợp lệ, còn 130 là phần thưởng chưa được server xác minh. Max hoặc cộng đều có thể làm sai sổ giao dịch. Dùng ledger/event có ID và quy tắc authoritative phù hợp.

**H. Khi nào không cần triển khai cloud sync?**

Khi sản phẩm không hứa chuyển thiết bị, không có account, dữ liệu ít quan trọng hoặc chi phí/backend/UX xung đột vượt lợi ích. **Local save đúng và có backup** vẫn là yêu cầu riêng.

## 18. Ghi nhớ

- **Cloud sync là một tính năng tùy nhu cầu**, không phải thay thế cho lưu local và backup.
- **Offline-first:** gameplay ghi local trước, đồng bộ khi có mạng; không đánh mất tiến trình chỉ vì request thất bại.
- **Revision/ETag + CAS:** mỗi upload phải dựa trên phiên bản đã biết và được server kiểm tra atomically.
- **Dirty + baseline:** cho biết local có thay đổi chưa upload và có bị một bản cloud mới hơn phân kỳ hay không.
- **Conflict không phải lỗi mạng:** phải bảo vệ cả hai nhánh và giải quyết bằng chính sách có chủ đích.
- **Three-way merge:** cần Base–Local–Remote; chỉ tự gộp những field hợp luật game, không tự gộp currency/inventory/quest branch.
- **Không chọn bản thắng theo đồng hồ thiết bị** hoặc chỉ dựa vào “request nào đến sau”.
- **Idempotency và retry:** timeout có thể xảy ra sau khi server commit; backoff không thay được việc xác nhận kết quả.
- **Account và security:** server kiểm tra quyền sở hữu slot; client không có quyền tự khai tiền tệ/giao dịch có giá trị.
- **Tombstone, schema migration và backup:** ngăn hồi sinh bản bị xóa, sai định dạng và mất dữ liệu sau crash.
- **Kiểm thử thật:** dùng hai thiết bị, mạng chập chờn, đổi account, app bị kill và player build trên nền tảng đích.

Câu hỏi quyết định của một hệ đồng bộ tốt không phải “làm sao upload file nhanh hơn?” mà là **“làm sao bảo vệ mọi thay đổi có ý nghĩa khi hai nguồn dữ liệu cùng phát triển?”** Với local save an toàn, revision có điều kiện và chính sách giải quyết xung đột rõ ràng, **GAME_UNITY** có thể đồng bộ đám mây khi cần mà không đánh đổi tiến trình của người chơi.
