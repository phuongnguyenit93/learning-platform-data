# Tích hợp mua hàng hoặc quảng cáo theo nhu cầu sản phẩm

Trong một game Unity, **mua hàng trong ứng dụng** (*in-app purchase, IAP*) và **quảng cáo** có thể hỗ trợ mô hình kinh doanh, nhưng không phải tính năng mà game nào cũng cần. Một trò chơi trả tiền một lần có thể không cần cả hai; game miễn phí có thể bán vật phẩm trang trí, cho xem quảng cáo tự nguyện để nhận phần thưởng, hoặc kết hợp nhiều hình thức. Quyết định kỹ thuật phải theo trải nghiệm và quy tắc sản phẩm: **ai được đề nghị mua/xem quảng cáo, khi nào giao dịch thực sự thành công, ai có quyền cấp phần thưởng và điều gì xảy ra nếu mất mạng hoặc người chơi đổi thiết bị**.

Bài thuộc chương **Dịch vụ và tích hợp** của module **GAME_UNITY**. Ta sẽ phân loại sản phẩm IAP, xây ranh giới với cửa hàng và backend, xử lý giao dịch bất đồng bộ, xác minh và cấp quyền (*entitlement*) không trùng, tích hợp quảng cáo có thưởng an toàn, cân nhắc quyền riêng tư và kiểm thử trên Player build thiết bị đích. Ví dụ C# dùng `MonoBehaviour`, interface và mô hình callback, không buộc vào một phiên bản SDK: API chi tiết của **Unity IAP/Unity Purchasing**, mạng quảng cáo hoặc mediation thay đổi theo package, platform và thời gian. Khi triển khai thật, đối chiếu tài liệu **đúng bản SDK và chính sách cửa hàng hiện hành**.

## 1. Có nên tích hợp IAP hoặc quảng cáo không?

Bắt đầu từ mô hình game, không bắt đầu từ việc tải SDK vào dự án.

| Nhu cầu sản phẩm | Lựa chọn có thể phù hợp | Cần tránh |
| --- | --- | --- |
| Game trả tiền mua một lần, mọi nội dung đã mở | Không IAP, không quảng cáo | Thêm SDK chỉ để thử khi chưa có giá trị cho người chơi |
| Game miễn phí có trang phục hoặc bản mở rộng | IAP không tiêu hao (non-consumable) | Buộc mua để truy cập chức năng cơ bản đã hứa miễn phí |
| Game có vật phẩm tiêu hao hợp lý | IAP consumable với xác minh và ledger | Cấp vật phẩm mỗi lần callback lặp lại |
| Game có quyền truy cập theo thời gian | Subscription, nếu sản phẩm có nội dung/giá trị định kỳ | Dùng thời điểm hết hạn do client tự khai |
| Game có tùy chọn xem video để nhận quà | Rewarded ads tự nguyện | Ép xem để tiếp tục thao tác bắt buộc; báo có quà khi chưa hoàn thành |
| Game có các khoảng nghỉ tự nhiên | Interstitial nếu phù hợp UX và chính sách | Hiển thị giữa combat, gây mất tập trung hoặc bấm nhầm |
| Game dành cho trẻ em hoặc có nhóm người dùng nhạy cảm | Cân nhắc kỹ mô hình, giới hạn thu thập dữ liệu và loại quảng cáo | Mặc định cho phép cá nhân hóa/quảng cáo không phù hợp mà chưa kiểm tra nghĩa vụ |

**Sản phẩm quyết định điểm dừng:** ví dụ một game giải đố thư giãn có thể chỉ có mua bản đầy đủ; một game co-op có thể bán cosmetic chứ không cần quảng cáo giữa trận. Không đồng nhất “có thể tích hợp” với “phải tích hợp”.

### 1.1. Thiết kế trải nghiệm trước khi nối SDK

Phác thảo hành trình người chơi cho từng lựa chọn:

- **Mua:** mở cửa hàng → lấy thông tin sản phẩm/giá từ storefront → xác nhận mua qua UI cửa hàng → đợi xử lý → nhận entitlement → UI cập nhật.
- **Quảng cáo nhận thưởng:** người chơi tự chọn nhận quà → kiểm tra sẵn sàng → phát quảng cáo → xác nhận sự kiện thưởng hợp lệ → backend/ledger cấp một lần → UI hiển thị số dư mới.
- **Hủy, lỗi, hết hàng quảng cáo:** có đường quay về gameplay và thông báo rõ; không ghi nhận quà hay trừ tiền ảo dựa trên phỏng đoán.
- **Không có mạng/đổi thiết bị:** người chơi vẫn biết quyền đã mua của mình đang được xác minh; tránh màn hình treo không giới hạn.
- **Tiếp cận:** UI có text rõ, điều khiển bằng tay cầm/touch, không đặt nút mua quá gần nút đóng, không yêu cầu nghe âm thanh quảng cáo để hiểu gameplay.

Tránh cơ chế gây nhầm giá, đồng hồ giả tạo áp lực hoặc lựa chọn khiến người chơi bấm mua ngoài ý muốn. Điều này vừa giảm hỗ trợ khách hàng vừa giúp thiết kế công bằng.

## 2. Những loại IAP và entitlement

**Product ID (SKU)** là mã do game và cửa hàng cấu hình đồng nhất, ví dụ `com.studio.skyharbor.cosmetic.blue_hat`. SKU không phải tên hiển thị và không nên được lấy từ một chuỗi UI có thể dịch.

| Loại IAP | Ví dụ | Khi nào cấp quyền? | Phục hồi trên thiết bị khác |
| --- | --- | --- | --- |
| **Consumable** | 100 token, một gói vật phẩm tiêu hao | Sau xác minh và ghi nhận một lần vào ledger | Không tự suy từ restore của storefront; cần hệ thống số dư/giao dịch của game |
| **Non-consumable** | Mở chế độ chơi, bỏ quảng cáo, skin vĩnh viễn | Sau xác minh quyền sở hữu | Cần tái đồng bộ quyền mua theo cơ chế store/backend |
| **Subscription** | Quyền sử dụng tính năng trong thời hạn | Theo trạng thái và thời hạn đã được xác minh | Phải xét renewal, expiration, cancellation/refund/revocation |
| **Gói vật phẩm** | Bundle có nhiều quyền | Theo từng quyền trong catalog, nhưng một giao dịch chỉ xử lý một lần | Cần hợp đồng rõ khi đã có một phần quyền trong bundle |

**Consumable khác non-consumable:** nếu người chơi mua 100 token rồi tiêu hết, việc “restore purchases” từ cửa hàng **không có nghĩa được cấp lại 100 token**. Hệ thống game phải lưu số dư và giao dịch đã cấp. Với subscription, quyền sở hữu thay đổi theo thời gian, nên không lưu một cờ `isPremium = true` vĩnh viễn trên máy và coi nó là sự thật.

### 2.1. Product catalog có một nguồn cấu hình

Đặt catalog trong mã/asset có version và ánh xạ rõ:

```text
Internal product key: cosmetic.blue_hat
Store product ID:
  Android: com.studio.skyharbor.cosmetic.blue_hat
  iOS:     com.studio.skyharbor.cosmetic.blue_hat
Kind: NonConsumable
Entitlement: cosmetic.blue_hat
Visibility: Shop / Cosmetics
Reward on verified transaction: unlock one cosmetic
```

Hai store có thể dùng mã SKU khác nhau nếu chính sách dự án chọn như vậy; adapter chịu trách nhiệm ánh xạ. **Không lấy mô tả sản phẩm từ client làm căn cứ cấp vật phẩm**; backend cần product mapping do server kiểm soát. Khi giá thay đổi theo quốc gia/chương trình khuyến mãi, UI thường phải sử dụng **giá/đơn vị tiền đã được storefront trả về**, không hiển thị giá hard-code bằng USD hoặc đoán từ locale Unity.

Ví dụ sai: UI hiển thị “2,99 USD” nhưng màn xác nhận của store cho thấy một loại tiền khác. Người chơi có thể hiểu đây là hai khoản thanh toán khác nhau. Nếu metadata giá không sẵn sàng, nên ẩn/vô hiệu hóa nút mua và báo tải thất bại hoặc đang kết nối, thay vì tự dựng giá chưa được xác nhận.

## 3. Kiến trúc Unity: tách gameplay, cửa hàng và hệ thống cấp quyền

Đừng để `PlayerInventory` gọi trực tiếp hàm purchase của SDK hoặc xử lý raw receipt trong `OnClick`. Tách các trách nhiệm:

```text
Scene / UI / Player input
       │ yêu cầu mua SKU đã khai báo
       ▼
PurchaseController / ShopPresenter (Unity main thread)
       │
       ▼
IStorePurchasePort ──► Unity IAP / storefront SDK
       │                  │
       │            Pending purchase / proof / order handle
       ◄──────────────────┘
       │
       ▼
IEntitlementService / backend có thẩm quyền
       ├─ Kiểm tra receipt / signed transaction với store
       ├─ Kiểm tra SKU, user, session, trạng thái/refund
       ├─ Dedupe transaction, ghi ledger và entitlement bền vững
       └─ Trả Granted / AlreadyGranted / RetryLater / Rejected
       │
       ▼
Store adapter confirm/ack transaction theo API store
       │
       ▼
Gameplay/UI đọc entitlement hoặc balance mới từ backend
```

**Quy tắc trọng tâm:** “SDK báo mua thành công” và “game đã cấp quyền bền vững” là **hai sự kiện khác nhau**. Một giao dịch có thể đang chờ xác minh hoặc backend mất kết nối. Nếu cấp tiền ảo chỉ vì thấy một callback trước khi ghi ledger, rồi callback ấy đến lại sau crash, số dư có thể tăng hai lần.

### 3.1. Vòng đời giao dịch

```text
NotInitialized
   │ init store, load catalog/metadata
   ▼
Ready ──► UserPressedBuy ──► StoreProcessing
                                 ├─ UserCanceled ──► Ready
                                 ├─ Failed ────────► Error/Retry
                                 └─ PendingProof
                                         │
                                Verify + durable grant
                                         ├─ TemporaryFailure ─► KeepPending
                                         ├─ Rejected ─────────► ResolveError
                                         ├─ AlreadyGranted ───┐
                                         └─ Granted ──────────┤
                                                              ▼
                                                 Confirm/Acknowledge store
                                                              │
                                                       Refresh entitlement
                                                              ▼
                                                            Ready
```

Tên và số bước có thể khác giữa Google Play Billing, Apple StoreKit và từng Unity IAP package. Có store phát callback mua đang pending theo nghĩa **chưa được thanh toán**, khác với giao dịch **đã mua nhưng chờ game xử lý**. **Không cấp quyền cho giao dịch chỉ mới ở trạng thái chờ thanh toán**. Adapter phải đưa tới luồng xác minh chỉ khi bằng chứng giao dịch theo API store đủ điều kiện.

**Chỉ confirm/acknowledge ở thời điểm đúng theo SDK/store.** Trong nhiều mô hình deferred/pending purchase, game cần xác minh/cấp quyền bền vững trước khi xác nhận đã xử lý; nhưng deadline, hành vi consume/ack và thông tin trả về khác nhau theo cửa hàng. Không viết một `ConfirmPendingPurchase` giả định áp dụng nguyên vẹn cho mọi SDK.

### 3.2. Đơn vị idempotency và giao dịch lặp lại

Backend lưu một **ledger** có ràng buộc duy nhất cho transaction/renewal identifier **theo định nghĩa của cửa hàng**; thường kèm store, product, user, event kind và trạng thái xử lý. Một purchase callback có thể đến nhiều lần do retry, restore hoặc app restart.

Quy tắc cấp consumable:

```text
BEGIN TRANSACTION
  Kiểm tra proof với store
  Kiểm tra giao dịch đã xử lý?
    Có -> trả AlreadyGranted (không cộng tiền lại)
    Không ->
      tạo ledger record duy nhất
      cộng đúng 100 token vào ví của đúng account
      commit cả hai thay đổi theo chiến lược atomic của backend
END
```

Với subscription, **mỗi kỳ gia hạn** có thể có định danh riêng hoặc chuỗi liên quan; không dùng một `originalTransactionId` duy nhất để chặn nhầm mọi gia hạn hợp lệ. Cũng không tự tin rằng `productId` là khóa dedupe: người chơi có thể mua cùng một consumable nhiều lần, tạo nhiều giao dịch khác nhau.

**Không sử dụng PlayerPrefs làm ledger thanh toán có thẩm quyền.** Người chơi có thể xóa/sửa dữ liệu local, gỡ cài đặt hoặc đổi thiết bị. `PlayerPrefs` có thể lưu tùy chọn UI như “ẩn cửa hàng”, nhưng không thay thế nguồn xác minh quyền mua.

## 4. Ví dụ C#: adapter cho IAP và điều phối trạng thái

Mẫu sau dùng các interface để phần gameplay không phụ thuộc phiên bản Unity IAP cụ thể. **Đây là lớp điều phối**, không phải bộ tích hợp store hoàn chỉnh: bạn còn phải viết adapter nối API thật, backend verify/grant và xử lý callback theo main thread.

### 4.1. Contract cho sự kiện giao dịch và kết quả cấp quyền

Tạo `PurchaseContracts.cs` trong runtime assembly:

```csharp
using System;

public enum EntitlementDecision
{
    Granted,
    AlreadyGranted,
    RetryLater,
    Rejected
}

public sealed class PurchaseProof
{
    public string StoreName;
    public string ProductId;
    public string TransactionKey;

    // Bằng chứng gốc do SDK trả về, ví dụ receipt/token.
    // Không ghi nội dung này vào Debug.Log/analytics.
    public string ProofPayload;
}

public interface IStorePurchasePort
{
    // Adapter đảm bảo event tới Unity main thread.
    event Action<PurchaseProof> PurchaseReady;

    void StartPurchase(string storeProductId);

    // Adapter ánh xạ sang completion/ack/consume theo store.
    void ConfirmProcessedPurchase(PurchaseProof proof);
}

public interface IEntitlementService
{
    // Server kiểm proof, xử lý trùng và commit entitlement.
    // Callback kết quả phải được dispatch về Unity main thread.
    void VerifyAndGrant(
        PurchaseProof proof,
        Action<EntitlementDecision> onCompleted);
}
```

`PurchaseProof.TransactionKey` chỉ là **khóa quy ước của adapter cho một sự kiện mua cụ thể**, không phải tên field chung của tất cả SDK. Backend phải đọc **signed payload từ store** và xác minh giao dịch, SKU, account, trạng thái trước khi tin bất kỳ trường nào do client gửi. Bản production cần hợp đồng có kiểu và trạng thái cho subscription, refund, store environment, product ownership và trường hợp một store không cung cấp trực tiếp ID ở callback.

### 4.2. Bộ điều phối, chống xử lý đồng thời trên client

Tạo `PurchaseController.cs`. Bootstrap của game tiêm IStorePurchasePort và IEntitlementService đã được khởi tạo vào `Configure`; UI gọi `Buy` khi nhấn nút.

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class PurchaseController : MonoBehaviour
{
    private IStorePurchasePort store;
    private IEntitlementService entitlements;

    // Chỉ chống callback chạy đồng thời trong process này.
    // Chống cấp thưởng trùng thật sự nằm trên backend.
    private readonly HashSet<string> inFlight =
        new HashSet<string>();

    public event Action EntitlementsMayHaveChanged;

    public void Configure(
        IStorePurchasePort storePort,
        IEntitlementService entitlementService)
    {
        Detach();
        store = storePort;
        entitlements = entitlementService;

        if (store != null)
            store.PurchaseReady += OnPurchaseReady;
    }

    // SKU phải lấy từ catalog nội bộ, không từ text do user nhập.
    public void Buy(string storeProductId)
    {
        if (store == null || entitlements == null)
        {
            Debug.LogWarning("Cửa hàng chưa sẵn sàng.", this);
            return;
        }

        if (string.IsNullOrEmpty(storeProductId))
            return;

        store.StartPurchase(storeProductId);
    }

    private void OnPurchaseReady(PurchaseProof proof)
    {
        if (proof == null ||
            string.IsNullOrEmpty(proof.StoreName) ||
            string.IsNullOrEmpty(proof.TransactionKey) ||
            string.IsNullOrEmpty(proof.ProductId) ||
            entitlements == null || store == null)
            return;

        string key =
            proof.StoreName + ":" + proof.TransactionKey;

        if (!inFlight.Add(key))
            return; // Callback đang được xử lý.

        IStorePurchasePort initiatingStore = store;
        IEntitlementService verifyingService = entitlements;

        verifyingService.VerifyAndGrant(proof, decision =>
        {
            if (this == null)
                return; // Component đã bị Destroy.

            inFlight.Remove(key);

            // Không dùng adapter mới để confirm giao dịch cũ
            // sau khi chuyển account/session hoặc reconfigure.
            if (!ReferenceEquals(store, initiatingStore) ||
                !ReferenceEquals(entitlements, verifyingService))
                return;

            if (decision == EntitlementDecision.Granted ||
                decision == EntitlementDecision.AlreadyGranted)
            {
                initiatingStore.ConfirmProcessedPurchase(proof);
                EntitlementsMayHaveChanged?.Invoke();
            }
            else if (decision == EntitlementDecision.RetryLater)
            {
                // Giữ pending để retry; KHÔNG cấp quyền/confirm.
                Debug.LogWarning(
                    "Giao dịch đang chờ xác minh. Sẽ thử lại.", this);
            }
            else
            {
                // Bằng chứng không hợp lệ hoặc không được cấp quyền.
                // Chính sách xử lý cuối cùng tùy store/backend.
                Debug.LogWarning(
                    "Giao dịch chưa được chấp nhận.", this);
            }
        });
    }

    private void Detach()
    {
        if (store != null)
            store.PurchaseReady -= OnPurchaseReady;

        inFlight.Clear();
    }

    private void OnDestroy()
    {
        Detach();
        store = null;
        entitlements = null;
    }
}
```

**Điểm cần hiểu:**

- `PurchaseController` **không hề cộng 100 token hoặc mở vật phẩm trong callback**. Nó yêu cầu backend commit entitlement; UI sau đó tải lại số dư/quyền từ nguồn tin cậy. Event `EntitlementsMayHaveChanged` chỉ báo nên refresh, không phải bằng chứng giao dịch mới đã cấp bao nhiêu token.
- `inFlight` ngăn **xử lý song song trong một instance**, không bảo vệ sau khi kill app, đổi thiết bị hoặc retry. Backend vẫn phải idempotent.
- `ConfirmProcessedPurchase` là abstraction: với SDK thật, bạn phải giữ đúng **đối tượng purchase/order handle** hoặc mã giao dịch mà API confirmation yêu cầu, không giả định chỉ chuỗi ID là đủ.
- Nếu callback backend tới thread nền, phải **dispatch về Unity main thread** trước khi gọi `Debug.Log`, Unity objects hoặc store API chỉ hỗ trợ main thread.
- Nếu mất mạng hoặc app tắt trong lúc xác minh, giao dịch có thể được SDK/store **phát lại** sau khi mở ứng dụng. Adapter phải truy hồi những giao dịch chưa xử lý theo API thật và thử verify lại.
- Khi đổi account hoặc session, không đem request đang pending của account A áp sang B; backend gắn purchase với account/ownership theo chính sách an toàn, tránh double-grant khi store account khác game account.
- Nếu SDK/store yêu cầu kết thúc một trạng thái bị từ chối vĩnh viễn, cần quy trình xử lý rejected/refund theo tài liệu thay vì để request lặp mãi. Ví dụ giữ trạng thái lỗi vì **không thể giả định mọi store được phép xác nhận giao dịch thất bại**.
- Ở production, thêm timeout, UI trạng thái pending, retry có backoff, quyền hủy thông báo và telemetry không chứa raw proof. Bộ điều phối nên có lifetime rõ, chẳng hạn game-level service không bị hủy cùng ShopPanel.

**Chú ý khởi tạo:** khi game được mở lại, bước init store phải tải lại catalog và **synchronize những purchase cần xử lý**, cả khi UI shop chưa được mở. Một non-consumable đã sở hữu nên hiển thị entitlement ngay khi backend đã đồng bộ xong, không buộc mua lại.

### 4.3. Luồng restore và subscription

**Restore** không phải thao tác `Buy` lần nữa. Theo nền tảng, người chơi có thể cần một lệnh khôi phục hoặc SDK có thể tự truy vấn quyền sở hữu; phải dùng đường workflow chính thức của store. Dù nhận lại cùng receipt, backend phải xử lý **AlreadyGranted** để không cộng lại consumable.

Với **subscription**:

1. Backend xác minh trạng thái hoạt động/hết hạn, chu kỳ gia hạn, hủy, hoàn tiền và thu hồi.
2. Các thông báo store→backend nếu được cung cấp giúp đồng bộ thay đổi khi client đang offline; cũng cần cơ chế đối soát.
3. Client đọc entitlement có thời hạn/quy tắc offline rõ, không chỉ một bool lưu mãi.
4. Trên màn quản lý, cung cấp thông tin quyền lợi và hướng dẫn quản lý/hủy subscription theo UI và chính sách nền tảng.
5. Khi server không xác minh được tạm thời, quyết định grace period theo chính sách sản phẩm thay vì tự động gia hạn vô hạn.

**Cảnh báo kiểm thử:** refund/chargeback có thể tới sau khi sản phẩm đã được cấp. Hệ thống phải có chính sách entitlement và đối soát; **không phải lúc nào cũng có thể đảo ngược một consumable đã tiêu**. Đây là quyết định sản phẩm/back-end và hỗ trợ khách hàng, không thể sửa hoàn toàn bằng một callback Unity.

## 5. Quảng cáo: phân biệt rewarded, interstitial và banner

Quảng cáo có những vòng đời khác nhau. Không ghép logic nhận quà với callback “quảng cáo đã đóng”.

| Định dạng | Đặc điểm | Cách sử dụng ít gây gián đoạn |
| --- | --- | --- |
| **Rewarded video** | Người chơi tự chọn xem để nhận phần thưởng đã nêu rõ | Cho chọn tại màn kết quả hoặc góc cửa hàng; có đường bỏ qua |
| **Interstitial** | Quảng cáo toàn màn hình, không nhất thiết có thưởng | Chỉ ở khoảng nghỉ tự nhiên, có frequency cap, không giữa màn đánh boss |
| **Banner** | Hiển thị liên tục ở một phần màn hình | Không che nút/joystick/HUD/safe area; kiểm tra bố cục |
| **Rewarded interstitial** (nếu SDK có) | Biến thể có đặc tính và chính sách riêng | Không mặc định nó tương đương rewarded tự nguyện; đọc quy tắc SDK |

Đối với gameplay cần phản xạ, quảng cáo bật bất ngờ có thể gây người chơi mất lượt hoặc bấm nhầm. Không đặt nút đóng, xác nhận mua hoặc nhận quà theo cách khó phân biệt. Nếu game có gói “No Ads”, phải định nghĩa rõ **loại quảng cáo nào được loại bỏ**; ví dụ rewarded tự chọn có còn khả dụng hay không phải thể hiện minh bạch trên UI.

### 5.1. Vòng đời quảng cáo có thưởng

```text
Idle ─► Load ad ─► Ready
                    │ người chơi chọn xem
                    ▼
                  Showing
                   ├─ Failed/Closed without reward -> No grant
                   └─ SDK reward callback/proof
                              │
                 Server-side verification (nếu hỗ trợ)
                 + idempotent reward ledger
                              │
                     Verified / AlreadyApplied
                              │
                     Refresh wallet/UI
```

**Sự kiện `OnAdClosed` không có nghĩa người chơi đã hoàn thành quảng cáo.** SDK có thể báo đóng khi xem nửa chừng, quảng cáo lỗi, ứng dụng bị đưa xuống nền hoặc game bị kill. Hãy sử dụng **reward-earned/completion callback đúng theo SDK**, xác minh với server-side verification (SSV) nếu nền tảng cung cấp và yêu cầu mức tin cậy cao.

Một callback ở client vẫn là **dữ liệu đến từ thiết bị người chơi**. Nếu giá trị reward ảnh hưởng kinh tế online, nên cho backend xác minh reward token/impression ID bằng cơ chế đáng tin, sau đó cấp một lần. Nếu SDK chỉ có client callback, phải nêu giới hạn chống gian lận; không tuyên bố đã xác minh server-side nếu backend chỉ tin một chuỗi ID do client gửi.

### 5.2. Adapter và luồng thưởng minh họa

Tạo `RewardedAdContracts.cs`:

```csharp
using System;

public sealed class RewardSignal
{
    public string PlacementId;
    public string ImpressionId;

    // Token/thông tin callback do adapter nhận từ SDK.
    // Backend còn phải xác minh theo cơ chế hỗ trợ.
    public string VerificationPayload;
}

public interface IRewardedAdPort
{
    bool IsReady(string placementId);
    event Action<RewardSignal> RewardSignaled;

    void Show(string placementId);
}

public interface IRewardLedger
{
    void VerifyAndGrant(
        RewardSignal signal,
        Action<EntitlementDecision> onCompleted);
}
```

Tạo `RewardedAdController.cs`:

```csharp
using System;
using System.Collections.Generic;
using UnityEngine;

public sealed class RewardedAdController : MonoBehaviour
{
    private IRewardedAdPort ads;
    private IRewardLedger rewards;

    private readonly HashSet<string> pending =
        new HashSet<string>();

    public event Action RewardBalanceMayHaveChanged;

    public void Configure(
        IRewardedAdPort adPort, IRewardLedger rewardLedger)
    {
        if (ads != null)
            ads.RewardSignaled -= OnRewardSignaled;

        pending.Clear();
        ads = adPort;
        rewards = rewardLedger;

        if (ads != null)
            ads.RewardSignaled += OnRewardSignaled;
    }

    // Ví dụ: nút "Xem quảng cáo để nhận 20 token".
    public bool TryShow(string placementId)
    {
        if (ads == null || rewards == null ||
            string.IsNullOrEmpty(placementId) ||
            !ads.IsReady(placementId))
            return false;

        ads.Show(placementId);
        return true;
    }

    private void OnRewardSignaled(RewardSignal signal)
    {
        if (signal == null ||
            string.IsNullOrEmpty(signal.PlacementId) ||
            string.IsNullOrEmpty(signal.ImpressionId) ||
            rewards == null)
            return;

        string key =
            signal.PlacementId + ":" + signal.ImpressionId;

        if (!pending.Add(key))
            return;

        IRewardLedger service = rewards;

        service.VerifyAndGrant(signal, decision =>
        {
            if (this == null)
                return;

            pending.Remove(key);

            if (!ReferenceEquals(rewards, service))
                return;

            if (decision == EntitlementDecision.Granted ||
                decision == EntitlementDecision.AlreadyGranted)
            {
                RewardBalanceMayHaveChanged?.Invoke();
            }
            // RetryLater cần persistent retry/resync ở tầng service;
            // Rejected thì không cấp thưởng.
        });
    }

    private void OnDestroy()
    {
        if (ads != null)
            ads.RewardSignaled -= OnRewardSignaled;

        pending.Clear();
    }
}
```

**Đừng lấy mã này làm bằng chứng chống gian lận hoàn chỉnh**: adapter còn cần xử lý ad loaded/failed/closed, consent status, impression ownership, main-thread dispatch và **chứng cứ xác minh server-side** nếu SDK hỗ trợ. `pending` chỉ ngăn callback trùng đang xử lý trong cùng process; ledger backend mới bảo đảm **một impression được thưởng tối đa một lần** qua nhiều lần retry/đổi thiết bị.

Cũng cần ràng buộc **placement và mức thưởng** trên server, ví dụ `daily_bonus_video → 20 tokens`. Không chấp nhận `rewardAmount = 999999` do client tự gửi. Nếu quảng cáo được xem trong chế độ offline, sản phẩm phải có policy rõ về xác minh sau khi kết nối lại; tránh hiển thị “đã cộng 20 token” như trạng thái cuối khi backend vẫn đang chờ.

### 5.3. Những tình huống ad lifecycle phải có lời giải

- Không tải được quảng cáo (*no fill*), mất mạng, SDK chưa khởi tạo: **không khóa menu/gameplay**, hiển thị khả năng thử lại.
- Người chơi bấm Xem hai lần rất nhanh: khóa trạng thái `Showing` cho mỗi lượt để không mở hai quảng cáo chồng nhau.
- Ứng dụng pause/resume hoặc bị kill trong lúc phát: xác nhận completion thực; không cho thưởng chỉ vì `OnApplicationPause(false)`.
- Banner/interstitial làm thay đổi âm lượng hoặc audio focus: khôi phục mixer/AudioListener theo policy và kiểm tra khi quay lại trò chơi.
- Ads SDK điều khiển màn hình riêng: xử lý orientation, safe area, controller input focus và overlay UI.
- Khi kết thúc trận multiplayer, không mở interstitial làm client không gửi heartbeat hoặc bỏ lỡ thông báo quan trọng nếu chưa có phương án tạm dừng/giữ kết nối.
- Callback đến sau scene unload: không tham chiếu `ShopPanel`/`GameObject` đã Destroy; service quản lý nghiệp vụ phải có lifetime cao hơn view.

## 6. Quyền riêng tư, người dùng nhỏ tuổi và chính sách cửa hàng

Bất kỳ SDK mua hàng/quảng cáo nào cũng có thể tác động tới **dữ liệu cá nhân, quy định nền tảng và cách phát hành**. Đừng giả định “SDK lo toàn bộ phần pháp lý”.

Trước khi bật quảng cáo trong bản phát hành, phải xác nhận theo **quốc gia, tuổi người dùng, store và SDK**: yêu cầu xin lựa chọn/đồng ý cho các mục đích xử lý dữ liệu phù hợp; quảng cáo cá nhân hóa hay không cá nhân hóa; giới hạn đối với người chưa thành niên; chính sách nội dung quảng cáo; quyền thu hồi lựa chọn; khai báo dữ liệu trong thông tin ứng dụng. Các quy định và UI của consent SDK thay đổi theo thời gian; **đối chiếu tài liệu chính thức hiện hành và hướng dẫn tuân thủ của sản phẩm**.

Một thứ tự khởi tạo có chủ đích:

```text
App bootstrap
  ├─ Xác định chính sách region/age/privacy cần áp dụng
  ├─ Thu thập/cập nhật lựa chọn người dùng khi cần
  ├─ Cấu hình privacy flags cho ad SDK/mediation
  ├─ Khởi tạo/tải quảng cáo theo những lựa chọn hợp lệ
  └─ Chỉ hiển thị placement được phép khi sẵn sàng
```

Tùy SDK và pháp luật áp dụng, một số thao tác khởi tạo có thể thực hiện trước consent trong điều kiện giới hạn; **không tự suy quy tắc chung**. Cấu hình rõ loại dữ liệu/SDK nào được khởi tạo khi chưa có lựa chọn, đồng thời tôn trọng các tín hiệu nền tảng.

**Không** ghi raw receipt, purchase token, advertising ID, thông tin account, payment payload hoặc giá trị nhạy cảm vào `Debug.Log`, analytics event hay báo cáo QA công khai. Những token này có thể dùng để liên kết giao dịch/account và không cần xuất hiện trong Console của người chơi.

### 6.1. Trải nghiệm tiếp cận và chính sách thiết kế

- Nút mua/xem quảng cáo cần text rõ và điều khiển được bằng touch, mouse, keyboard và controller.
- Hiển thị giá và loại sản phẩm theo thông tin chính xác của storefront; có nút thoát và trạng thái chờ rõ.
- Không dùng màu hoặc âm thanh **làm cách duy nhất** để phân biệt thanh toán thành công/thất bại; hỗ trợ phụ đề/label.
- Tránh kích hoạt interstitial vào lúc người chơi đang phản xạ hoặc khi dùng assistive technology.
- Với người không thể xem video, cân nhắc phương án nhận tài nguyên qua gameplay nếu giá trị quà là yếu tố cần thiết cho tiến trình.
- Nếu game có yếu tố cạnh tranh, kiểm tra tính cân bằng và tác động của việc bán lợi thế gameplay; đây là quyết định game design, không phải câu hỏi đơn thuần về SDK.

## 7. Kết nối với scene, prefab, save và hiệu năng

### 7.1. Vòng đời dịch vụ phải khác UI

`ShopPanel`, `RewardButton` hoặc prefab menu có thể bị hủy mỗi lần đổi scene. Giao dịch thanh toán vẫn phải được xử lý dù UI đóng, scene unload hay người chơi đang ở `BossArena`. Kiến trúc gợi ý:

```text
GameServices / bootstrap (lifetime toàn session)
  ├─ Store adapter / purchase coordinator
  ├─ Ads adapter / rewarded coordinator
  ├─ Account + entitlement cache (không phải authority)
  └─ Backend client / retry + telemetry
                   │
          gửi state/event đã kiểm chứng
                   ▼
ShopPanel / HUD / RewardPopup (lifetime của scene)
```

View chỉ **subscribe khi OnEnable** và **unsubscribe khi OnDisable**, có refresh lúc mở lại. Không dùng callback SDK trực tiếp giữ reference tới một `TMP_Text`, `Button` hoặc `Animator` đã Destroy. Nếu một service dùng `DontDestroyOnLoad`, cần chống tạo hai instance khi người chơi quay về menu hoặc reload scene.

### 7.2. Cache và save game

- **Local save** có thể ghi một bản snapshot entitlement để UI hiển thị “đang xác minh” hoặc dùng cơ chế offline được phép; không biến cache thành nguồn quyết định quyền mua vĩnh viễn.
- **Backend authoritative** nên quản lý số dư consumable, entitlement, transaction ledger và trạng thái account theo chính sách sản phẩm.
- **Quyền mua non-consumable** phải được khôi phục trên thiết bị mới theo store/account đúng chính sách; đừng coi `PlayerPrefs.SetInt("premium", 1)` là cách restore.
- **Đồng bộ inventory multiplayer:** game server chỉ chấp nhận vật phẩm đã được entitlement backend công nhận; client không được tự gửi “tôi đã mua”.
- **Giải quyết xung đột account:** mua khi chưa đăng nhập, đổi game account và dùng Family Sharing (nếu nền tảng có) cần policy rõ ai được hưởng quyền.

### 7.3. Đo overhead trên thiết bị đích

Monetization SDK là một phần của Player, có thể làm tăng app size, initialization time, RAM, CPU, GC và thời gian tải scene; video quảng cáo có thể gây frame spike khi trả quyền điều khiển về game.

Dùng Unity Profiler (CPU Usage, Memory, Rendering/GC khi phù hợp) và công cụ platform, so **cùng scene/thiết bị**:

| Điểm đo | Trước tích hợp | Sau tích hợp |
| --- | --- | --- |
| Thời gian khởi động tới Main Menu | Baseline | Có tăng do init SDK không? |
| Memory sau warm-up | Baseline | Ads cache/video/assets có giữ quá lâu không? |
| CPU/GC khi idle ở menu | Baseline | Có callback/polling bất thường không? |
| p50/p95 frame trong combat | Baseline | Có khác khi SDK đã init nhưng không hiển thị ads? |
| Sau đóng rewarded ad | Không áp dụng | Audio, input focus, frame pacing, pause state đã khôi phục? |
| Sau mua/khôi phục quyền | Không áp dụng | UI, inventory, scene lifecycle và network state đúng? |

Không so “khi đang phát quảng cáo fullscreen” với “game đang render combat” để kết luận GPU combat bị chậm; đó là hai workload khác nhau. Đo thêm **vòng trở về gameplay** và callback sau background/resume, vì lỗi focus/pause có thể nghiêm trọng hơn vài MB bộ nhớ.

## 8. Kế hoạch kiểm thử sandbox và regression

**Không dùng giao dịch thật trong test tự động** nếu store cung cấp sandbox/test accounts/test products. Không dùng ad unit phát hành để tạo lượt hiển thị giả trong môi trường QA; sử dụng **test mode/ad units chính thức** và quy trình được SDK cho phép.

### 8.1. Ma trận ca kiểm thử bắt buộc

| Ca test | Kịch bản | Kết quả cần đạt |
| --- | --- | --- |
| Store init thất bại | Offline hoặc store service unavailable | UI không treo; có retry/giải thích |
| Catalog/giá | Store trả metadata theo khu vực khác nhau | Giá và đơn vị tiền đúng từ store |
| Mua consumable | Một giao dịch hợp lệ | Ledger ghi một lần, cộng đúng số dư, confirm đúng lúc |
| Callback lặp | Cùng transaction tới 2–3 lần | Không cộng quà nhiều lần |
| Mất mạng sau mua | Store xử lý nhưng backend chưa grant | Giữ pending, retry khi có mạng, không confirm sớm |
| Kill app trước confirm | Mở lại app và store replay/query giao dịch | Verify/grant/confirm hoàn tất an toàn |
| Người dùng hủy | Đóng UI mua trước khi hoàn tất | Không cấp quyền, không coi là lỗi nghiêm trọng |
| Mua non-consumable lần nữa | Quyền đã có | UI báo owned; không cấp thêm |
| Restore trên thiết bị khác | Cùng account hợp lệ | Entitlement khôi phục, không phát lại consumable |
| Subscription hết hạn/refund | Backend/store báo đổi trạng thái | UI và quyền truy cập cập nhật theo policy |
| Quảng cáo no fill | Chưa có rewarded video | Nút chờ/tắt đúng, gameplay tiếp tục |
| Người chơi đóng ads sớm | Không có reward-earned hợp lệ | Không thưởng |
| Reward callback trùng | Cùng impression ID nhiều lần | Backend cấp tối đa một quà |
| Verification thất bại | Fake/expired/invalid proof | Không thưởng, hiển thị lỗi phù hợp |
| App background / scene unload | Đang mở store/ads hoặc chờ server | Không crash, không callback vào UI đã bị hủy |
| Consent/age restrictions | Những lựa chọn và nhóm người dùng trong phạm vi hỗ trợ | SDK/placements theo cấu hình đã được pháp lý phê duyệt |
| Gamepad/accessibility | Mua/quảng cáo bằng tay cầm, tắt audio | Nút nhận focus, hướng dẫn rõ, đóng được |
| Device matrix | Android/iOS/desktop nếu hỗ trợ | Build, restore, sandbox và hiệu năng đúng nền tảng |

**Phải thử trên Player build thật.** Unity Editor có thể mô phỏng purchase/ads bằng mock adapter để test trạng thái UI nhưng **không chứng minh** billing API, app signing, store account, sandbox receipts, native plugins hay callbacks của nền tảng hoạt động trên thiết bị.

### 8.2. Test unit cho quy tắc không cấp trùng

Có thể test **logic idempotency** bằng một fake backend/ledger trong test assembly. Ví dụ một mô hình tinh gọn, **chỉ dùng trong test logic**, không dùng làm ledger thanh toán production:

```csharp
using System.Collections.Generic;
using NUnit.Framework;

public sealed class RewardLedgerModelTests
{
    [Test]
    public void SameImpression_OnlyGrantsOnce()
    {
        var seen = new HashSet<string>();
        int wallet = 0;

        void Process(string impression)
        {
            if (seen.Add(impression))
                wallet += 20;
        }

        Process("impression-001");
        Process("impression-001"); // Callback lặp.
        Process("impression-002");

        Assert.AreEqual(40, wallet);
        Assert.AreEqual(2, seen.Count);
    }

    [Test]
    public void SamePurchaseCallback_DoesNotDuplicateConsumable()
    {
        var processed = new HashSet<string>();
        int tokens = 0;

        void Grant(string transaction)
        {
            if (processed.Add(transaction))
                tokens += 100;
        }

        Grant("storeA:tx-101");
        Grant("storeA:tx-101");
        Grant("storeA:tx-102");

        Assert.AreEqual(200, tokens);
    }
}
```

Unit test này **không xác minh receipt**, không có transaction database và không chống gian lận từ client; nó chỉ chứng minh luật dedupe trong bộ nhớ. Integration test cần kiểm backend **unique constraint/atomic update**, store verification, crash/restart/retry và việc entitlement được cấp đúng account. Với rewarded ads, test cả **server-side verification callback** (nếu SDK hỗ trợ), nhận trùng/sai thứ tự và session/placement không hợp lệ.

### 8.3. Tối thiểu phải đo và log những trạng thái nào?

Có thể tạo event analytics có giới hạn dữ liệu:

- `shop_opened`, `purchase_started`, `purchase_canceled`, `purchase_failed`, `entitlement_granted`, `purchase_pending_verification`.
- `rewarded_ad_requested`, `ad_ready`, `ad_show_failed`, `ad_reward_verified`.
- Thông số kỹ thuật: product/placement ID thuộc catalog, platform, build version, nhóm lỗi **không kèm proof/token**.
- Không tự coi SDK báo “ad shown” là một reward, hoặc “purchase click” là doanh thu đã hoàn thành.
- Kiểm tra khác biệt giữa callback count và **unique verified transaction/impression count** để không phóng đại số quà hoặc doanh số.

Dùng những event này để tìm **nút thắt trải nghiệm** (nút mua bấm nhưng store không mở, ad không fill, retry quá nhiều) chứ không chỉ theo dõi conversion. Không log tên, email, raw purchase token, advertising identifiers hoặc dữ liệu nhạy cảm trái chính sách.

## 9. Bài thực hành: thiết kế hệ thống Shop và Rewarded Video

### 9.1. Dữ kiện

Game Unity 3D `SkyHarbor` phát hành trên Android và iOS. Game miễn phí, có một shop nhỏ và một nút quảng cáo tự nguyện trên màn kết quả nhiệm vụ. Đội chọn:

- SKU `cosmetic.blue_hat`: **non-consumable**, mở skin mũ xanh một lần.
- SKU `currency.100_tokens`: **consumable**, mỗi giao dịch đã xác minh cộng 100 token.
- Placement `mission_bonus_video`: **rewarded ad**, mỗi lượt hợp lệ thêm 20 token.
- Trạng thái token/skin do backend quản lý; client hiển thị balance theo snapshot backend.
- Video không phải điều kiện bắt buộc để chơi tiếp. Nút thưởng chỉ hiện khi SDK đã sẵn sàng và policy privacy cho phép placement.

**Bộ số liệu giả định A – IAP:** SDK trả về **60 callbacks** cho **55 giao dịch unique**; có đúng **5 callback trùng**. Trong 55 giao dịch unique: **48 đã được server xác minh và commit**, **3 đang chờ retry vì lỗi mạng**, **4 bị từ chối vì proof không hợp lệ**. Giả định cả 48 giao dịch hợp lệ đều mua `currency.100_tokens` và thuộc cùng một account, chưa có chi tiêu token trong khoảng này.

**Bộ số liệu giả định B – rewarded ads:** Có **300 lần yêu cầu tải quảng cáo**, **240 lần fill**, người chơi bắt đầu xem **220 lần** và có **176 impression hoàn thành hợp lệ ở tầng callback ứng dụng**. SDK phát **185 callback thưởng** cho 176 impression ấy do **9 callback lặp**. Backend xác minh **172 impression unique** và bác **4 impression unique**; mỗi lần hợp lệ thưởng 20 token. Giả định dữ liệu A và B là **hai bài tính riêng**, không cộng số dư giữa chúng.

**Yêu cầu:**

1. Giải thích vì sao `cosmetic.blue_hat` phải restore/đồng bộ entitlement, còn `currency.100_tokens` không được cấp lại chỉ vì restore một purchase đã xử lý.
2. Tính số token hợp lệ được cộng trong bộ A, số callback trùng, số giao dịch vẫn pending và số bị từ chối.
3. Với bộ B, tính **fill rate**, **tỷ lệ hoàn thành trong số lượt bắt đầu**, số callback thưởng dư do trùng và số token thật sự được server cấp.
4. Nếu người chơi đóng quảng cáo trước khi hoàn thành, callback `AdClosed` có thể cho thưởng không? Nếu SDK phát 2 callbacks cho cùng impression ID, xử lý thế nào?
5. Mô tả thứ tự xử lý mua hàng khi **backend mất mạng sau khi store đã báo giao dịch đủ điều kiện xử lý**, và cách khôi phục sau app restart.
6. Nêu chính sách tối thiểu về consent/privacy, quảng cáo không bắt buộc, giới hạn interstitial và UI dễ tiếp cận.
7. Thiết kế ít nhất tám ca test sandbox/Player, bao gồm duplicate, pending, restore, refund, no fill, background/scene unload và đo CPU/Memory.
8. Phân tích vì sao không nên đặt toàn bộ purchase/ad callback trong `ShopPanel.OnEnable` nếu panel bị hủy khi chuyển scene.

### 9.2. Tự đối chiếu

**Câu 1.** Mũ xanh là **quyền sở hữu lâu dài**: backend/store có thể khôi phục quyền sau cài lại app/đổi thiết bị theo account và chính sách. Consumable là giao dịch cấp một lần; store callback/restore trùng được backend trả **AlreadyGranted**, không cộng thêm 100 token lần nữa.

**Câu 2.** `48 × 100 = 4.800 token` cho 48 giao dịch đã xác minh và commit. Có `60 - 55 = 5` callback trùng, **3** unique giao dịch chờ mạng và **4** unique bị từ chối; không cộng phần đang pending hoặc bị từ chối.

**Câu 3.** Fill rate `240 / 300 × 100% = 80%`. Tỷ lệ hoàn thành trên lượt bắt đầu `176 / 220 × 100% = 80%`. Callback dư do lặp là `185 - 176 = 9`. Backend cấp `172 × 20 = 3.440 token`, không phải 176 × 20 hay 185 × 20. Bốn impression unique bị bác không được thưởng.

**Câu 4.** `AdClosed` chỉ báo UI quảng cáo đã đóng, **không phải bằng chứng đã kiếm được thưởng**. Chỉ xử lý reward-earned signal hợp lệ và backend verification nếu áp dụng; cùng impression ID chỉ cấp **một lần** theo ledger.

**Câu 5.** Giữ giao dịch **pending verification**, không cấp vật phẩm/không confirm sớm, thông báo trạng thái đang xử lý; sau khi có mạng hoặc app restart, adapter truy hồi giao dịch hợp lệ chưa xử lý, backend verify + commit idempotent rồi mới confirm theo store policy. Nếu đã commit trước crash, callback lặp cho kết quả AlreadyGranted.

**Câu 6.** Xem xét consent/cài đặt privacy theo vùng/tuổi, dùng SDK và cờ privacy đúng hướng dẫn hiện hành, không phát quảng cáo trái điều kiện; rewarded là tùy chọn, interstitial chỉ ở khoảng nghỉ với cap và không che gameplay/UX. Giá IAP đúng từ store, nút có thể đóng/hủy, trạng thái mua/nhận quà có thông báo rõ và không dùng âm thanh duy nhất.

**Câu 7.** Ví dụ: (a) store init/no network; (b) local price đúng; (c) consumable callback lặp không nhân token; (d) pending sau crash/relaunch được retry; (e) restore non-consumable không mua lại; (f) subscription/refund/revocation nếu game dùng; (g) rewarded đóng sớm không thưởng; (h) no fill và retry; (i) SSV duplicate/impression không hợp lệ; (j) app background và scene unload không giữ `ShopPanel` cũ; (k) test Android/iOS store sandbox và ad test mode; (l) đo memory/GC/frame after ad.

**Câu 8.** `ShopPanel` có lifetime của scene; SDK hoặc backend có thể callback sau khi panel đã Destroy. Cần một service/controller sống qua scene, có chính sách subscribe/unsubscribe và account scope rõ; view chỉ đọc state/hiển thị, không làm nguồn xác minh/ledger.

### 9.3. Tiêu chí hoàn thành

- Chọn mô hình **IAP, rewarded ads hoặc không tích hợp** theo nhu cầu sản phẩm và trải nghiệm người chơi.
- Phân biệt consumable, non-consumable và subscription; hiểu restore, refund và entitlement.
- Tách **UI/MonoBehaviour → store/ads adapter → backend validation/ledger → gameplay entitlement**.
- Xử lý purchase callback, pending transaction, retry/confirmation, duplicate và app restart theo trạng thái có kiểm soát.
- Không trao thưởng quảng cáo chỉ vì ad closed; chống duplicate impression và dùng SSV khi có/được yêu cầu.
- Đặt privacy/consent, quản lý tuổi, accessibility và tần suất quảng cáo vào thiết kế.
- Kiểm thử bằng sandbox store, test ad units và Player build trên thiết bị đích, kết hợp Profiler để đánh giá overhead.

**Kết quả cần đạt:** người học đánh giá được khi nào game Unity cần mua hàng hoặc quảng cáo, biết tổ chức integration với SDK và backend theo quyền sở hữu rõ ràng, bảo vệ giao dịch và quà tặng khỏi cấp trùng, xử lý mất mạng/khôi phục phiên và lifecycle scene, đồng thời đảm bảo trải nghiệm phù hợp quyền riêng tư và kiểm chứng toàn bộ luồng trên thiết bị phát hành.
