# Đối chiếu attribution cài đặt và tái tương tác theo cửa sổ ghi nhận, dữ liệu tổng hợp và giới hạn quan sát từng nền tảng

> **Chương:** Đo tăng trưởng di động  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử, phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; cân nhắc giải pháp đa nền tảng theo phạm vi ứng dụng.  
> **Chủ đề:** Đọc và đối chiếu bằng chứng nguồn cài đặt (*install attribution*) và nguồn đưa người đã có ứng dụng quay lại (*re-engagement attribution*), với **cửa sổ thời gian**, **dữ liệu tổng hợp**, **quy tắc phân bổ tín dụng**, **độ trễ postback** và **giới hạn riêng tư của Android/iOS**.  
> **Mốc đối chiếu tài liệu:** 15/12/2026. Ví dụ, ngân sách, event IDs, thiết bị và chiến dịch được tạo ra để học; không phải dữ liệu người dùng, Google Ads hay Apple Ads thực tế.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt *ad impression*, click, install begin, completed install, first open, redownload, reinstall, re-engagement, key event và retained user; không dùng chúng thay thế nhau.
2. Xác định touchpoint eligible bằng **event time**, cửa sổ click/view, loại conversion và mốc bắt đầu/kết thúc, không dựa vào giờ data warehouse nhận report.
3. Thiết kế chính sách **click ưu tiên view; last eligible touch trong mỗi loại** cho bài tập, đồng thời hiểu đó **không phải thuật toán mặc định chung của Apple/Google/MMP**.
4. Giải thích GA4 first-open lookback mặc định 30 ngày, các key events khác mặc định 90 ngày theo cấu hình hiện hành; phân biệt lookback với conversion/post-install windows của đối tác ads.
5. Hiểu Android Google Play **Install Referrer API** trả về referral data, click/install timestamps và giới hạn 90 ngày, không chứng minh mỗi referrer là một chuyển đổi trả phí hợp lệ.
6. Sử dụng Android App Links/deep link đo *engaged open*, không nhầm app mở từ notification hoặc direct open với click quảng cáo.
7. Phân biệt iOS **AdAttributionKit**, SKAdNetwork, Apple Ads AdServices, App Tracking Transparency và dữ liệu do ứng dụng sở hữu.
8. Giải thích Apple AdAttributionKit click→install 30 ngày, view→install 24 giờ, **re-engagement chỉ sau click**, iOS 18+ hỗ trợ mở Universal Link có ngữ cảnh; không giả tất cả lần mở app là re-engagement ads.
9. Nắm AdAttributionKit postback conversion windows **0–2, 3–7, 8–35 ngày** từ lần app mở đầu, random delivery delays và crowd-anonymity tiers.
10. Tách **số postback** khỏi **số install**, deduplicate theo chữ ký/postback ID và không suy user-level identity từ dữ liệu có chủ đích bị tổng hợp.
11. Không coi `did-win=false` là một install khác, không tự cộng second/third postbacks vào first-postback installs và không coi *data tier 0* là organic.
12. Thiết kế bảng dữ liệu đo gồm `source`, `platform`, `event_time`, `ingest_time`, `conversion_type`, `touch_type`, `policy_version`, `eligibility_reason`, `consent_scope`, độ hạt/kênh, thay vì bảng *one user = one attributed source* duy nhất.
13. Tôn trọng ATT: không thay IDFA bị từ chối bằng fingerprint, hashed email hay thiết bị đồ thị để nối cross-app tracking trái policy.
14. Kiểm nội dung referral query, UTM, install source, ATT/consent, giới hạn chống gian lận và bảo vệ dữ liệu nhạy cảm.
15. Đối chiếu **App Store/Play installs**, GA4 first_open, backend registrations, MMP attributions, postback aggregates và app-native telemetry mà không yêu cầu tổng các nguồn phải bằng nhau.
16. Thiết kế dashboard với cohort/timezone, reporting cutoff, maturity window, data freshness, missing/redacted buckets, confidence/coverage và rule revision.
17. Thực hiện **tình huống tính toán cụ thể** trên 12 bản ghi Android install, 8 bản ghi re-engagement riêng và 79 iOS postback transmissions; tính đúng tỷ lệ, CPI và ngưỡng eligibility.
18. Viết các bài kiểm thử dạng bảng, mã Kotlin/Swift/SQL/pseudocode, quy trình khắc phục lệch số liệu, checklist quyền riêng tư và giới hạn suy luận nhân quả.

## 1. Câu hỏi xuất phát: “Chiến dịch nào khiến người dùng cài rồi quay lại?”

Giả sử ứng dụng **Phiếu hiện trường** muốn biết liệu chiến dịch Search, Social hay Video giúp tăng số nhân viên thử công cụ và quay lại làm việc sau vài ngày. Cùng ngày, marketing nhận:
- Google Play Console báo **15 lượt cài** trong một báo cáo Store.
- App analytics nhận **12 event first_open** trên một tập Android trong cùng phân đoạn báo cáo giả định.
- Android Play Install Referrer trả về **những referral signals** trên một phần lượt cài.
- Apple AdAttributionKit nhận **nhiều postbacks** cho một số conversion, nhưng nhiều trường campaign bị ẩn.
- Backend nhận đăng nhập hoặc phiếu được lưu, một số khi thiết bị offline nên chuyển lên server chậm.
- Một nhóm người đã cài app từ trước quay lại qua quảng cáo; đó là **re-engagement**, không phải lượt cài mới.

Nếu cộng mọi số trên thành “downloads” rồi chia cho ngân sách, CPI sẽ bị sai. Nếu coi mỗi postback Apple là một user duy nhất, số người mua/quay lại có thể bị thổi phồng. Nhiệm vụ của attribution reconciliation là trả lời **đại lượng nào được đo, nguồn nào quan sát được gì và vì sao các số không bằng nhau**.

## 2. Sự kiện cốt lõi và từ điển kỹ thuật

| Thuật ngữ | Nghĩa thực hành | Không đồng nhất với |
|---|---|---|
| *Impression* | Quảng cáo được hiển thị theo quy tắc đo của nguồn | Người thực sự nhìn, click hay cài |
| *Click/tap* | Tương tác quảng cáo có timestamp và campaign context | Install |
| *View-through candidate* | Impression hợp lệ để xem xét credit trong thời hạn | Bằng chứng click |
| *Install begin* | Play Store bắt đầu quá trình cài | App đã chạy, first_open |
| *Install complete* | Store/OS báo hoàn tất cài | Tài khoản mới |
| *First open* | SDK quan sát app chạy lần đầu theo ngữ nghĩa SDK | Store installation count tuyệt đối |
| *Redownload* | Tải lại theo cách nền tảng định nghĩa | Người hoàn toàn mới |
| *Reinstall* | Gỡ/cài lại trên device | New paid acquisition chắc chắn |
| *Re-engagement* | Người đã có app tương tác trở lại sau một touchpoint phù hợp | Acquisition install |
| *Deep-link open* | App mở nội dung do link định tuyến | Mặc nhiên paid re-engagement |
| *Key event* | Hành vi có giá trị như đăng ký, tạo phiếu, mua hàng | Install/postback count |
| *Attribution credit* | Tín dụng gán conversion cho touchpoint theo policy | Chứng minh quan hệ nhân quả |
| *Organic/unattributed* | Thuật ngữ do nguồn/report định nghĩa; có thể khác nhau | Tất cả bản ghi thiếu data là organic |

**Lần mở do notification, Home Screen, App Link và ad tap có thể cùng kích hoạt `applicationDidBecomeActive`/`onResume`**, nhưng chỉ một số đường có đủ bằng chứng và đáp ứng policy để ghi nhận **paid re-engagement**.

## 3. Tách hai câu hỏi: acquisition và re-engagement

**Install acquisition:** một interaction trước cài đặt có đủ tư cách nhận credit cho conversion thuộc nhóm cài app? Bước thường gồm impression/click → App Store/Google Play → install → first launch/postback. Đặt rõ đang đo **store install** hay **SDK first_open** vì timestamp khác nhau.

**Re-engagement:** người vốn đã có app nhấp quảng cáo/được định tuyến đến app và thực hiện hành vi quay lại? Không tự tạo một installation row mới; cần định nghĩa *engaged open* và cửa sổ chấp nhận tương ứng.

Trường hợp uninstall rồi reinstall:
- Store và SDK có thể quan sát *reinstall/redownload/first_open* khác nhau.
- Backend account vẫn có thể là người dùng cũ.
- Apple postback `redownload` không thể tự chuyển thành “new users”.
- Play Install Referrer có thể cập nhật khi reinstall, không đủ suy người chưa từng cài.
- Khi dự báo tăng trưởng, cần chia **new-to-app** theo chứng cứ được phép, **reinstall**, **reactivation** và **unclassified**; không cưỡng ép map mọi event vào new acquisition.

## 4. Attribution có nhiều loại cửa sổ, không chỉ “30 ngày”

| Cửa sổ | Mốc bắt đầu → mốc kết thúc | Chức năng |
|---|---|---|
| **Click-through lookback** | Click xảy ra trước conversion, hiệu thời gian trong giới hạn | Cho click đủ tư cách nhận credit |
| **View-through lookback** | Impression xảy ra trước conversion, hiệu trong giới hạn | Cho view đủ tư cách khi policy hỗ trợ |
| **Re-engagement lookback** | Touchpoint → app reopened/qualified action | Tín dụng tái tương tác |
| **Post-install key-event window** | Install/first_open → purchase/activation | Liên kết hành vi sau cài |
| **Postback conversion-value window** | Lần app mở đầu → các mốc update conversion value | Apple có thể thu dữ liệu hành vi với độ hạt bảo vệ |
| **Postback delivery delay** | Kết thúc/lock window → thời điểm Apple gửi | Trễ nhận dữ liệu, không phải lookback click |
| **Data ingestion lateness** | Event time → data warehouse ingest | Cần watermark/backfill |
| **Reporting maturity/freeze** | Attribution cutoff → lúc snapshot coi tạm đủ | Tránh so ngày mới với ngày đã đủ postback |

**Một conversion có thể thỏa click lookback 7 ngày nhưng postback tới sau 4 ngày nữa.** Gửi chậm không làm click mất tư cách nếu policy dùng đúng **event time**; analytics nên gắn `as_of` và điều kiện backfill.

## 5. Mô hình sự kiện với event time, ingest time và chính sách

~~~mermaid
flowchart TD
    A["Ad impression / click, timestamp + consent"] --> B{"Loại conversion?"}
    B -->|"Install / first open"| C["Acquisition lookback policy"]
    B -->|"Existing app open"| D["Re-engagement lookback policy"]
    C --> E{"Touchpoint eligible theo event time?"}
    D --> E
    E -->|"Có"| F["Chọn credit theo policy/source priority"]
    E -->|"Không/thiếu"| G["UNATTRIBUTED / NOT_OBSERVABLE"]
    F --> H["Lưu attribution rule version + conversion ID"]
    G --> H
    H --> I["Aggregate theo platform và observed grain"]
    I --> J["Reconcile Store / GA4 / MMP / Apple postbacks"]
    J --> K["Dashboard với cutoff, lag, coverage và caveats"]
~~~

Một hệ thống tốt có **tách input facts và derived credits** để có thể tính lại theo policy version mà không chỉnh sửa nguồn thô. Không ghi đè `click_event_time` bằng `ingested_at`, và không thay `UNATTRIBUTED` thành `ORGANIC` chỉ vì marketing cần các hàng tổng cộng 100%.

## 6. Cửa sổ và quy tắc credit cho một hệ thống tự xây

Ví dụ nội bộ, **không phải mặc định Apple/Google**:

~~~yaml
policy_id: "field-reconcile-v1"
install:
  click_lookback: "7d"
  view_lookback: "24h"
  priority: "click_then_view"
  click_selection: "last_eligible_click"
  view_selection: "last_eligible_view"
reengagement:
  click_lookback: "3d"
  view_lookback: "24h"
  priority: "click_then_view"
boundary: "0 <= conversion_time - touch_time <= window"
event_time_zone: "UTC normalized"
late_arrivals:
  preserve_event_time: true
  report_as_of: "required"
privacy:
  identity_join: "only permitted first-party scope"
  suppressed_fields: "remain unknown, never inferred"
~~~

**Đây là rule engine đào tạo cho Android app-owned observed touches**. Không dùng nó để tự tuyên Apple AdAttributionKit cho re-engagement **view-through**: Apple hiện chỉ xử lý re-engagement từ **click**, không từ view-through. Khi làm báo cáo Apple, dùng Apple-signed postbacks và semantics của framework, không “chạy lại” mô hình Android trên từng người iOS.

## 7. Quy tắc đủ cửa sổ phải rõ biên và đồng hồ

Với event tại `t_c` và touchpoint `t_t`, một rule đơn giản:

\[
\text{eligible} = (t_c \ge t_t)\ \land\
(0 \le t_c-t_t \le W)
\]

Trong fixture v1, **biên đúng W vẫn tính**, `W + 1 giây` bị loại. Các hệ thống thật có thể định nghĩa khác vì nguồn timestamp độ phân giải giây/millis, cửa sổ theo giờ UTC hoặc rounded date; phải lấy quy tắc của provider khi áp dụng.

- Xử lý `t_c < t_t` là `FUTURE_TOUCH`, không sửa giờ để hợp lệ.
- Chuyển mọi timestamps sang **UTC instant** trước khi tính; hiển thị Asia/Ho_Chi_Minh chỉ cho người đọc.
- Từ 23:50 đến 00:10 hôm sau là **20 phút**, không phải “1 ngày”.
- Cần phân biệt event time do device ghi (có thể bị sửa đồng hồ) với timestamp server xác thực; loại outlier và ghi uncertainty.
- Không dùng mốc `installBeginTimestampSeconds` làm first_open; nếu policy cần first_open thì lấy event đúng loại.

## 8. Dedupe: một conversion có thể xuất hiện ở nhiều report

Nguyên tắc dedup phải theo nguồn:
- Android first-party event: stable event ID/opId theo phạm vi analytics được phép, loại duplicate retries trước khi đếm.
- Google Play Install Referrer: một lần đọc cho **một install context** và lưu outcome; API không phải event stream mỗi lần app mở.
- Server lead/purchase: dedup theo **business transaction ID** với authz và privacy.
- iOS AdAttributionKit: xác minh **JWS** và dedup **các bản giao lại của cùng postback**, dùng định danh postback được ký/nguồn, phân biệt postback 1/2/3 theo windows.
- Apple **nonwinning** postbacks không phải một install khác; mô hình credit không gán chúng như winning.
- Các second/third postbacks chứa thêm conversion data nhưng không được coi thành những lượt cài mới.

**Không ghép Apple postbacks xuyên cửa sổ thành hồ sơ thiết bị** bằng IP/timing/device fingerprint. Privacy-preserving mechanism cố ý hạn chế độ hạt và liên kết.

## 9. Android: Google Play Install Referrer quan sát được gì?

[Android Developers — Google Play Install Referrer](https://developer.android.com/google/play/installreferrer) cung cấp các trường:
- `installReferrer` (nội dung referral string/URL parameters tùy chiến dịch).
- `referrerClickTimestampSeconds` và các biến thể server-side click time.
- `installBeginTimestampSeconds` và server-side install time.
- `installVersion` hoặc version tại lần cài ban đầu (theo API).
- Thông tin tương tác Google Play Instant trong khoảng gần đây khi có.

Đọc qua `InstallReferrerClient`, gọi `startConnection(...)` và khi response `OK` lấy `ReferrerDetails`; đóng bằng `endConnection()` để tránh giữ service. Google nhấn mạnh dữ liệu referrer **có trong 90 ngày, không thay đổi trừ khi reinstall**, nên không gọi lặp mỗi lần resume và không lưu mã chiến dịch vô thời hạn nếu privacy policy không cho phép.

**Giới hạn quan trọng:**
- Cần thiết bị có **Google Play Store** tương thích và app đúng phạm vi. Không giả API có trên MDM/no-Play/Amazon Store.
- `referrer` là chứng cứ routing/referral context; một chuỗi `utm_medium=cpc` không tự chứng minh giao dịch ads được billing, impression hợp lệ hay conversion incremental.
- `installBegin` khác complete install và `first_open`.
- Chênh lệch timestamp server/client, reinstall, clock skew và links bị thay có thể gây mismatch.
- Không tin UTM query có chứa PII là dữ liệu an toàn; parse theo allowlist và normalize.

## 10. Kotlin: đọc Install Referrer đúng một lần, xử lý lỗi và đóng kết nối

Ví dụ rút gọn dùng **Play Install Referrer Library 2.2** theo tài liệu Google tại thời điểm soạn:

~~~kotlin
// build.gradle.kts:
// implementation("com.android.installreferrer:installreferrer:2.2")

import android.content.Context
import com.android.installreferrer.api.InstallReferrerClient
import com.android.installreferrer.api.InstallReferrerStateListener

data class PlayReferralEvidence(
    val referrer: String,
    val clickSeconds: Long,
    val installBeginSeconds: Long
)

fun fetchPlayReferralOnce(
    context: Context,
    onResult: (Result<PlayReferralEvidence>) -> Unit
) {
    val client = InstallReferrerClient
        .newBuilder(context.applicationContext)
        .build()

    client.startConnection(object : InstallReferrerStateListener {
        override fun onInstallReferrerSetupFinished(responseCode: Int) {
            try {
                when (responseCode) {
                    InstallReferrerClient.InstallReferrerResponse.OK -> {
                        val r = client.installReferrer
                        onResult(
                            Result.success(
                                PlayReferralEvidence(
                                    r.installReferrer,
                                    r.referrerClickTimestampSeconds,
                                    r.installBeginTimestampSeconds
                                )
                            )
                        )
                    }
                    else -> onResult(
                        Result.failure(
                            IllegalStateException("Referrer code=$responseCode")
                        )
                    )
                }
            } catch (e: Exception) {
                onResult(Result.failure(e))
            } finally {
                client.endConnection()
            }
        }

        override fun onInstallReferrerServiceDisconnected() {
            // Tùy thiết kế, retry có giới hạn trong một orchestrator
            // riêng và bảo vệ callback chỉ hoàn tất một lần.
        }
    })
}
~~~

**Mã minh họa**, chưa chạy Android/Gradle. Sản phẩm thật phải bảo vệ `onResult` đúng-một-lần, xử lý disconnected/lifecycle/process death, retry có hạn, `RemoteException`, flag “đã thu thập lần đầu” bền vững theo policy, timeout/cancel và event destination an toàn. Không gửi raw referrer đầy PII vào log. Không coi callback `OK` là kết luận campaign attribution sau khi chưa kiểm các cửa sổ và nguồn chiến dịch.

## 11. Play attribution và `first_open` trong Google Analytics khác nhau

GA4/Firebase đo `first_open` theo SDK và app instance semantics. Google Play Console đo install theo Store định nghĩa riêng; Install Referrer đo referral của một package install context.

Có thể xảy ra:
- Store cài thành công nhưng user chưa mở app → có install Store, **chưa có first_open**.
- App đã chạy nhưng SDK chưa có consent/telemetry/network, event tới trễ.
- Reinstall trên cùng thiết bị dẫn tới behavior khác tùy SDK/data reset.
- Android app sideload/MDM không có Play referrer.
- Campaign có UTM nhưng click nằm ngoài lookback → first_open có thể **unattributed theo rule**.
- Google Ads, GA4 và MMP áp mô hình, window và traffic scopes khác nhau; không bắt buộc cho cùng credit.

Vì vậy khi báo cáo, **cột quan sát** nên mang tên `Play reported installations`, `SDK first_open events`, `Referrer usable events`, `Model eligible paid installs`, không đặt chung `Install Count`.

## 12. Google Analytics 4: lookback của key event không là TTL referrer

Theo [Google Analytics Help — Change key event lookback window](https://support.google.com/analytics/answer/16291704), tại thời điểm đối chiếu:
- **Acquisition** key events `first_open`/`first_visit`: lookback mặc định **30 ngày**, có thể đổi sang **7 ngày**.
- Những key events khác: mặc định **90 ngày**, có thể chọn **30 hoặc 60 ngày**.
- **Engaged-view key event** có mặc định riêng **3 ngày**.
- Lookback window được áp cho attribution models/conversion types theo property settings và có ảnh hưởng tới session attribution.

Những con số này **không** thay:
- Play Install Referrer **availability 90 ngày** kể từ install (API data lifetime).
- Apple AdAttributionKit click/view eligibility và postback delivery.
- Google Ads App campaign conversion windows riêng theo conversion action.
- Cửa sổ custom fixture 7 ngày click, 24 giờ view hoặc 3 ngày re-engagement.
- Thời gian user active/retention D1/D7/D30 sau cài.

Thay GA4 lookback **làm thay đổi phạm vi attribution credit** và khả năng so báo cáo các thời kỳ; phải lưu property configuration effective date và snapshot policy trong warehouse.

## 13. Google Ads: cửa sổ từng loại chuyển đổi, không ghép mặc định

[Google Ads Help — About conversion windows](https://support.google.com/google-ads/answer/3123169/) phân biệt:
- Click-through: thông thường **30 ngày mặc định** nếu không tùy chỉnh, có thể khác theo conversion source/action.
- Engaged-view: thường **3 ngày** nếu không đổi.
- View-through: thường **1 ngày**, tùy cài đặt và product.
- App campaigns/engagement có **quy tắc và giới hạn riêng** cần xem tại [App conversion windows](https://support.google.com/google-ads/answer/9829854).
- Khi thay window, chiến dịch có thể ghi credit cho conversion mới khác trước; phải đối chiếu cùng model, action, event-date/click-date và time zone.

Một báo cáo Google Ads có conversion credit theo click date trong khi app analytics dùng conversion event date; trước khi so, cần chuyển sang một **date basis thống nhất**. Không lấy số click Google Ads rồi ghép ngẫu nhiên với iOS SKAN postback khi không có join key được phép.

## 14. Android re-engagement: App Links, session và định danh nguồn

Khi app đã cài, một quảng cáo có thể dẫn thẳng tới nội dung như `https://example.org/tickets/42` bằng [Android App Links](https://developer.android.com/training/app-links), nếu domain đã khai báo và được xác minh.

**Dòng đo tốt:**
1. Ad platform ghi click với campaign và timestamp trong nguồn được phép.
2. Link mở activity/navigation phù hợp, app kiểm URI/host/path và authorization.
3. App ghi một `deep_link_open` hoặc `reengagement_open` **dưới consent**, với event ID và campaign context đã chuẩn hóa.
4. Nếu policy yêu cầu engaged action, chờ hành vi đủ điều kiện rồi mới xét attribution credit.
5. Không gán credit khi chỉ có `onResume` từ icon/home, push hoặc một link không phải quảng cáo.
6. Nếu có nhiều clicks, dùng **rule priority/tie-breaker rõ** và event-time.
7. Không gửi token/email/ticket sensitive query vào analytics; tài nguyên có quyền vẫn phải được server kiểm.

**Deferred deep linking** (click rồi cài, sau cài mở đúng trang) cần hạ tầng và user consent riêng, không tự phát sinh chỉ vì khai báo App Links. Không dùng device fingerprint để nối click trước cài với người sau cài nhằm vượt privacy limits.

## 15. iOS: AdAttributionKit và SKAdNetwork là phép đo bảo vệ riêng tư

[Apple AdAttributionKit](https://developer.apple.com/documentation/adattributionkit) (iOS/iPadOS 17.4+) cho phép đo install/redownload và, trên các phiên bản hỗ trợ, **re-engagement** thông qua hệ thống attribution và **postback do Apple ký**. [SKAdNetwork](https://developer.apple.com/documentation/storekit/skadnetwork) là cơ chế trước đó vẫn có tài liệu/triển khai, nhất là khi hệ sinh thái nhiều OS/ad network khác nhau.

**Không được coi AdAttributionKit và SKAdNetwork là hai báo cáo độc lập có thể cộng thẳng** nếu cùng một interaction/conversion có thể được các đối tác đưa vào nhiều luồng. Khi chuyển đổi mạng quảng cáo/MMP, yêu cầu nhà cung cấp nêu framework version, overlap policy, winning/nonwinning, conversion-type và de-dup scheme.

Kiểu dữ liệu iOS thường khác Android:
- Không mặc định có **install-referrer URL chứa UTM riêng từng user** tương đương Google Play API.
- Đối tác ads nhận postback sau khi framework xác định eligible attribution.
- Postback có thể có **ít hoặc nhiều trường campaign** theo crowd-anonymity tier.
- Nhiều conversion-value windows tạo **nhiều postback** nhưng không tương đương nhiều install.
- Không dùng raw identifier/cross-app tracking nếu ATT chưa cho phép; Apple có cơ chế riêng để đo mà không đưa danh tính cá nhân vào response.

## 16. Apple AdAttributionKit: cửa sổ touchpoint→conversion được Apple quy định

Theo [Apple — Receiving ad attributions and postbacks](https://developer.apple.com/documentation/adattributionkit/receiving-ad-attributions-and-postbacks):

| Tương tác | Quy tắc eligibility |
|---|---|
| **Click/tap ad → install** | Trong **30 ngày** |
| **View-through → install** | Trong **24 giờ** |
| **Install → cập nhật conversion value lần đầu** | Thiết bị có **60 ngày** để gửi update đầu |
| **Re-engagement → cập nhật conversion value lần đầu** | Thiết bị có **2 ngày** để gửi update đầu |
| **Re-engagement từ click** | Được hỗ trợ theo framework/OS |
| **Re-engagement từ view-through** | **Không tạo** re-engagement attribution/postback từ view |
| **Re-engagement Universal Link** | iOS **18+**, custom-rendered ad hoặc StoreKit Open theo điều kiện |

Lưu ý **60 ngày và 2 ngày ở đây là cửa sổ để cập nhật conversion value đầu tiên**, **không phải một phép click lookback mà marketer được tùy ý đặt**. Click→install 30 ngày khác **postback conversion-value windows** 0–2/3–7/8–35 tính từ first launch.

Khi app được mở bằng re-engagement Universal Link được AdAttributionKit xử lý, framework có thể thêm tham số `AdAttributionKitReengagementOpen`; đó là **tín hiệu mở link**, **không chứng minh luôn có postback**. Apple nêu giới hạn tần suất re-engagement trên app/thiết bị; app vẫn có thể nhận URL parameter dù **không** được tạo postback. Từ 2025 các API liên quan **conversion tags** giúp phân biệt các cửa sổ re-engagement chồng lấn khi đủ điều kiện; không dùng riêng URL để suy ad network thắng.

## 17. Apple postback: winning, nonwinning và conversion type

Một postback có thể mang:
- `conversion-type`: ví dụ `download`, `redownload`, `reengagement`.
- `did-win`: đối tác có **winning attribution** hay chỉ đủ điều kiện tham gia nhưng **không thắng**.
- `source-identifier` và các campaign/source fields **tùy data tier/crowd anonymity**.
- `conversion-value` fine/coarse tùy phiên bản/tier/window.
- `transaction-id`/dữ kiện kiểm chữ ký theo postback schema.

**Nguyên tắc:**
- `did-win=false` **không cộng thêm một download**; Apple có thể gửi nonwinning postbacks cho những ad networks khác cùng qualifying opportunity.
- `redownload` khác một new download và khác một người dùng chưa từng có app.
- `reengagement` khác install dù cùng một người có cả hai conversion ở thời điểm khác.
- Một postback có data tier thấp chỉ có ít fields; **không gán tự động chiến dịch unknown về organic hoặc về campaign đang có CTR cao nhất**.
- Có thể có một số conversions **không sinh postback** vì điều kiện tín hiệu, tần suất, setup, cập nhật conversion value và các giới hạn riêng tư.
- Muốn developer nhận bản sao **winning postback**, phải opt-in/config theo [Apple — Configuring an advertised app](https://developer.apple.com/documentation/adattributionkit/configuring-an-advertised-app), ví dụ `AttributionCopyEndpoint`; không có cấu hình không được suy pipeline “mất hết organic users”.

## 18. Apple postback windows 0–2, 3–7, 8–35 ngày

Theo [Apple — Receiving postbacks in multiple conversion windows](https://developer.apple.com/documentation/adattributionkit/receiving-postbacks-in-multiple-conversion-windows):

| Window | Thời gian từ first app launch | Gửi postback sau khi hết/lock window |
|---|---|---|
| **First** | **Ngày 0–2** | Random delay **24–48 giờ** |
| **Second** | **Ngày 3–7** | Random delay **24–144 giờ** |
| **Third** | **Ngày 8–35** | Random delay **24–144 giờ** |

Framework có thể gửi **tối đa ba postbacks** cho một winning attribution đủ điều kiện; tier 0 hoặc nonwinning có thể chỉ một. `lockPostback` có thể kết thúc cập nhật value sớm cho window và làm postback được chuẩn bị sớm, nhưng delay random vẫn áp dụng.

**Không lấy `postback_received_at` làm `install_at`.** Một install/conversion đầu tiên ngày 12/12 có thể xuất hiện ở report sau vài ngày; postback thứ ba của cohort đó có thể xuất hiện sau hơn một tháng. Báo cáo ngày hiện tại **chưa mature** cho đủ windows, đặc biệt khi so D7/D30 value.

Một cách hiển thị:
- *Install cohort date*: nếu có nguồn đáng tin cậy và chính sách suy mốc cho phép.
- *Postback receipt date*: ngày hệ thống nhận postback, đo pipeline throughput, **không là install date**.
- *Conversion window index*: 1/2/3 và data tier.
- *As-of date*: dashboard được cắt tại thời điểm nào, có bao nhiêu tín hiệu còn đang chờ.
- *Attribution status*: verified winning / verified nonwinning / invalid / duplicate / incomplete.

## 19. Crowd anonymity: khi Apple ẩn trường, chấp nhận ẩn

Apple giảm độ hạt của postback tùy **crowd anonymity/data tier**, đặc biệt theo số lượng qualifying installs và điều kiện privacy. Ví dụ:
- Source identifier có thể bị rút từ 4 số còn 2–3 số, hoặc không có độ chi tiết mong muốn.
- Fine-grained conversion value chỉ hiện trong trường hợp/tier phù hợp; coarse `low/medium/high` có thể thay thế.
- Publisher/country fields có thể absent, tùy loại placement, framework và crowd threshold.
- First/second/third windows không chắc có cùng các fields.
- Nếu không đủ privacy threshold, **missingness không ngẫu nhiên**; báo cáo campaign-by-country có thể thiên lệch về campaigns đủ quy mô.

**Tuyệt đối không** dùng IP address, timestamp ở độ phân giải cao, device characteristics hoặc mô hình fingerprint để “điền” hàng suppressed cho một user cụ thể. Nếu cần dự báo, sử dụng **aggregate statistical modeling** với band/confidence và dán nhãn *estimated*, giữ raw provider counts *observed* riêng.

## 20. Kiểm chữ ký postback, replay, duplicates và source integrity

[Apple — Verifying a postback](https://developer.apple.com/documentation/adattributionkit/verifying-a-postback) yêu cầu kiểm JWS Apple ký trước khi ghi conversion. Một pipeline an toàn:

~~~mermaid
sequenceDiagram
    participant D as Apple Device
    participant A as Ad Network / Developer endpoint
    participant V as Signature verifier
    participant L as Postback ledger
    participant R as Aggregated reporting
    D->>A: Postback with signed fields
    A->>V: Validate JWS, key/env/schema
    V-->>A: valid or invalid
    alt Invalid
      A->>L: Record rejected reason (redacted)
    else Valid
      A->>L: Idempotent INSERT by signed postback ID
      L-->>A: accepted or duplicate
      A->>R: Aggregate only verified, unique, eligible rows
    end
~~~

Checklist:
1. Phân biệt **production signing key** và development postback key; dev payload phải không vào production conversions.
2. Verify JWS signature, expected app/network/bundle/item IDs, schema types và allowed conversion types.
3. Lưu dedupe token **trong phạm vi postback**, không tự hợp nhất các lần gửi khác window thành một user.
4. `did-win=false` được giữ ở một báo cáo *assists/eligible nonwinning* riêng, không cộng vào winning installs.
5. Chặn replay cùng `transaction-id` của **cùng postback**; ghi duplicate deliveries riêng.
6. Có dashboard invalid-signature, payload type missing, source field redacted, delayed arrivals và windows pending.
7. Chỉ giữ fields cần thiết theo privacy retention/ACL; raw postbacks có thể bị hạn chế quyền xem.

Một request POST trả 200 từ endpoint không chứng minh postback hợp lệ. Không cộng vào báo cáo performance cho tới khi verification và de-dup thành công.

## 21. Swift/AdAttributionKit: cập nhật conversion value đúng phạm vi

Apple yêu cầu app cập nhật conversion value để khởi động/duy trì khả năng có postbacks tương ứng. Pseudocode nhằm tránh khóa bài vào chữ ký API thay đổi theo iOS:

~~~text
App first launch (eligible OS and attribution configuration)
  -> determine privacy-safe onboarding state
  -> update postback conversion value using supported API
  -> continue updates in appropriate 0-2, 3-7, 8-35-day windows
  -> optionally lock window only after finalizing data
  -> use reengagement-specific update where supported and required
  -> do NOT attach personal user ID to postback
  -> wait for independently signed postback after randomized delay
  -> verify/deduplicate at server before analytics credit
~~~

Ví dụ một giá trị `coarseValue=high` cho hành vi kích hoạt tính năng là **nhãn do nhà phát triển thiết kế**, không cung cấp chính xác revenue. Mapping `fine/coarse` cần có version và release-date, không thay meaning giữa các app versions trong cùng cohort mà không đánh dấu.

**Không gọi update conversion value từ một loop mỗi lần app foreground** như cách bơm ad clicks mới. App lifecycle và conversion windows khác nhau; cần unit tests và thử **Apple Developer Mode** để giảm thời gian kiểm postback, không dùng thời gian test làm thời gian production.

## 22. Re-engagement trên iOS 18+: Universal Link và conversion tag

Theo [Apple — Receiving ad attributions and postbacks](https://developer.apple.com/documentation/adattributionkit/receiving-ad-attributions-and-postbacks), iOS18+ hỗ trợ mở re-engagement URL khi một user có app đã cài, và link phải là **registered Universal Link** của app. Cần:
- `apple-app-site-association` đúng domain/path và app Team ID/Bundle ID.
- Routing vào app giữ authz; mở `ticket/42` không cho user B xem ticket của A.
- Nhận `AdAttributionKitReengagementOpen` ở URL khi framework mở; `conversionTag` nếu cơ chế tương ứng cung cấp.
- **Không tự sinh paid attribution row** từ parameter nếu Apple không gửi postback; chỉ ghi **app-side observed link open** với source đúng.
- Không phân loại view-through re-engagement cho AdAttributionKit.
- Một re-engagement có thể làm Apple khóa active postback windows trước đó và tạo windows mới theo rule; không cộng các windows như nếu chúng thuộc một install khác.
- Khi app mở bằng Universal Link không kèm parameter, có thể vẫn là organic, email, web referral hoặc link khác; cần phân loại theo evidence.

**Universal Link giúp định tuyến**, không tự là một công cụ đo attribution cá nhân xuyên app khi không có consent.

## 23. Apple Ads AdServices: một đường riêng so AdAttributionKit

[Apple — AdServices](https://developer.apple.com/documentation/adservices) dành cho **Apple Ads campaign attribution**:
1. App gọi `AAAttribution.attributionToken()` theo API/OS hỗ trợ.
2. App gửi token đến backend qua kênh an toàn khi policy cho phép.
3. Backend hỏi **Apple Ads attribution server** theo REST API.
4. Response có thể chứa campaign/ad group/keyword metadata trong giới hạn quyền riêng tư, `attribution`, `conversionType`, clickDate và những fields khác theo version/claim type.

Phân biệt:
- **AdServices token** không phải IDFA và không là thiết bị ID dùng bất kỳ nơi nào.
- Không lấy AdServices record rồi tự gắn vào mọi postback AdAttributionKit theo thời gian/IP. Hai sources khác vai trò/coverage và có thể overlap credit.
- Apple Ads Search/Today/Search Tab placements khác mạng quảng cáo bên thứ ba; phân loại campaign `apple_ads` theo source xác thực.
- Có thể trả payload kiểm thử trong developer mode; không ghi vào production.
- Chỉ chuyển metadata cần cho báo cáo, giới hạn retention và tài khoản có quyền.

## 24. ATT, IDFA, IDFV và điều cấm với workaround “sao không match bằng hash?”

Theo [Apple — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/) và [App Tracking Transparency](https://developer.apple.com/documentation/apptrackingtransparency), muốn tracking người dùng giữa apps/websites do công ty khác sở hữu hoặc dùng IDFA vào mục đích tracking, cần permission qua ATT khi áp dụng.

**Nếu người dùng từ chối ATT:**
- Không lấy IDFA dùng cho tracking (trả tất cả 0s trong trường hợp không được phép).
- **Không thay bằng hashed email/phone, device fingerprint, IP+UA hay identifier khác** để thực hiện cùng hành vi tracking bị từ chối.
- App vẫn có thể dùng analytics first-party phù hợp quyền/consent và privacy rules cho **hành vi trong app của mình**, nhưng không tự ghép cross-company datasets trái policy.
- IDFV có ngữ nghĩa riêng cho cùng nhà phát triển; **không** dùng nó bypass ATT để nối cross-app tracking khác công ty.
- Attribution postbacks tổng hợp là thiết kế bảo vệ riêng tư, không phải “dữ liệu lỗi cần giải mã”.

ATT status và `ad tracking consent` không thay nhu cầu GDPR/CCPA/luật địa phương, user notice, app privacy details, SDK manifests và deletion controls. Có permission ATT **không** cho phép thu mọi dữ liệu không giới hạn; chỉ thu theo mục đích và chính sách đã nêu.

## 25. Android cũng có privacy limits; không giả một API ads bị deprecate đang phát triển

Google từng triển khai **Privacy Sandbox on Android Attribution Reporting API** cho đo privacy-preserving không dựa cross-app identifiers. Nhưng [Google — Privacy Sandbox on Android](https://developers.google.com/admob/android/privacy/sandbox) ghi **deprecated từ 17/10/2025**.

Vì vậy khi viết bài vào **15/12/2026**:
- **Không** kiến nghị xây production measurement mới dựa trên API này như một lựa chọn đang được bảo đảm.
- Nếu dự án có mã thử nghiệm cũ, kiểm lộ trình hỗ trợ/provider thông báo trước khi quyết định bảo trì.
- Tập trung đo có cơ sở rõ: Play Install Referrer, approved App Links, GA4/Google Ads/MMP theo privacy/consent và server-side first-party events.
- API của hãng, chính sách quảng cáo, retention, viewability/fraud rules và identifiers có thể thay đổi; tài liệu ở đây không phải phép cấp quyền theo policy.

Android privacy consent, Google Play Data Safety, quyền thiết bị và luật từng khu vực vẫn ràng buộc hoạt động tracking. Không cho rằng Android có Play Referrer nghĩa được phép thu IP/user ID và nối sang mọi ad network.

## 26. Firebase Dynamic Links không còn là giải pháp mới nên mặc định chọn

Tại thời điểm đối chiếu, [Firebase — Dynamic Links Deprecation FAQ](https://firebase.google.com/support/dynamic-links-faq) đã đánh dấu **deprecated** và nêu lịch kết thúc dịch vụ (bản tiếng Anh cập nhật chỉ ra **11/01/2027**; một số trang bản địa hóa/API cũ vẫn ghi 25/08/2025). **Phải kiểm thông báo mới nhất của Firebase và dependencies/URLs thực tế trước khi migration**.

Về thiết kế:
- Ưu tiên Android App Links và Apple Universal Links cho **đường mở app trực tiếp**, với domain verification.
- Nếu cần deferred deep linking có đo campaign và privacy, chọn nhà cung cấp/mô hình được đánh giá hỗ trợ hiện hành; kiểm attribution window, OS/ATT, user consent, dữ liệu offline và costs.
- Không tin rằng một link service luôn có quyền nối quảng cáo trước install với thiết bị sau install mà không có consent.
- Legacy `.page.link` hoặc Firebase-hosted link cần migration plan, redirects/metadata export và QA trước ngày sunset theo thông báo có hiệu lực.

Đường link mở app **không** chứng minh ad click eligible, và không tự biến organic deep link thành paid re-engagement.

## 27. Đối chiếu theo nền tảng: những gì có thể và không thể nhìn thấy

| Chủ đề | **Android / Google Play** | **iOS / Apple** |
|---|---|---|
| Store acquisition signal | Play Store Install Referrer (nếu có), Google Play Console | App Store download/analytics, Apple Ads AdServices, AdAttributionKit |
| App first launch | GA4/Firebase `first_open` hoặc app-owned telemetry | App-owned launch/SDK telemetry theo privacy |
| Ad click timestamp | Có thể có từ Play referrer/campaign hoặc ad platform khi quyền/coverage cho phép | Apple AdAttributionKit xác định bằng framework; thường không xuất raw user click path |
| Re-engagement | App Links + ad-platform evidence/GA4/MMP theo model | AAK reengagement click-only iOS18+, Universal Link, aggregated postback |
| Attribution lookback | GA4/Google Ads property/action settings, custom attribution có thể khác | AdAttributionKit touchpoint windows do Apple quy định |
| Postback windows | Tùy platform/partner, không áp Apple windows mặc nhiên | AAK/SKAN multiple windows 0–2/3–7/8–35 |
| Identity granularity | Consent/policy/source-dependent; Play Referrer không là universal ID | Crowd anonymity và ATT hạn chế joins |
| Source detail | Referral UTMs có thể thấy, nhưng phải normalize/validate | Source identifier detail tier-dependent, có thể bị che |
| Reporting latency | SDK offline/warehouse exports, Ads conversions lag | Apple randomized postbacks và app analytics lag |
| Fraud/integrity | Referrer validation, store/server receipts, ad platform reconciliation | JWS verify, winning/nonwinning, dedupe, source privacy |
| Unattributed vs organic | Không đồng nhất | Không đồng nhất; suppressed data không là organic |
| Direct installation without Store | MDM/sideload không có Play Referrer mặc định | Enterprise/alternative channels có cơ chế khác |
| Cross-device matching | Chỉ trong phạm vi quyền hợp lệ | Không fingerprint/bypass ATT |

**Báo cáo đa nền tảng phải giữ source-native grain**. Số postback iOS không đổi được thành cùng loại row như `Android installReferrer`, và Play installs không thể là denominator cho iOS Apple Ads conversions.

## 28. Hợp đồng dữ liệu cho một warehouse đa nguồn

Không có một bảng `users(userId, attributedCampaign)` có thể lưu **đúng mọi** bằng chứng Apple/Google. Nên tách ít nhất bốn loại:

| Bảng logic | Grain (mỗi hàng tương ứng) | Khóa/thuộc tính |
|---|---|---|
| `touch_observations` | Một touchpoint mà hệ thống *được phép quan sát* | Source ID, touch type, event time, campaign, platform, policy/consent scope |
| `app_conversions` | Một app-owned install/open/key event hợp lệ | Scoped event ID, event type, event time, account scope nếu được phép |
| `attribution_decisions` | Một quyết định credit cho conversion theo rule version | Conversion key, selected touch, reason, rule, as-of, confidence |
| `apple_postback_ledger` | **Một postback ký xác thực và được dedup** | Signed postback id, window, did-win, conversion-type, tier, source fields visible/missing |
| `source_aggregates` | Một metric/date/cohort/platform/source/grain rõ | `metric_name`, `value`, denominator, window, reporting cutoff |

**Không** đưa Apple `transaction-id` vào bảng `user_id` rồi dùng nó join ad event với hành vi riêng tư ngoài app. Có thể dùng ID postback cho **dedupe của postback**, không phải nhận dạng user.

Một report có trường `observation_type` / `metric_namespace` giúp biết `postbacks_received` khác `installations_reported`:
- `android_store_install`, `android_sdk_first_open`, `android_custom_attributed_install`.
- `ios_aak_winning_postback`, `ios_aak_nonwinning_postback`, `ios_aak_conversion_value_window2`.
- `app_reengagement_open`, `ios_aak_reengagement_postback`.
- `server_signup`, `server_purchase`, `session_return`, `retention_D7`.

Không dùng phép `SUM()` trên các metric khác loại nếu không có mô hình và quy tắc chuyển đổi được duyệt.

## 29. Trường tối thiểu cho mỗi observation và quyết định

~~~yaml
observation_id: "synthetic-A08"
source_system: "android_play_referrer"
platform: "android"
event_type: "ad_click"
touch_type: "click"
campaign: "C_SEARCH"
event_time_utc: "2026-12-05T05:00:00Z"
ingested_at_utc: "2026-12-12T07:00:00Z"
conversion_type_candidate: "first_open"
consent_scope: "eligible_first_party_analytics"
identifier_scope: "synthetic_qa_only"
attribution_policy_version: "field-reconcile-v1"
selection:
  eligible: true
  window: "7d"
  boundary: "inclusive"
  reason: "LAST_ELIGIBLE_CLICK"
reporting:
  as_of_utc: "2026-12-15T00:00:00Z"
  observation_grain: "one_qa_event"
  coverage_note: "not provider totals"
~~~

**Các IDs là mô phỏng**, không phải device advertising IDs. Cần:
- Giữ UTC timestamps và múi giờ hiển thị riêng; event time khác ingest time.
- Không log raw tracking URLs nếu chúng có token/PII; campaign ID trong allowlist.
- Gắn policy version ở decision, snapshot version ở aggregate và phương pháp xử lý missed events.
- Đặt `reason=WINDOW_EXPIRED`, `FUTURE_TOUCH`, `NO_TOUCH`, `NO_CONSENT`, `REDACTED`, `NOT_SUPPORTED` thay vì gộp “organic”.
- Hệ thống thực có thể không được phép giữ touch-level observations, nhất là iOS; chỉ giữ **aggregate/privacy-safe grain** được cho phép.

## 30. Quy trình đối soát: giữ nguyên dữ kiện, phân bổ credit có điều kiện

~~~mermaid
sequenceDiagram
    participant AD as Ad platform / Play / Apple
    participant APP as Android/iOS app
    participant S as Analytics intake
    participant L as Verified evidence ledger
    participant W as Warehouse
    participant R as Report
    AD->>S: Store/referrer/campaign or signed postback
    APP->>S: first_open / permitted deep-link open
    S->>S: Validate consent, format, timestamps, source
    alt Apple postback
        S->>L: Verify Apple signature, did-win, unique ID, tier
    else Android/app event
        S->>L: Dedup event, normalize source and window
    end
    L->>W: Immutable facts + rule-version decisions
    W->>W: Materialize per-source aggregate with as-of
    W->>R: Counts with grain, missingness, lag, denominators
    R-->>APP: Product analytics decisions, NOT user identity graph
~~~

**Quan trọng:** không tự dựa vào HTTP status 200 như bảo đảm một ad click hợp lệ, và không tự đếm một `first_open` hai lần chỉ vì SDK retry. Data quality phải có metrics `reject`, `duplicate`, `late`, `redacted`, `unsupported` song song với `accepted`.

## 31. Nhận biết cùng một hành vi có nhiều nguồn nhưng không tùy ý khử trùng

Ví dụ một người mở app sau khi click quảng cáo:
- Ad platform có một **click**.
- Android App Links báo app đã mở URL.
- SDK ghi `session_start`.
- Backend ghi `GET /tickets/42`.
- Nếu đủ điều kiện, analytics có một **reengagement conversion credit**.
- Cùng lúc, người đó có thể còn lịch nhắc trong app từ hôm trước.

**Không** cộng 5 dòng thành 5 re-engagements. Nhưng cũng **không** áp dụng “one user, one touch lifetime” để loại một lần re-engagement hợp lệ khác sau 30 ngày. Dedupe theo **event type, conversion key, source** và chính sách re-engagement kỳ hạn.

Với Apple postbacks, một user có thể có download rồi reengagement conversion; **không có user key để join và đếm người duy nhất**. Aggregate attribution cần tách count theo `conversion-type` và không suy user union.

## 32. Các kiểu credit khác nhau tạo số khác nhau

| Model | Ưu điểm | Rủi ro khi đối chiếu |
|---|---|---|
| **Last eligible click** | Dễ giải thích, có tie-breaker | Bỏ qua assist; giả click là nguyên nhân |
| **Last eligible touch** | Có thể cho credit view khi không click | Viewability/click priority khác provider |
| **First touch** | Tập trung acquisition origin | Không phản ánh reengagement gần đây |
| **Multi-touch fractional** | Chia credit nhiều touchpoints | Fractional conversions, không là user count nguyên |
| **Data-driven (GA4)** | Có thể phân bổ dựa trên dữ liệu | Không thể áp cùng công thức cho mọi MMP |
| **Platform-defined postback winning** | Theo bằng chứng Apple ký | Không phải raw last-click table để tái dựng user |

Ví dụ custom v1 quy định click thắng view trong phạm vi. Một MMP có thể dùng quy tắc khác về organic assists, install vs re-engagement, model attribution windows, ad networks self-attribution và privacy. Trước khi hỏi “tại sao lệch 25%?” hãy so **cùng conversion type + window + model + date basis + source coverage**.

## 33. Window sensitivity: dài hơn không tự tốt hơn

Cửa sổ click từ **7 ngày → 30 ngày** có thể:
- Nhận thêm touchpoint cũ → tăng số conversion *eligible* gán credit.
- Giảm bucket unattributed nhưng tăng xác suất credit touchpoint ít liên quan đến hành vi cài.
- Không làm tăng số **actual installs** do Store ghi chỉ vì thay model reporting.
- Có thể làm last-click source thay đổi khi nhiều touchpoints.
- Khi so campaign trước/sau, phải **replay cùng một policy version** hoặc đánh dấu break.

Cửa sổ ngắn:
- Có thể gần hơn với campaign intent và hạn chế credit xa.
- Có thể không nhận những conversion có chu kỳ mua/cài dài.
- Không chứng minh incremental lift chỉ vì chính sách nghiêm ngặt.

**Attribution = quy tắc phân bổ tín dụng quan sát**, còn **incrementality = tác động tăng thêm so với counterfactual**. Không dùng một thay đổi số credit do window để tuyên chiến dịch làm tăng users.

## 34. Event-time vs ingestion-time với dữ liệu đến trễ

Giả sử click xảy ra ngày **05/12 12:00**, install ngày **12/12 12:00**, nhưng App Referrer/SDK được gửi về kho ngày **15/12**. Nếu v1 click window 7 ngày, click **eligible** vì đúng biên từ event time. Việc warehouse nhận trễ 3 ngày **không làm click hết hạn**.

Tuy nhiên, nếu tạo dashboard snapshot **12/12 18:00**, click này có thể **chưa xuất hiện**; bản chụp ngày 15/12 phải được **backfilled**, kèm `as_of` thay vì âm thầm thay số như thể báo cáo ban đầu không tồn tại.

Cần lưu:
- `event_time`: thời điểm business event.
- `source_processed_at`: nơi đo/bên thứ ba hoàn tất xử lý.
- `ingest_time`: hệ thống mình nhận.
- `reporting_date`: ngày trình bày theo timezone chọn.
- `as_of`: thời điểm snapshot/last refresh.
- `maturity`: tạm thời/hoàn thiện tương đối; phụ thuộc Apple randomized delay và thời hạn report.

Một report theo **click date** không bằng một report theo **install event date** ngay cả khi các conversion giống nhau: attribution source có thể đưa credit trở lại ngày click, còn product analytics nhóm theo first_open day.

## 35. Delayed Apple postbacks: làm sao không đếm quá và không kết luận thiếu

Mô hình Apple có ba cửa sổ và random delivery; một report ngày hôm qua có thể còn chưa nhận **postback 1**, chưa nói đến postback 2/3.

Ví dụ cohort **first app open ngày 12/12**:
- First window 0–2 ngày, sau khi kết thúc/lock Apple random gửi trễ 24–48h.
- Second window 3–7 ngày, sau đó random trễ 24–144h.
- Third window 8–35 ngày, sau đó 24–144h.
- Khi dùng lock, mốc kết thúc window có thể sớm; cần ghi assumption khác.
- Source anonymity tiers và postback eligibility quyết định số lượng postbacks thực có; không kỳ vọng mỗi conversion luôn tạo ba.

Dashboard nên:
1. Báo số **verified winning first-postbacks** theo receipt-date và source-tiers, có mốc cutoff.
2. Báo số second/third postbacks như **extra conversion-window signals**, không thêm vào install counts.
3. Tách download/redownload/reengagement, winning/nonwinning, invalid/duplicate.
4. Gắn `maturity=PROVISIONAL` cho cohort chưa qua windows/delay đủ lâu.
5. Không lấy field source redacted làm organic.
6. Không tạo synthetic device identity để “khôi phục” cross-window user counts.

## 36. Xử lý fraud và spam mà không theo dõi cá nhân trái phép

Các nguy cơ:
- Click spamming nhiều lần quanh lúc install; một “last click wins” naïve có thể credit nguồn spam.
- Device time skew làm click sau install nhưng event time trông hợp lệ.
- Referral UTMs giả mạo/campaign IDs không thuộc chiến dịch.
- App link được mở từ một bot hoặc URL không qua ad network.
- Duplicate callbacks làm tăng first_open/re-engagement counts.
- Test/developer-mode Apple postbacks bị trộn production.
- Partner tự ghi credit cho touch không đáp ứng bên thứ nhất.
- Missing consent bị đánh đồng “no click = organic”.

Biện pháp:
- Cross-check ad platform cost/click logs và store/referrer server timestamps nơi có quyền.
- Có allowlist campaign/source, timestamp sanity, detection of impossible order/outliers, event ID dedup.
- Chấp nhận **fraud-suspected/low-confidence** bucket, không tự chuyển sang paid.
- Verify Apple-signed postbacks, đúng signing env, app ID/did-win và dữ liệu bị redacted.
- Không kết hợp IP/UA/device fingerprint để truy ra users Apple hoặc bypass ATT.
- Review MMP/SDK privacy manifest, permissions, user opt-out/deletion, retention và vùng pháp lý.

## 37. Quyền và tuổi thọ dữ liệu: attribution không phải lý do giữ mọi thứ vĩnh viễn

Một schema an toàn có:
- `consent_scope` và `collection_purpose` theo nền tảng/country/legal basis.
- Event IDs **pseudonymous, scoped, rotated/expired** khi phù hợp; không dùng để đo cross-company tracking trái policy.
- **Data minimization:** campaign/source/time window đủ, không lưu full deep-link path chứa ticket/customer IDs vào marketing logs.
- TTL/retention cho raw URLs, callbacks, token và ID khác theo nhu cầu thực/contract.
- App privacy labels/Google Play Data Safety disclosures và SDK vendor audit.
- User data deletion/export requests phải lan tới nơi lưu first-party data, dựa trên quyền xử lý/khả năng liên kết hợp lệ.
- Aggregates có suppression threshold, tránh drill-down tới một người từ source×country×device.
- Tránh “lookback 90d” bị hiểu là phải **giữ raw identifiers 90d**: eligibility window không tự cấp phép retention.

**Không ép user bật ATT/IDFA tracking để sử dụng tính năng cốt lõi** hoặc lén thu alternate device IDs khi user từ chối.

## 38. Giữ đúng nội dung event theo vòng đời Android/iOS

`first_open` nên được SDK kích hoạt theo semantics chuẩn, không tự log khi mỗi Activity/Scene mở:
- Android Activity lifecycle có thể `onCreate/onResume` nhiều lần do rotation/process death/navigation.
- iOS Scene có thể có nhiều scene, background→foreground và app reload.
- App offline queue có thể retry gửi cùng event sau khi có mạng.
- Deep link có thể vào `onNewIntent`, `scene(_:continue:)`, `.onOpenURL`, `continueUserActivity`, mà UI route xử lý không đồng nghĩa attribution source.
- Không phát `reengagement` mỗi lần app trở lại foreground.
- Stable event ID chỉ để dedup trong scope được phép; business event server phải có unique receipt/opId.
- Đặt ngưỡng **engaged open** trong event definition (ví dụ mở nội dung campaign rồi có tương tác), không suy từ mere app active.

Nếu background sync tự gửi event sau một giờ, phải giữ **event_time lúc thao tác thực sự xảy ra**, không thay thành `ingest_time`.

## 39. Đọc báo cáo lệch số liệu qua các bước có thứ tự

Khi marketing báo “Play 15 installs nhưng custom model có 7 paid”:
1. Kiểm **dimension:** Play Store install vs app first_open vs paid attributed install credit.
2. Kiểm **device/store coverage:** Play, MDM, sideload, Google Play services availability.
3. Kiểm **first_open collection/consent/offline lag/reinstall semantics**.
4. Kiểm **event time, timezone, window boundary** của click/view.
5. Kiểm **source parsing/campaign allowlist, fraud flags, clicks sau conversion**.
6. Kiểm **last-click precedence** khi có hơn một touch.
7. Kiểm **dedup** event IDs, postback IDs, retries.
8. Kiểm **as-of snapshots** và backfills.
9. Kiểm **GA4 property lookback, Ads windows, MMP model**; ghi rule-version.
10. Với iOS, kiểm **signatures, winning/nonwinning, conversion-type, tier, windows, delayed postback**.
11. Tách các nguyên nhân **có bằng chứng** khỏi giả thuyết; `unknown` không gắn thành `organic`.
12. Chỉ đề xuất điều chỉnh ngân sách khi confidence, sample và, nếu cần, incrementality evidence đủ.

**Không sửa raw logs cho khớp 15**. Các con số cùng ngày trong các reports không chắc có cùng người/nhóm/denominator.

## 40. Cổng chấp nhận một dashboard attribution

| Gate | Đạt khi | Nếu không đạt |
|---|---|---|
| `SEMANTICS` | Names/grains/date basis rõ, install khác reengagement | BLOCK publication |
| `WINDOWS` | Source-specific eligibility/click vs view, boundary và rule-version | HOLD |
| `DEDUPE` | IDs/retries, Apple postback signature/win/window xử lý đúng | BLOCK khi double-credit |
| `PRIVACY` | ATT/consent/minimization/retention/SDK review, no fingerprint | BLOCK |
| `SOURCES` | Play/GA4/Apple/MMP limitations và coverage ghi rõ | HOLD |
| `LATENCY` | `event_time`, `ingest_time`, `as_of`, maturity/watermarks | HOLD |
| `MISSINGNESS` | Unknown/redacted/not observed tách organic | BLOCK nếu ép organic |
| `MEASUREMENT` | CPI, attribution ratio, cohort denominator có đơn vị | HOLD |
| `CAUSALITY` | Credit được gọi observational, incrementality cần experiment | BLOCK nếu tuyên causal lift |
| `QA` | Synthetic vectors, boundary, negative cases, stress tests có evidence | `NOT_RUN` không thành PASS |

**Dashboard được phép có số liệu chưa hoàn thiện**, miễn ghi `PROVISIONAL`/`as_of`/missingness rõ và người dùng báo cáo hiểu rủi ro. Không cần bịa một nguồn dữ liệu cá nhân để mọi tổng bằng nhau.

## 41. Ma trận 80 ca kiểm thử attribution và giới hạn quan sát

**AT-01 đến AT-80** là **kế hoạch QA**, không phải test runs đã thực thi. Cần có `scenario`, `expected`, `actual`, `testRunId`, `platform`, `source`, `policyVersion`, `as_of`; chưa chạy thì đánh `NOT_RUN`.

| ID | Điều kiện thử nghiệm | Oracle/kết quả mong đợi |
|---|---|---|
| AT-01 | Install và first_open bị coi cùng event | Sai semantics, tách count |
| AT-02 | Một Android install Play nhưng user chưa mở | Store install ≠ SDK first_open |
| AT-03 | Reinstall app có referrer mới | Không tự gọi new-to-app |
| AT-04 | Android MDM không có Play Store | Install Referrer unsupported |
| AT-05 | Play referrer có click/install timestamps | Parse đúng seconds/UTC |
| AT-06 | Referrer click và install begin ở hai timezone | Normalize instant trước tính |
| AT-07 | Một launch gọi referrer mỗi `onResume` | Chặn redundant collection |
| AT-08 | Play API trả `FEATURE_NOT_SUPPORTED` | No fabricated campaign |
| AT-09 | Play API trả `SERVICE_UNAVAILABLE` | Retry bounded/telemetry |
| AT-10 | Referrer có PII/unsafe query | Redact/allowlist reject |
| AT-11 | Click đến sau conversion | `FUTURE_TOUCH`, no credit |
| AT-12 | Click đúng biên 7 ngày v1 | Eligible theo fixture |
| AT-13 | Click 7 ngày + 1 phút v1 | Expired |
| AT-14 | View đúng biên 24h v1 | Eligible theo fixture |
| AT-15 | View 24h + 1 phút v1 | Expired |
| AT-16 | Cùng conversion có last click và view | Click ưu tiên theo v1 |
| AT-17 | Hai eligible clicks từ hai campaigns | Last eligible click thắng |
| AT-18 | Tie timestamp cùng loại | Stable explicit tie-break |
| AT-19 | Client clock skew ±1h | Flag uncertainty/server comparison |
| AT-20 | Play API data sau 90 ngày | Không giả còn referrer |
| AT-21 | GA4 acquisition lookback 30d | Không thay custom7d |
| AT-22 | GA4 other key events lookback90d | Không thay click-to-install window |
| AT-23 | GA4 engaged-view lookback3d | Nêu riêng |
| AT-24 | Google Ads conversion action view1d | Không gộp GA4 model |
| AT-25 | Ads report click date, app install date | Normalize reporting basis |
| AT-26 | Marketing đổi 7→30 ngày giữa cohort | Rule version/break |
| AT-27 | Install candidate thiếu touchpoint | `UNATTRIBUTED`, không auto organic |
| AT-28 | 12 first_open vs Play15 installs | Không tự gọi 3 organic |
| AT-29 | Reengagement là app open có ad click | Không tăng installs |
| AT-30 | Reengagement app từ home icon | Không tự paid credit |
| AT-31 | Android existing-user click3d đúng biên | Eligible v1 |
| AT-32 | Android existing-user click4d | Expired v1 |
| AT-33 | Android reengagement view6h | Eligible **chỉ theo custom v1** |
| AT-34 | iOS AAK reengagement từ view | Không tạo postback theo AAK |
| AT-35 | iOS AAK reengagement click/iOS18+ | Check supported config |
| AT-36 | AAK Universal Link có reengagement param | Link open không đảm bảo postback |
| AT-37 | Android App Link URL có ticket ID | Redact và server authz |
| AT-38 | iOS Universal Link tới ticket A từ B | Server 403, no sensitive analytics |
| AT-39 | AAK click→install30d | Apple eligibility |
| AT-40 | AAK view→install24h | Apple eligibility |
| AT-41 | AAK install conversion value đầu trong60d | Không gọi là ad click lookback |
| AT-42 | AAK reengagement conversion value trong2d | Không gọi reengagement view window |
| AT-43 | AAK window1 0–2d | First postback after random lag |
| AT-44 | AAK window2 3–7d | Extra window, không thêm install |
| AT-45 | AAK window3 8–35d | Extra window, không thêm install |
| AT-46 | AAK delay24–48h first | `received_at` không là install time |
| AT-47 | AAK delay24–144h next | Report provisional/late |
| AT-48 | AAK tier0 chỉ first postback | Không yêu cầu ba postbacks |
| AT-49 | AAK source ID bị rút độ dài/ẩn | Unknown/redacted không organic |
| AT-50 | AAK fine/coarse conversion value | Version mapping/tiers |
| AT-51 | AAK JWS signature invalid | Reject, do not count |
| AT-52 | AAK dev-mode key vào production | Reject/quarantine |
| AT-53 | AAK `did-win=false` | Not another attributed download |
| AT-54 | AAK redownload vs download | Distinct conversion types |
| AT-55 | AAK reengagement postback | Không cộng installs |
| AT-56 | AAK second/third postbacks | Không cộng first-install count |
| AT-57 | Repeat delivery same signed postback ID | Dedup once |
| AT-58 | 79 transmissions mixed outcomes | Reconcile 63+9+2+5 |
| AT-59 | iOS win first postbacks36 | Không gọi36 new users |
| AT-60 | iOS first source details22/36 | Suppressed14, no guessing |
| AT-61 | Apple Ads AdServices token | Không đồng nhất IDFA |
| AT-62 | Apple Ads metadata vs AAK postback | No unauthorized user join |
| AT-63 | ATT denied nhưng hashed email used for cross-app | Privacy BLOCK |
| AT-64 | IDFA all zero without permission | Không tạo fingerprint substitute |
| AT-65 | Device ID/IDFV nối third-party graph | Privacy BLOCK |
| AT-66 | Postback raw logging includes PII | Redaction/retention |
| AT-67 | Android Privacy Sandbox API deprecated | Không kiến nghị mới mặc định |
| AT-68 | Firebase Dynamic Links legacy URL | Review sunset/migrate |
| AT-69 | SDK reports delayed while offline | Preserve event time/as_of |
| AT-70 | Data arrived after snapshot | Recompute/backfill, audit |
| AT-71 | Same user two sessions | Không gộp vào unique install |
| AT-72 | Same business op HTTP retry | One receipt/effect |
| AT-73 | Source click-spam last touch | Fraud rules/low confidence |
| AT-74 | Partner/model conversion windows khác | Labeled reconciliation |
| AT-75 | CPI uses spend per install credit | Unit/grain/scope explicit |
| AT-76 | CPI paid credit được gọi incremental users | Causal inference FAIL |
| AT-77 | Store country granularity redacted Apple | Không reverse infer |
| AT-78 | Dashboard thiếu maturity cutoff | `INSUFFICIENT_EVIDENCE` |
| AT-79 | 80 cases chưa chạy nhưng báo PASS | QA reporting FAIL |
| AT-80 | Toàn bộ source counts bị cộng thành new users | Semantics BLOCK |

### Cách ghi bằng chứng

- **`PASS`** khi test chạy thật, có artifact/policy, expected và actual hợp lệ.
- **`BLOCK`** khi privacy bypass, JWS invalid được ghi credit, double install count hoặc bảng sản phẩm suy sai đơn vị.
- **`INSUFFICIENT_EVIDENCE`** khi thiếu consent/coverage/source/partner documentation/data maturity.
- **`NOT_RUN`** là chưa chạy; **`N/A`** phải có lý do (ví dụ Apple AAK không có Android).
- Không yêu cầu tất cả 80 test thực thi cho mọi app; chọn theo rủi ro/kênh nhưng phải cover event semantics, windows, signature, privacy, aggregate, attribution/growth decision.

## 42. Fixture thực hành GA-04: hai luồng Android và một luồng Apple aggregate

### 42.1. Phạm vi và chính sách duy nhất của bài tập

Đây là **fixture synthetic**, được đánh giá ngày **15/12/2026, 13:00 Asia/Ho_Chi_Minh (UTC+7)**. Không có Play Console, Apple Ads, AdAttributionKit, GA4, người dùng hay dữ liệu thực tế nào được truy xuất khi tạo tình huống.

Ứng dụng **Phiếu hiện trường** có chiến dịch:
- `C_SEARCH`: ngân sách **90 USD**.
- `C_SOC`: ngân sách **120 USD**.
- `C_VIDEO`: ngân sách **80 USD**.
- Tổng spend cho **nhóm acquisition Android đang xét**: **290 USD**.

Ngân sách này là **ví dụ**, không dùng tính CPI của iOS postbacks hoặc re-engagement. Tất cả phần đếm conversion Android ở dưới **chỉ có 12 first_open QA records**. Play Console tổng hợp ở một báo cáo riêng ghi **15 installations** cho cùng phân đoạn ngày; cả hai không có join key để suy ba lượt chênh là organic.

**Rule v1 cho Android trong fixture** (không phải GA4/Ads/AAK defaults):
- **Acquisition conversion event:** `first_open`; click lookback **7 ngày**, view lookback **24 giờ**, **có tính đúng biên**; click hợp lệ ưu tiên view, chọn click gần conversion nhất; không có click mới chọn view gần nhất.
- **Existing-user re-engagement conversion:** một *qualified app open* thuộc nhóm **đã cài app từ trước**, click lookback **3 ngày**, view lookback **24 giờ**, quy tắc ưu tiên giống trên; event nhìn thấy không tự là ad credited nếu không có eligible touch.
- Tất cả timestamps trong bảng là **giờ địa phương UTC+7**; tính chênh lệch theo instant. Event nào ở tương lai so với conversion bị loại.
- Campaign/spend được allowlisted; không có fraud, skew, consent exclusion, tie timestamp hay duplicate trong hai bảng Android, trừ khi nêu rõ.
- Tất cả 12 installs Android là **12 observed first_open records độc lập** trong fixture; **8 existing-user qualified opens** là **8 records khác**, không overlap với 12 trong phạm vi bài tập.
- Không có touchpoint ẩn ngoài những touchpoints được bảng cung cấp; không tự bịa nguồn để ép unattributed thành paid.

### 42.2. Android acquisition: 12 first_open và các touchpoints

Định dạng thời gian `dd/12 HH:mm`, trừ khi ngày là `01/12` hoặc `05/12`; mọi năm **2026**, múi giờ **UTC+7**.

| ID | `first_open` (conversion time) | Quan sát touchpoint đã cho | Tính toán cần làm |
|---|---|---|---|
| **A01** | 12/12 08:00 | `C_SEARCH` click **10/12 08:00** | Click cách 2 ngày |
| **A02** | 12/12 09:00 | `C_SOC` click **01/12 09:00** | Click cách 11 ngày |
| **A03** | 12/12 12:00 | `C_VIDEO` view **12/12 06:00** | View cách 6 giờ |
| **A04** | 12/12 12:00 | `C_VIDEO` view **10/12 06:00** | View cách 54 giờ |
| **A05** | 12/12 10:00 | `C_SEARCH` click **11/12 08:00**; `C_SOC` click **12/12 08:00** | Hai clicks hợp lệ, chọn click cuối |
| **A06** | 12/12 00:10 | `C_SEARCH` click **11/12 23:50** | Click cách 20 phút qua ngày |
| **A07** | 12/12 17:00 | Không có ad touchpoint được quan sát | `NO_TOUCH` |
| **A08** | 12/12 12:00 | `C_SEARCH` click **05/12 12:00** | Đúng 7 ngày |
| **A09** | 12/12 12:00 | `C_SOC` click **05/12 11:59** | 7 ngày + 1 phút |
| **A10** | 12/12 08:00 | `C_VIDEO` click **12/12 09:00** | Touchpoint đến **sau** conversion 1 giờ |
| **A11** | 12/12 09:00 | `C_VIDEO` click **11/12 09:00** | Click cách 24 giờ |
| **A12** | 12/12 10:00 | `C_SOC` view **11/12 10:00** | View đúng 24 giờ |

Không phải mọi first_open trong bảng nhất thiết có Play Referrer payload; phần này gom **tín hiệu đủ điều kiện của hệ thống mô phỏng** cho mục đích luyện quy tắc. Khi áp dụng thực, Play Referrer chỉ cung cấp một số referral fields và timestamps, không phải một log đầy đủ mọi ad view/click.

**Độ trễ tổng hợp có chủ đích:** event click của **A08 xảy ra 05/12 12:00** nhưng warehouse chỉ **nhận vào 15/12 10:00**; mọi dữ kiện Android khác trong hai bảng đã được hệ thống báo cáo nhận trước **12/12 18:00**. Vì thế snapshot tạm tính **13/12 08:00** phải gắn A08 `NOT_YET_OBSERVED`, còn snapshot cuối **15/12 13:00** được backfill đúng event time. Độ trễ nhập liệu **không** biến cửa sổ 7 ngày thành 10 ngày.

### 42.3. Android re-engagement: 8 lần mở app của người đã cài

Đây là một **cohort khác** không được cộng vào 12 first_open như những lượt cài mới. Cùng năm **2026** và UTC+7.

| ID | Qualified reopen time | Touchpoint quan sát | Tính toán cần làm |
|---|---|---|---|
| **E01** | 12/12 09:00 | `C_SEARCH` click **11/12 09:00** | Click cách 1 ngày |
| **E02** | 12/12 08:00 | `C_SOC` click **08/12 08:00** | Click cách 4 ngày |
| **E03** | 12/12 16:00 | `C_VIDEO` view **12/12 10:00** | View cách 6 giờ |
| **E04** | 12/12 12:00 | Không có paid touch | `NO_TOUCH` |
| **E05** | 12/12 08:00 | `C_VIDEO` click **11/12 06:00**, `C_SOC` click **12/12 06:00** | Click cuối từ C_SOC |
| **E06** | 12/12 10:00 | `C_SEARCH` click **12/12 12:00** | Touchpoint **đến sau** 2 giờ |
| **E07** | 12/12 09:00 | `C_SEARCH` click **09/12 09:00** | Đúng 3 ngày |
| **E08** | 12/12 10:00 | `C_SOC` view **11/12 10:00** | Đúng 24 giờ |

**Đây là custom Android rule v1**, có thể credit E03/E08 từ view. **Không áp dụng kết quả đó cho iOS AdAttributionKit re-engagement**, vì framework Apple **không** tạo re-engagement postback từ view-through.

### 42.4. iOS AdAttributionKit: postback nhận từ nhiều cohort lịch sử

Một endpoint Apple AdAttributionKit **giả định** nhận data trong **01–15/12/2026** từ **nhiều conversion cohorts trước đó**. Đây không phải postbacks của 12 Android first_open ngày 12/12, và không có phép nối dữ liệu giữa hai nền tảng.

**Bảng nguồn first-window transmissions:**

| Trạng thái sau verify/dedup | Số transmissions | Phân loại |
|---|---:|---|
| Apple-signed **verified unique winning postbacks** | **36** | `download=24`, `redownload=6`, `reengagement=6` |
| Verified unique **nonwinning**, `did-win=false` | **9** | Chỉ eligible nhưng không thắng |
| **Invalid signature** | **2** | Reject, không credit |
| **Duplicate deliveries** của signed postback đã nhận | **3** | Giữ audit, không đếm lần hai |
| **Tổng first-window transmissions** | **50** | Đơn vị **HTTP/postback deliveries**, không là installs |

Trong **36 verified unique winning first-postbacks**, trường source/campaign đủ chi tiết để báo cáo ở mức mong muốn có **22**, còn **14 không đủ chi tiết (suppressed/reduced tier)**. Không có đủ dữ liệu để gán 14 trường ẩn sang campaign nào.

**Bảng later-window transmissions, cùng reporting interval nhưng không có người dùng liên kết:**

| Window | Verified unique winning postbacks | Duplicate deliveries |
|---|---:|---:|
| **Second (days3–7)** | **18** | **1** |
| **Third (days8–35)** | **9** | **1** |
| **Tổng later-window deliveries** | **27** | **2 duplicates** |

**Giả định:** 18 và 9 later-window postbacks đều là **conversion-window updates**, không được coi là cài đặt mới. Chúng thuộc **nhiều historical cohorts** và payload không có join key được phép để tái tạo user identity hoặc gắn chính xác từng dòng later-window vào một first-window record. Không giả mọi first-postback trong 36 hàng đã có hai hàng later-window. Apple có thể không gửi đủ các windows tùy tiers, eligibility và updates.

**Các con số để người học tự giải:**
- Raw first-window deliveries = **50**.
- Raw later-window deliveries = **18+9+1+1=29**.
- Raw tất cả transmissions = **79**.
- Verified unique winning **postbacks** across windows = **36+18+9 =63**; **không** là 63 installs/users.
- Verified unique nonwinning = **9**; invalid = **2**; duplicate deliveries = **3+2=5**.
- Winning first-postback `download=24`, `redownload=6`, `reengagement=6` (**36 total**).
- Source-field visibility trong winning first-postbacks = **22/36**, suppressed = **14/36**.

### 42.5. Bảng tham chiếu provider để không áp policy sai

| Hệ thống | Rule được đưa vào thực hành |
|---|---|
| **Android custom attribution v1** | Install click7d/view24h; reengagement click3d/view24h; click-priority/last-touch |
| **GA4 acquisition first_open** | Tham khảo mặc định30d, có thể đổi7d, **không chạy custom table bằng GA4 default** |
| **GA4 other key events** | Mặc định90d, có thể đổi30/60d; khác install lookback |
| **Google Ads app campaigns** | Conversion action/view/click/engaged-view windows theo tài khoản/provider |
| **Apple AdAttributionKit** | Click→install30d, view→install24h, reengagement click-only, 3 conversion-value windows và random postback delay |
| **Apple AdServices** | Apple Ads campaign token/API, một nguồn khác không mặc định join AAK |
| **First-party app/backend analytics** | `first_open`, qualified open, signed-in actions, server receipt, privacy scope riêng |

CPI của Android fixture là **spend / credited acquisition first_open** theo rule v1, không phải true CAC, không phải iOS Apple postback CPI và không đo incrementality.

### 42.6. Bốn kết quả được cố ý không cung cấp

Không có dữ kiện để xác định:
1. **Ba lượt chênh** giữa Play reported 15 và Android first_open 12 là organic, reinstall, dữ liệu đến trễ hay chưa mở.
2. **14 source fields iOS bị ẩn** thuộc campaign nào hay user nào.
3. **63 winning postbacks** thuộc chính xác bao nhiêu người/installs phân biệt nhau.
4. **Tác động nhân quả** của 290 USD quảng cáo so với không chạy quảng cáo.

Đáp án đúng là **`UNKNOWN / NOT_IDENTIFIABLE_FROM_GIVEN_DATA`**, kèm lý do và loại bằng chứng cần thêm khi được phép; không dùng tỷ lệ chuẩn hóa giả để “lấp” các ô.

## 43. Timeline T0–T23 của GA-04 và hai snapshot báo cáo

Tất cả timestamp trong bảng thuộc **tháng 12/2026, UTC+7**. Các bước là dữ kiện synthetic; `T` không đại diện một user hay một install. Apple stream từ các historical cohorts riêng, **không nối** với các Android IDs.

| Mốc | Ngày giờ | Sự kiện và ảnh hưởng |
|---|---|---|
| **T0** | **01/12 09:00** | `A02` click `C_SOC`; tới first_open 12/12 cách 11 ngày nên ngoài custom7d. |
| **T1** | **05/12 11:59** | `A09` click `C_SOC`; first_open 12/12 12:00 cách7d+1phút, không eligible. |
| **T2** | **05/12 12:00** | `A08` click `C_SEARCH` đúng7d trước conversion; event **chưa được ingest** cho tới 15/12 10:00. |
| **T3** | **08/12 08:00** | `E02` click `C_SOC` từ user đã cài app; reengagement 12/12 08:00 cách4d, ngoài 3d. |
| **T4** | **09/12 09:00** | `E07` click `C_SEARCH`; qualified reopen đúng3d sau sẽ eligible. |
| **T5** | **10/12 06:00** | `A04` xem view `C_VIDEO`; tới first_open cách54h, không eligible24h. |
| **T6** | **10/12 08:00** | `A01` click `C_SEARCH`, cách2d trước first_open. |
| **T7** | **11/12 06:00** | `E05` click `C_VIDEO`, về sau có click mới hơn `C_SOC`. |
| **T8** | **11/12 08:00** | `A05` click `C_SEARCH`, về sau có click mới hơn `C_SOC`. |
| **T9** | **11/12 09:00** | `A11` click `C_VIDEO`, `E01` click `C_SEARCH`; cả hai chênh24h tới conversion. |
| **T10** | **11/12 10:00** | `A12` view `C_SOC` và `E08` view `C_SOC`; cả hai đúng biên24h tới conversion. |
| **T11** | **11/12 23:50** | `A06` click `C_SEARCH`, tới first_open 00:10 hôm sau chỉ20phút. |
| **T12** | **12/12 00:10** | `A06` first_open; đủ click window mặc dù khác ngày. |
| **T13** | **12/12 06:00** | `A03` view `C_VIDEO`, `E05` click mới `C_SOC`; conversion của cả hai về sau đúng window. |
| **T14** | **12/12 08:00** | `A01` và `A10` first_open; `E02` và `E05` reopen; `A05` click mới `C_SOC`. |
| **T15** | **12/12 09:00** | `A02`, `A11` first_open; `E01`, `E07` reopen; `A10` click `C_VIDEO` **sau first_open**, không được retro-credit. |
| **T16** | **12/12 10:00** | `A05`, `A12` first_open; `E06`, `E08` reopen; `E03` nhận view `C_VIDEO`. |
| **T17** | **12/12 12:00–17:00** | `A03`,`A04`,`A08`,`A09` first_open lúc12:00; `E04` reopen12:00; `E06` click **sau open** lúc12:00; `E03` reopen16:00; `A07` first_open17:00. |
| **T18** | **12/12 18:00** | Source snapshot: Android **12 first_open** và **8 existing-user reopens**; Play Store report riêng **15 installs**. `A08` click chưa ingest. |
| **T19** | **13/12 08:00** | Provisional v1 Android acquisition: **6 paid eligible, 6 unattributed/not yet observed**; reengagement **5 credited, 3 uncredited** theo dữ kiện có. |
| **T20** | **13/12 12:00** | Finance cung cấp spend acquisition `C_SEARCH=90`, `C_SOC=120`, `C_VIDEO=80` USD. Không lấy provisional6 làm final CPI mà không ghi `as_of`. |
| **T21** | **14/12 10:00** | Apple aggregate endpoint giả định nhận/verify **50 first-window deliveries** (36 winning unique, 9 nonwinning unique, 2 invalid, 3 duplicates). |
| **T22** | **15/12 10:00** | Warehouse nhận **A08 click muộn** và backfill event time 05/12; Apple endpoint nhận thêm **29 later-window deliveries** (18 second, 9 third, 2 duplicates). |
| **T23** | **15/12 13:00** | Final-as-of fixture: Android acquisition **7 paid, 5 unattributed**, reengagement **5 credited, 3 uncredited**; Apple **79 raw transmissions**, **63 unique winning postbacks across windows** chứ không là 63 installs. |

### Số đếm diễn biến theo snapshot

| Báo cáo | 13/12 08:00 `PROVISIONAL` | 15/12 13:00 `BACKFILLED` |
|---|---:|---:|
| Android observed `first_open` | **12** | **12** |
| Android v1 paid credited first_opens | **6** | **7** |
| Android v1 not credited/unattributed | **6** | **5** |
| Android existing-user qualified reopens | **8** | **8** |
| Android v1 paid credited reengagement | **5** | **5** |
| Play Store installations (separate reported total) | **15** | **15** |
| iOS first+later signed postbacks | **Chưa đủ evidence** | **Phân loại 79 deliveries theo fixture** |

**Không** coi 6→7 paid là chiến dịch tạo thêm một user vào ngày 15/12. **A08 first_open đã có ngày 12/12**; chỉ touchpoint chứng thực được nạp trễ, dẫn tới **thay đổi credit sau backfill**. Số first_open không đổi.

## 44. Thực hành 40 câu: cửa sổ, tính tín dụng và iOS postback

Trước khi mở lời giải ở mục 45, dùng đúng dữ kiện **42–43** và định nghĩa trước đó. Đối với mọi phép tính, ghi **đơn vị đo, rule version, event-time và `as_of`**. Không tự thêm một touchpoint hoặc người dùng ẩn để lấp số.

### A. Phân biệt tín hiệu và cửa sổ (câu 1–10)

1. Phân biệt Store install, SDK first_open, paid attributed acquisition và reengagement, cho ví dụ một trường hợp các số khác nhau.
2. Nêu **4 loại cửa sổ** cần phân biệt: click/view lookback, post-install key-event, Apple conversion-value windows và postback delivery delay.
3. Quy tắc Android v1 cho acquisition là gì? Rule click/view có tính **đúng biên** không, thứ tự ưu tiên ra sao?
4. GA4 acquisition `first_open` lookback mặc định là bao nhiêu? Những key events khác là bao nhiêu? Chúng có đổi tự động custom v1 không?
5. Google Play Install Referrer cung cấp dữ kiện nào, tồn tại bao lâu, và vì sao không được gọi lặp mỗi lần app resume?
6. A01 (click10/12 08→open12/12 08) có eligible không? Chênh lệch bao lâu?
7. A02 và A09 cùng bị loại vì sao; khác biệt giữa 11d và 7d+1m chứng minh điều gì?
8. A03 và A04 đều view từ C_VIDEO; vì sao một hàng eligible và một hàng không?
9. A05 có hai clicks hợp lệ; campaign nào thắng? A10 click sau first_open có được credit không?
10. A06 qua ngày23:50→00:10 và A08 đúng biên7d: xử lý timestamp/ingest thế nào?

### B. Android acquisition, reengagement và CPI (câu 11–20)

11. Liệt kê 12 A-ID vào ba nhóm **click credited / view credited / unattributed** tại **15/12 13:00**.
12. Tính số paid acquisition credited và số không credit; phần trăm của 12 first_open theo v1.
13. Phân bổ credited first_open theo campaign C_SEARCH, C_SOC, C_VIDEO (kể cả click và view).
14. Với spends 90/120/80 USD, tính attributed CPI theo từng campaign và CPI toàn nhóm paid7.
15. Vì sao không thể dùng 15 Play reported installs trừ 12 first_open để kết luận 3 organic installs?
16. Ở snapshot **13/12 08:00**, vì sao paid credit chỉ 6? Cần ghi label nào cho A08?
17. Nếu đổi riêng **click lookback acquisition từ7d sang30d** nhưng giữ các rule khác, những A-ID nào mới eligible? Tổng paid credit là bao nhiêu?
18. Liệt kê E01–E08 thành click credited, view credited, uncredited theo **reengagement v1**.
19. Tính paid credited reengagement trên 8 qualified opens; bao nhiêu %? Có cộng 5 này vào installs không?
20. Vì sao E03/E08 view có thể credited trong custom Android fixture nhưng **không** được suy thành iOS AAK reengagement postbacks?

### C. Apple AdAttributionKit, window và giới hạn riêng tư (câu 21–30)

21. Apple AAK click→install và view→install windows bao nhiêu, có re-engagement từ view-through không?
22. Apple AAK ba conversion-value windows là gì, delay ngẫu nhiên sau từng window là bao nhiêu?
23. Vì sao `postback_received_at` không bằng `install_at`, và vì sao first/second/third postbacks không là ba installs?
24. Trong 50 first-window transmissions, có bao nhiêu verified unique winning, nonwinning, invalid và duplicate? Cộng lại.
25. 36 first winning gồm bao nhiêu `download`, `redownload`, `reengagement`? Trong đó có thể gọi bao nhiêu *observed download-type winning first-postbacks*?
26. Cộng 29 later-window deliveries với 50 first để được bao nhiêu raw transmissions? Kiểm lại các thành phần.
27. Tính **verified unique winning postbacks trên cả ba windows** và giải thích vì sao số đó không là unique installs.
28. Source detail visible22/36 chiếm bao nhiêu %, suppressed14/36 bao nhiêu %? Có được gán 14 hàng này là organic không?
29. `did-win=false` và JWS invalid phải xử lý thế nào? Apple Ads AdServices token có thể dùng để tự nối chúng thành users không?
30. Nếu app không nhận AAK reengagement postback dù Universal Link có `AdAttributionKitReengagementOpen`, có chắc là lỗi SDK/không có user reengagement không?

### D. Diễn giải dashboard và privacy/decision (câu 31–40)

31. Vẽ flow dữ liệu từ ad/referrer/Apple postbacks → verification → ledger → aggregate/report có `as_of`.
32. Nêu ít nhất 16 ca `AT-xx` cần chạy trước khi tin dashboard đa nền tảng (bao gồm Apple JWS/ATT và Android windows).
33. Viết mẫu bảng `conversion_type`, `metric_name`, `unit`, `source`, `time_window`, `as_of` cho Android7 và Apple36.
34. Nếu một người dùng từ chối ATT, có thể dùng hashed email, IDFV hay fingerprint để nối ad interaction từ app khác không?
35. Vì sao Android Privacy Sandbox Attribution Reporting và Firebase Dynamic Links cũ không nên được mặc định chọn như giải pháp mới năm 2026?
36. Một dashboard dùng `postback count / store installs` làm conversion rate sẽ sai ở đâu? Nếu muốn đo incrementality cần phương pháp nào?
37. Nêu ít nhất **5 giả thuyết** giải thích chênh lệch Play15 vs first_open12 hoặc GA4/MMP numbers mà không tự bịa dữ kiện.
38. Chỉ ra ba dạng `UNKNOWN` trong fixture mà không thể suy từ dữ liệu nguồn.
39. Nếu click A08 tới muộn, chỉ số nào phải backfill và số nào không đổi? Làm sao giữ lịch sử snapshot audit?
40. Kết luận marketing có thể và **không thể** quyết định gì dựa trên CPI custom7, iOS 63 postbacks và source-suppressed 14?

### Bài nộp

- Bảng **A01–A12** nêu `winning touch`, `time difference`, `eligible`, `reason`, `campaign`, `as_of`.
- Bảng **E01–E08** tương tự nhưng là **existing app users**, không count installs.
- Bảng 2 snapshots `13/12 08:00` và `15/12 13:00`; chỉ A08 credit được backfill.
- Bảng iOS **79 raw transmissions → winning unique first/later + nonwinning + invalid + duplicates**, nêu source suppression và cảnh báo multi-window counts.
- CPI calculation theo ngân sách Android đã cho với đơn vị USD/**custom attributed first_open**.
- Tối thiểu 16 mã AT-xx trong test plan có expected/actual hoặc `NOT_RUN`.
- Memo privacy giải thích ATT, hidden fields, immutable signed postbacks và giới hạn causal inference.

## 45. Đáp án tự đối chiếu: attribution credit không phải số người tăng thêm

<details>
<summary>Mở lời giải 40 câu của fixture GA-04 sau khi tự tính</summary>

### 45.1. Sự kiện, thời gian và giới hạn nền tảng (câu 1–10)

**1.** Store install là sự kiện Store/OS, `first_open` là event SDK quan sát app chạy, paid attributed acquisition là **credit theo rule cho event**, còn re-engagement là qualified reopen của người đã cài. Ví dụ Play15 installs nhưng chỉ có12 first_open được quan sát trong fixture; paid credit cuối7 trong12, không phải7/15 new users.

**2.** Click/view lookback tính touchpoint→conversion; post-install key-event window tính từ install/first_open→hành vi; Apple conversion-value windows 0–2/3–7/8–35 từ first launch; postback delivery delay là thời gian Apple gửi **sau** window. Đừng dùng delay như click window.

**3.** Android v1 acquisition: click7d, view24h, chọn **last eligible click** nếu có; không có click mới chọn **last eligible view**. Điều kiện `0≤delta≤W`, **đúng biên eligible**. Đây là custom fixture, không là GA4/AAK model mặc định.

**4.** GA4 acquisition `first_open` mặc định **30d**, có thể chọn7d; other key events mặc định **90d**, có thể đổi30/60d; engaged-view có default3d. Chúng **không** âm thầm thay v1 custom7d trong fixture.

**5.** Play Install Referrer có referral string, click/install begin client/server timestamps, version/Instant context khi có. Data available **90 ngày**, không đổi trừ reinstall, nên đọc/ghi nhận theo install context thay vì gọi lại mỗi lần Activity resume. Không dùng referrer làm proof paid credit nếu chưa kiểm rule.

**6.** A01: `12/12 08:00 −10/12 08:00 = 48 giờ =2 ngày`, trong7d, **eligible C_SEARCH click**.

**7.** A02 click cách11d, A09 cách7d+1phút đều ngoài7d; A09 kiểm đúng ranh giới **hơn7d chỉ 1 phút vẫn expired**, không làm tròn calendar date để đủ tư cách.

**8.** A03 view6h≤24h nên credited `C_VIDEO`; A04 view54h>24h nên không credited. View campaign có impression không tự bằng click campaign.

**9.** A05 hai clicks hợp lệ, `C_SOC 12/12 08:00` mới hơn `C_SEARCH 11/12 08:00`, nên **C_SOC** thắng. A10 first_open08:00 nhưng click09:00 ở tương lai, **FUTURE_TOUCH** không eligible.

**10.** A06 click11/12 23:50→open12/12 00:10 là **20 phút**, không một ngày; chuyển timestamps về UTC instants trước phép trừ. A08 click05/12 12:00→open12/12 12:00 =**đúng7d**, eligible theo v1 dù click chỉ ingest15/12, cần **backfill credit** mà không đổi event time.

### 45.2. Bảng kết quả Android acquisition A01–A12 (câu 11–17)

| ID | Delta thắng / tín hiệu | Quyết định cuối `15/12 13:00` | Campaign |
|---|---|---|---|
| **A01** | Click2d | **CLICK_CREDITED** | `C_SEARCH` |
| **A02** | Click11d | `WINDOW_EXPIRED` | — |
| **A03** | View6h | **VIEW_CREDITED** | `C_VIDEO` |
| **A04** | View54h | `WINDOW_EXPIRED` | — |
| **A05** | Newest click2h | **CLICK_CREDITED** | `C_SOC` |
| **A06** | Click20m | **CLICK_CREDITED** | `C_SEARCH` |
| **A07** | No touch | `NO_TOUCH` | — |
| **A08** | Click7d exactly | **CLICK_CREDITED** | `C_SEARCH` |
| **A09** | Click7d+1m | `WINDOW_EXPIRED` | — |
| **A10** | Click1h after open | `FUTURE_TOUCH` | — |
| **A11** | Click24h | **CLICK_CREDITED** | `C_VIDEO` |
| **A12** | View24h exactly | **VIEW_CREDITED** | `C_SOC` |

**11.** Click credited **A01,A05,A06,A08,A11** = **5**. View credited **A03,A12** = **2**. Unattributed **A02,A04,A07,A09,A10** = **5**. Tổng5+2+5=12.

**12.** Paid credited7/12 = **58,333%**, uncredited5/12 = **41,667%**. Trong 12 có5 clicks (41,667%) và2 views (16,667%). **Uncredited ≠ organic proved**.

**13.** Credited paid installs theo campaign:

| Campaign | Click-credited | View-credited | Tổng credited first_open |
|---|---:|---:|---:|
| **C_SEARCH** | A01,A06,A08 = **3** | 0 | **3** |
| **C_SOC** | A05 = **1** | A12 = **1** | **2** |
| **C_VIDEO** | A11 = **1** | A03 = **1** | **2** |
| **Tổng** | **5** | **2** | **7** |

**14.** CPI theo định nghĩa **USD spend / credited acquisition first_open** ở custom v1:

\[
CPI_{SEARCH}=90/3=\mathbf{30,00\ USD}.
\]

\[
CPI_{SOC}=120/2=\mathbf{60,00\ USD}.
\]

\[
CPI_{VIDEO}=80/2=\mathbf{40,00\ USD}.
\]

\[
CPI_{ALL}=(90+120+80)/7
=290/7\approx\mathbf{41,43\ USD}.
\]

Đây **không** phải verified cost per incremental install, không tính server account acquisition, không bao gồm iOS và không dùng để kết luận mối quan hệ nhân quả.

**15.** Play report15 vs app observed12 có chênh **3 sự kiện khác định nghĩa/coverage**; có thể có cài chưa mở, SDK/consent lag, ngày báo cáo, reinstall hoặc khác phạm vi. **Không đủ cơ sở gọi ba lượt organic**; 7 custom credited first_opens chỉ là credit trong12.

**16.** 13/12 08:00 chưa ingest click A08, nên A08 `NOT_YET_OBSERVED` và tạm nằm trong **uncredited6**, paid credit **6/12=50%**. Khi nhận click A08 ngày15/12, credit paid7/uncredited5; **first_open12 không tăng**.

**17.** Nếu click window v1 **7d→30d**, A02 (11d) và A09 (7d+1m) trở thành eligible `C_SOC` clicks. Paid credit từ7→**9/12 =75%**, uncredited từ5→**3/12=25%**; C_SOC credit từ2→4, Search3, Video2. **Không tạo hai installs mới**. Giữ spend không đổi, tổng modeled CPI mới `290/9≈32,22 USD`, nhưng thay đổi này chỉ do **rule**, không là tăng hiệu quả nhân quả.

### 45.3. Android re-engagement E01–E08 (câu 18–20)

| ID | Delta / loại | Quyết định theo Android custom reengagement v1 | Campaign |
|---|---|---|---|
| **E01** | Click1d | **CLICK_CREDITED** | C_SEARCH |
| **E02** | Click4d | `WINDOW_EXPIRED` | — |
| **E03** | View6h | **VIEW_CREDITED** | C_VIDEO |
| **E04** | No touch | `NO_TOUCH` | — |
| **E05** | Newest click2h | **CLICK_CREDITED** | C_SOC |
| **E06** | Click2h sau open | `FUTURE_TOUCH` | — |
| **E07** | Click3d đúng biên | **CLICK_CREDITED** | C_SEARCH |
| **E08** | View24h đúng biên | **VIEW_CREDITED** | C_SOC |

**18.** Click credited **E01,E05,E07** = **3**; view credited **E03,E08** = **2**; uncredited **E02,E04,E06** = **3**.

**19.** Credited reengagement **5/8=62,5%**, uncredited3/8=37,5%. Click3/8=37,5%; view2/8=25%. Campaign Search2, Social2, Video1. **Không cộng 5 vào 7 acquisition credited như “12 installs”**; hai cohort và loại event khác nhau.

**20.** Custom Android v1 cho phép view attribution đối với qualified reopens; Apple AdAttributionKit **không hỗ trợ view-through reengagement postbacks**. Không chuyển E03/E08 thành iOS winning postbacks.

### 45.4. iOS postbacks 79 transmissions (câu 21–30)

**21.** Apple AAK click→install **30 ngày**, view→install **24 giờ**. Re-engagement postbacks **chỉ phát sinh từ click/tap** chứ không từ view-through, theo supported OS/config.

**22.** Conversion-value windows từ first launch: **0–2,3–7,8–35 ngày**. Sau kết thúc/lock window, random delay: **24–48 giờ** first, **24–144 giờ** second và third. Đây là **delivery delay**, không phải click lookback.

**23.** `postback_received_at` xảy ra sau install/reengagement và conversion window/delay; một winning conversion có thể có thêm postback 2/3 để báo dữ liệu hành vi. Không đếm mỗi postback như một install hoặc unique user.

**24.** First-window arrivals:
- Verified unique winning **36**.
- Verified unique nonwinning **9**.
- Invalid signature **2**.
- Duplicate deliveries **3**.

Tổng `36+9+2+3=50` **raw transmissions**.

**25.** Trong 36 first winning: `download24`, `redownload6`, `reengagement6`. Có **24 observed winning first-postbacks loại `download`**, **không chứng minh 24 unique first-time users toàn bộ App Store** vì còn coverage/privacy/semantics của Apple.

**26.** Later-window: second18 + third9 + duplicate2 = **29 raw**. Tổng first50 + later29 = **79 raw transmissions**.

**27.** Verified unique **winning postbacks** qua ba windows `36+18+9=63`. **63 không phải 63 installs/users** vì loại conversions khác nhau (`redownload`, `reengagement`), các later-window là thêm postback dữ liệu và không có người dùng key hợp lệ để suy unique union. Không tự join Apple postbacks bằng IP/time.

**28.** Trong first winning36:
\[
\text{Source visible}=22/36\times100\approx\mathbf{61,111\%}.
\]
\[
\text{Source suppressed}=14/36\times100\approx\mathbf{38,889\%}.
\]

**Không** gán 14 hàng ẩn là organic, paid Search hay bất kỳ campaign cụ thể nào. Tier/source missingness không ngẫu nhiên.

**29.** Nonwinning9 `did-win=false` không thêm winning paid conversions, và 2 invalid signature **reject**. Apple Ads AdServices token là giải pháp attribution riêng cho Apple Ads, không là user identifier cho phép nối các AAK postbacks một cách tùy tiện.

**30.** Không. Một Universal Link có `AdAttributionKitReengagementOpen` chỉ chứng minh một đường mở do framework xử lý, không bảo đảm thiết bị đủ điều kiện tạo postback; còn conversion value updates, frequency limits, privacy/OS, delays và endpoint receipt. Nếu có app-side observation, ghi dưới **grained source riêng**, không tự phát `Apple winning reengagement postback`.

### 45.5. Nối báo cáo, privacy và quyết định kinh doanh (câu 31–40)

**31.** Flow chuẩn: ad-platform/Play referrer hoặc Apple-signed postback → consent/scope/source validation → timestamp normalization → Apple JWS signature/winning/dedup hoặc Android touch eligibility → immutable ledger → rule-version attributed credits → platform-native aggregates với `as_of`, missingness, maturity → dashboard/QA. Không có bước “gộp tất cả thành user ID”.

**32.** Ví dụ **30 ca ưu tiên**: `AT-01`,`AT-02`,`AT-05`,`AT-06`,`AT-11`,`AT-12`,`AT-13`,`AT-14`,`AT-15`,`AT-16`,`AT-17`,`AT-20`,`AT-27`,`AT-31`,`AT-34`,`AT-40`,`AT-43`,`AT-45`,`AT-49`,`AT-51`,`AT-53`,`AT-56`,`AT-57`,`AT-58`,`AT-63`,`AT-64`,`AT-69`,`AT-70`,`AT-75`,`AT-78`. Đây là **30 ca**, nhiều hơn mức tối thiểu 16; mọi ca chưa được chạy trong hệ thống thật ghi `NOT_RUN`, không được gọi PASS. Với app có ATT denied, signature tests/privacy là hard gates.

**33.** Bảng mẫu phải dùng **khác đơn vị**:

| Metric name | Source | Unit | Window | `as_of` |
|---|---|---|---|---|
| `v1_android_paid_acquisition_credit` | app-owned evidence/Android | **7 credited first_open events** | click7d/view24h; first_open12/12 | 15/12 13:00 UTC+7 |
| `ios_aak_verified_winning_first_postback` | Apple AAK | **36 verified unique first postbacks** | Apple window1 0–2d, multi historical cohorts | 15/12 13:00 UTC+7 |
| `ios_aak_verified_winning_all_window_postbacks` | Apple AAK | **63 verified unique winning postbacks** | Windows1+2+3, NOT installs | 15/12 13:00 UTC+7 |

**34.** Không dùng hashed email/IDFV/fingerprint để nối cross-company ads khi ATT bị từ chối; Apple cấm workaround theo mục đích tracking. User privacy/consent và legitimate first-party analytics cần tách khỏi advertising cross-app tracking.

**35.** Google đánh dấu Privacy Sandbox on Android deprecated từ17/10/2025; Firebase Dynamic Links deprecated và lịch sunset hiện có thông tin cập nhật khác nhau theo tài liệu/bản địa hóa. Trước khi xây mới cần xác minh trạng thái thực của provider, ưu tiên App Links/Universal Links cho routing và measurement provider hiện còn được hỗ trợ.

**36.** `postbacks / Store installs` trộn **denominators và units**: postbacks có winning/nonwinning, nhiều windows, reengagement và missingness; Store installs là một metric khác. Attribution credit là observational, không chứng minh **incremental lift**. Để đo tăng thêm có thể dùng randomized holdout/geo experiment hoặc causal design hợp lệ, với selection bias/confidence/consent review.

**37.** Ít nhất năm giả thuyết: (1) Store install chưa mở app; (2) first_open SDK offline/ingest lag; (3) user từ chối analytics hoặc tracker bị hạn chế; (4) reinstall/redownload semantics; (5) timezone/date basis khác; (6) install source ngoài Play/MDM; (7) MMP windows/model khác GA4; (8) fraud/referrer filtering; (9) App Store aggregate suppression và Apple postback delay. Chúng là **giả thuyết**, không tự coi là các nguyên nhân đã xác nhận của chênh3.

**38.** `UNKNOWN` trong fixture gồm: ba Store installs chênh với first_open không được phân loại organic, 14 source fields bị ẩn không gán campaign, 63 Apple winning postbacks không suy unique installs/users. Thêm nữa không suy được incremental effect của290 USD.

**39.** Event `A08 first_open` tại12/12 vẫn là một trong12, **không đổi**. Click event05/12 được nhận ngày15/12; phải backfill attribution credit tăng6→7 và unattributed giảm6→5, với `as_of`/rule version khác nhau. Không sửa snapshot13/12 đã lưu như thể nó biết trước thông tin.

**40.** Có thể mô tả custom credited first_opens7, CPI theo giả định `C_SEARCH30 USD, C_SOC60 USD, C_VIDEO40 USD, overall41,43 USD`, biết Apple first winning postbacks36 và all winning postbacks63 theo **loại đơn vị riêng**. **Không** được gọi các số là unique acquired users, organic split đầy đủ, ROI/ROAS nhân quả hoặc performance campaign cụ thể từ 14 source fields suppressed. Muốn đổi ngân sách cần thêm measurement maturity, fraud/privacy QA và thí nghiệm/đánh giá incrementality thích hợp.

### 45.6. Tổng hợp số cuối cùng để tự đối chiếu

| Khoản mục | Đáp số chuẩn | Phạm vi |
|---|---:|---|
| Android observed first_open | **12** | Acquisition cohort A |
| Android v1 click credited | **5** | A01,A05,A06,A08,A11 |
| Android v1 view credited | **2** | A03,A12 |
| Android v1 total credited | **7 (58,333%)** | Custom v1 |
| Android v1 unattributed | **5 (41,667%)** | Không mặc nhiên organic |
| Android earlier provisional credited | **6** | A08 chưa ingest |
| Android Play reported installs | **15** | Store report khác metric |
| Android existing-user reopens | **8** | Cohort E, không installs |
| Android reengagement credited | **5 (62,5%)** | Custom v1 |
| Spend acquisition | **290 USD** | Chỉ cohort A |
| Aggregate modeled CPI | **41,43 USD/credited first_open** | Không causal |
| iOS first-window raw deliveries | **50** | 36 win +9 nonwin +2 invalid +3 dup |
| iOS later-window raw deliveries | **29** | 18+9+2 dup |
| iOS raw total transmissions | **79** | Không là installs |
| iOS verified unique winning postbacks | **63** | Across windows, không users |
| iOS first-win source visible | **22/36=61,111%** | Remaining14 suppressed |
| iOS verified unique nonwinning | **9** | Không paid-win counts |
| iOS invalid signatures | **2** | Reject |
| iOS duplicate deliveries | **5** | Dedup |

**Một báo cáo tốt giải thích chính xác cái gì chưa biết; một báo cáo kém lấp các ô trống bằng “organic” và gọi tổng 79 là số người dùng mới.**

</details>

## 46. Kotlin: pure rule engine tính click/view eligibility theo event time

Ví dụ dưới đây dùng `java.time` để có instant rõ. Mã **không quyết định iOS postbacks**; nó chỉ áp chính sách **custom Android v1** của bài tập lên các touchpoints **đã được phép thu thập và đã validate**.

~~~kotlin
import java.time.Duration
import java.time.Instant

enum class TouchType { CLICK, VIEW }

data class ObservedTouch(
    val id: String,
    val campaign: String,
    val type: TouchType,
    val eventTime: Instant
)

enum class AttributionKind {
    CREDITED_CLICK,
    CREDITED_VIEW,
    UNATTRIBUTED
}

data class AttributionDecision(
    val kind: AttributionKind,
    val campaign: String?,
    val touchId: String?,
    val reason: String
)

data class AttributionWindows(
    val click: Duration,
    val view: Duration
) {
    companion object {
        val INSTALL_V1 = AttributionWindows(
            click = Duration.ofDays(7),
            view = Duration.ofHours(24)
        )
        val REENGAGE_V1 = AttributionWindows(
            click = Duration.ofDays(3),
            view = Duration.ofHours(24)
        )
    }
}

fun chooseEligibleTouch(
    conversionTime: Instant,
    touches: List<ObservedTouch>,
    windows: AttributionWindows
): AttributionDecision {
    fun eligible(t: ObservedTouch): Boolean {
        val lag = Duration.between(t.eventTime, conversionTime)
        if (lag.isNegative) return false
        val maxLag = when (t.type) {
            TouchType.CLICK -> windows.click
            TouchType.VIEW -> windows.view
        }
        // Boundary EXACT W is eligible in custom fixture v1.
        return lag <= maxLag
    }

    // Explicit stable tie-breaker (id) after newest event-time.
    val ordered = touches.filter(::eligible).sortedWith(
        compareByDescending<ObservedTouch> { it.eventTime }
            .thenBy { it.id }
    )

    val selected = ordered.firstOrNull {
        it.type == TouchType.CLICK
    } ?: ordered.firstOrNull { it.type == TouchType.VIEW }

    if (selected == null) {
        val reason = when {
            touches.isEmpty() -> "NO_TOUCH"
            touches.all { it.eventTime > conversionTime } ->
                "FUTURE_TOUCH"
            else -> "NO_ELIGIBLE_TOUCH"
        }
        return AttributionDecision(
            AttributionKind.UNATTRIBUTED,
            campaign = null,
            touchId = null,
            reason = reason
        )
    }

    return AttributionDecision(
        kind = when (selected.type) {
            TouchType.CLICK -> AttributionKind.CREDITED_CLICK
            TouchType.VIEW -> AttributionKind.CREDITED_VIEW
        },
        campaign = selected.campaign,
        touchId = selected.id,
        reason = "LAST_ELIGIBLE_${selected.type.name}"
    )
}
~~~

**Thành công của hàm này không chứng minh một campaign đã tạo tăng trưởng.** Nó không xác minh nguồn impression/click, không bảo vệ ATT/cross-company matching, không chống fraud, không xác minh Store install, không truy cập Google Ads hay Apple API. `ObservedTouch` chỉ được cấp từ data hợp lệ theo consent/ACL/policy.

### Vì sao không lấy dữ liệu receipt/ingest thay event time?

Ví dụ A08 touch:
- `eventTime = 2026-12-05T05:00:00Z` tương ứng 05/12 12:00 ICT.
- Conversion time `2026-12-12T05:00:00Z` tương ứng 12/12 12:00 ICT.
- `ingestedAt = 2026-12-15T03:00:00Z`, muộn 10 ngày so event, nhưng **không** là mốc quyết định eligibility.
- `Duration.between(eventTime, conversionTime)=7 days` → credited theo v1 **nếu có evidence tại snapshot as_of**.
- Snapshot trước khi ingest không có touchpoint → uncredited tạm thời.

Nếu có clock skew hoặc timestamps không đáng tin cậy, phải flag/cross-check server-side event data; không tùy tiện sửa timestamp để campaign được credit.

## 47. JUnit: kiểm biên, future touch, last click và re-engagement

~~~kotlin
import java.time.Instant
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class AttributionWindowPolicyTest {
    private fun t(
        id: String,
        campaign: String,
        kind: TouchType,
        isoUtc: String
    ) = ObservedTouch(
        id = id,
        campaign = campaign,
        type = kind,
        eventTime = Instant.parse(isoUtc)
    )

    @Test fun clickExactlySevenDaysIsEligible() {
        val result = chooseEligibleTouch(
            Instant.parse("2026-12-12T05:00:00Z"),
            listOf(t(
                "A08-touch", "C_SEARCH", TouchType.CLICK,
                "2026-12-05T05:00:00Z"
            )),
            AttributionWindows.INSTALL_V1
        )
        assertEquals(AttributionKind.CREDITED_CLICK, result.kind)
        assertEquals("C_SEARCH", result.campaign)
    }

    @Test fun clickSevenDaysPlusOneMinuteExpires() {
        val result = chooseEligibleTouch(
            Instant.parse("2026-12-12T05:00:00Z"),
            listOf(t(
                "A09-touch", "C_SOC", TouchType.CLICK,
                "2026-12-05T04:59:00Z"
            )),
            AttributionWindows.INSTALL_V1
        )
        assertEquals(AttributionKind.UNATTRIBUTED, result.kind)
    }

    @Test fun lastEligibleClickWins() {
        val result = chooseEligibleTouch(
            Instant.parse("2026-12-12T03:00:00Z"),
            listOf(
                t("a", "C_SEARCH", TouchType.CLICK,
                    "2026-12-11T01:00:00Z"),
                t("b", "C_SOC", TouchType.CLICK,
                    "2026-12-12T01:00:00Z")
            ),
            AttributionWindows.INSTALL_V1
        )
        assertEquals("C_SOC", result.campaign)
    }

    @Test fun futureClickDoesNotReceiveCredit() {
        val result = chooseEligibleTouch(
            Instant.parse("2026-12-12T01:00:00Z"),
            listOf(t(
                "A10-touch", "C_VIDEO", TouchType.CLICK,
                "2026-12-12T02:00:00Z"
            )),
            AttributionWindows.INSTALL_V1
        )
        assertEquals(AttributionKind.UNATTRIBUTED, result.kind)
        assertEquals("FUTURE_TOUCH", result.reason)
    }

    @Test fun viewExactlyTwentyFourHoursCounts() {
        val result = chooseEligibleTouch(
            Instant.parse("2026-12-12T03:00:00Z"),
            listOf(t(
                "A12-view", "C_SOC", TouchType.VIEW,
                "2026-12-11T03:00:00Z"
            )),
            AttributionWindows.INSTALL_V1
        )
        assertEquals(AttributionKind.CREDITED_VIEW, result.kind)
    }

    @Test fun reengagementClickExactlyThreeDaysCounts() {
        val result = chooseEligibleTouch(
            Instant.parse("2026-12-12T02:00:00Z"),
            listOf(t(
                "E07-click", "C_SEARCH", TouchType.CLICK,
                "2026-12-09T02:00:00Z"
            )),
            AttributionWindows.REENGAGE_V1
        )
        assertEquals(AttributionKind.CREDITED_CLICK, result.kind)
    }

    @Test fun missingClickBeforeIngestionIsTemporary() {
        val asOfBeforeLateIngestion = chooseEligibleTouch(
            Instant.parse("2026-12-12T05:00:00Z"),
            emptyList(),
            AttributionWindows.INSTALL_V1
        )
        assertEquals(
            AttributionKind.UNATTRIBUTED,
            asOfBeforeLateIngestion.kind
        )
        // After A08 arrives, rerun with original eventTime.
        val after = chooseEligibleTouch(
            Instant.parse("2026-12-12T05:00:00Z"),
            listOf(t(
                "A08-touch", "C_SEARCH", TouchType.CLICK,
                "2026-12-05T05:00:00Z"
            )),
            AttributionWindows.INSTALL_V1
        )
        assertEquals(AttributionKind.CREDITED_CLICK, after.kind)
    }

    @Test fun noTouchMustNotBeAutomaticallyOrganic() {
        val result = chooseEligibleTouch(
            Instant.parse("2026-12-12T10:00:00Z"),
            emptyList(),
            AttributionWindows.INSTALL_V1
        )
        assertEquals("NO_TOUCH", result.reason)
        assertNull(result.campaign)
    }
}
~~~

**Các tests này chưa được chạy trong repository thật.** Chúng không kiểm Play SDK kết nối thành công, ATT/privacy, ad network billing, signature postbacks hoặc data retention. Với sản phẩm thật cần property-based tests cho event ordering, millis/seconds units, daylight-saving timezone, duplicate/corrupt inputs và deliberate fraud.

## 48. SQL/warehouse: đếm đúng grain mà không tạo user graph

Một sơ đồ bảng **minh họa** cho immutable decisions:

~~~sql
-- Chỉ là schema/pseudocode SQL ANSI mang tính gợi ý;
-- data source phải validate consent/quality trước bước này.
CREATE TABLE attribution_decision (
    conversion_key VARCHAR(120) NOT NULL,
    policy_version VARCHAR(80) NOT NULL,
    platform VARCHAR(20) NOT NULL,
    conversion_type VARCHAR(40) NOT NULL,
    decision_kind VARCHAR(40) NOT NULL,
    campaign_id VARCHAR(80),
    event_time_utc TIMESTAMP NOT NULL,
    as_of_utc TIMESTAMP NOT NULL,
    PRIMARY KEY (conversion_key, policy_version, as_of_utc)
);

-- Một report snapshot: không cộng reengagement vào acquisition.
SELECT
    policy_version,
    platform,
    conversion_type,
    decision_kind,
    COUNT(*) AS conversion_decision_count
FROM attribution_decision
WHERE as_of_utc = TIMESTAMP '2026-12-15 06:00:00'
  AND platform = 'android'
  AND conversion_type = 'first_open'
GROUP BY
    policy_version, platform, conversion_type, decision_kind;
~~~

**Chú ý:** `2026-12-15 06:00 UTC` đúng **15/12 13:00 UTC+7**. Khóa table này chỉ mô hình hóa `conversion_key` theo phạm vi **nội bộ được phép**; không dùng Apple signed postback ID làm `conversion_key` để tạo user-level cross-company join. Nếu có nhiều as-of snapshots, đếm **đúng một snapshot** tại một thời điểm, không `COUNT(*)` tất cả revisions.

Một bảng **riêng cho Apple postback ledger**:

~~~sql
-- Fields/JWS verify và postback_id đều là dữ kiện
-- đã được verifier/ingest layer kiểm và chuẩn hóa.
SELECT
    window_index,
    did_win,
    conversion_type,
    COUNT(*) AS verified_unique_postbacks
FROM apple_postback_ledger
WHERE verification_status = 'VERIFIED'
  AND is_duplicate_delivery = FALSE
  AND received_at_utc <= TIMESTAMP '2026-12-15 06:00:00'
GROUP BY window_index, did_win, conversion_type;
~~~

**Không** lấy `COUNT(*)` trên cả ba windows rồi đặt tên `new_installs`. Khoảng Apple này có `redownload`, `reengagement`, nonwinning, nhiều windows và source suppression. Không nên lưu đủ fields nhạy cảm để tái dựng user khi framework đã cố ý không trả.

## 49. Thiết kế dashboard 4 bảng và cảnh báo thiếu dữ liệu

| Panel | Metric/ngữ nghĩa | Trạng thái cần hiển thị |
|---|---|---|
| **Acquisition** | Play installs, app first_open, custom paid credits, uncredited, campaign CPI | Source/unit/policy/as_of |
| **Re-engagement** | Existing-user qualified opens, click/view credits, uncredited | Separate cohort, no install mix |
| **Apple privacy postbacks** | Raw deliveries, verified winning/nonwinning, invalid, duplicates, windows1–3, source tiers | `PROVISIONAL`, suppressed share, maturity |
| **Data quality/privacy** | Consent/SDK coverage, click future/expired, late arrivals, invalid JWS, redaction, deletion status | Alerts, owner, evidence IDs |

### Ví dụ bảng điều hành ở `as_of=15/12/2026 13:00 UTC+7`

| Phạm vi | Chỉ số | Kết quả, đơn vị |
|---|---|---:|
| Android Play Store riêng | Reported installs | **15 installations** |
| Android app-owned SDK | Observed first_open | **12 events** |
| Android custom v1 | Paid credited acquisition | **7 first_open credits** |
| Android custom v1 | Uncredited acquisition | **5 first_open events** |
| Android custom v1 | Modeled campaign CPI | **41,43 USD/credited first_open** |
| Android existing-user cohort | Qualified reopens | **8 events** |
| Android existing-user custom v1 | Paid credited reengagement | **5 open credits** |
| Apple AAK historical aggregate | Raw HTTP/postback deliveries | **79 transmissions** |
| Apple AAK verified | Winning first-postbacks | **36 verified unique postbacks** |
| Apple AAK verified | Winning postbacks across windows | **63 verified unique postbacks** |
| Apple AAK first winning | Source suppressed | **14/36 =38,889%** |
| Apple AAK verified | Nonwinning unique | **9 postbacks** |
| Apple AAK rejected/dedup | Invalid + duplicates | **2 invalid +5 duplicates** |

**Tuyệt đối không có hàng `Android+iOS total new users=7+63`**. Muốn so cùng cấp độ cần chọn metric thực sự tương thích và quan sát được, thuyết minh missingness, maturity, exposure/retention và thiết kế thống kê.

### Cảnh báo chất lượng tối thiểu

- `SourceSuppressionHigh`: tỷ lệ Apple first-winning thiếu source fields cao, hạn chế campaign ranking.
- `LateTouchBackfill`: credit đổi sau as-of, giữ snapshots cũ để audit.
- `InvalidSignature`: Apple JWS bị từ chối, không trả credit.
- `OutOfWindow`: click/view ngoài policy v1, đừng force-attribute.
- `ImpossibleOrder`: touch sau conversion.
- `ConsentCoverageUnknown`: không dùng absent events như chứng minh không có chuyển đổi.
- `MetricGrainMismatch`: dashboard cố cộng postbacks với first_opens.
- `AttributionPolicyChanged`: label break-in-series và re-run comparison cùng rule.

## 50. Checklist Android và Google Play: đo attribution nhưng không lạm dụng tín hiệu

### Cài đặt, referrer và conversion event

- [ ] Ghi rõ `packageName`, channel Google Play/MDM/sideload và version của ứng dụng; không giả mọi máy có Play Store.
- [ ] Nếu dùng Play Install Referrer, dựa trên **official client library** đúng version, xử lý callback `OK/FEATURE_NOT_SUPPORTED/SERVICE_UNAVAILABLE`.
- [ ] Ghi click/install begin **seconds** với UTC normalization; không nhầm milliseconds hoặc dùng local device clock mù quáng.
- [ ] Chỉ truy xuất referrer theo install lifecycle cần thiết; tài liệu Google nêu lifetime90d, không dùng event mỗi lần Activity resume.
- [ ] Đóng service connection và xử lý timeout/process death/retry bounded.
- [ ] Referral URL/UTMs được parse bằng allowlist, **không log raw PII/campaign links chứa token**.
- [ ] Phân biệt Store installation, SDK first_open, signup và backend first transaction.
- [ ] Reinstall có rule riêng; không gọi nó là “new person” chỉ vì app instance reset.
- [ ] `first_open` được SDK quản lý theo semantics, không log lặp khi Activity recreate.
- [ ] Với App Links, domain association được kiểm, deep link an toàn và server resource authz.
- [ ] Không tự tạo paid reengagement từ Home Screen launch, push open hoặc mọi `onResume`.
- [ ] Ghi event ID/ingestion metadata cho retry idempotent theo retention hợp lệ.

### Conversion rules và nguồn chiến dịch

- [ ] Document GA4 property lookback/effective date, Google Ads conversion action windows và partner MMP settings.
- [ ] Cửa sổ click/view/reengagement của custom model phải ghi rõ **rule version** và biên.
- [ ] `touch_time > conversion_time` được loại/flag; kiểm clock skew.
- [ ] Last eligible click/touch precedence được kiểm trong test có hai campaigns.
- [ ] Nhóm `NO_TOUCH/WINDOW_EXPIRED/FUTURE_TOUCH/UNKNOWN` được giữ, không auto organic.
- [ ] Chỉ dùng timestamps được tin cậy và consent scope hợp pháp; không ghép IDs từ các apps khác công ty nếu không có phép.
- [ ] Cảnh giác click spam/referrer spoofing, kiểm campaign spend/click logs được quyền truy cập.
- [ ] SDK first_open có thể offline hoặc đến muộn; warehouse backfill đúng event time.
- [ ] Mọi report phải phân biệt install credit với reengagement credit.
- [ ] CPI được chú thích **USD per credited first_open**, không gọi là causal new-user acquisition.

### QA ngoài synthetic fixture

- [ ] Test actual Play device, installer; TestFlight không thay Android release QA.
- [ ] Test A01/A02/A08/A09/A10/ A12 với window boundary và time zone.
- [ ] Test E01/E02/E05/E06/E07/E08 là existing-user opens, không làm tăng Store install counts.
- [ ] Test app link khi app foreground, background, cold start và login A/B.
- [ ] Test reinstall, no Play Store, offline install, SDK events delayed.
- [ ] Test campaign UTMs malformed, long/referrer URLs có PII, same event duplicate.
- [ ] Check dashboard active time-window `as_of` trước/sau late-arriving touch.
- [ ] Không gọi nội dung code đào tạo này là Gradle/project tests đã chạy.
- [ ] Nếu có Android Privacy Sandbox legacy attribution code, kiểm trạng thái deprecated và phương án migration.
- [ ] Nếu có Firebase Dynamic Links cũ, kiểm thông báo shutdown mới nhất và chuyển App Links/Universal Links phù hợp.

## 51. Checklist iOS và Apple: postback đúng chữ ký, đúng window và đúng quyền

### AdAttributionKit/SKAdNetwork/AdServices

- [ ] Phân biệt AdAttributionKit với SKAdNetwork theo OS/ad network/framework version.
- [ ] Xác minh AAK supported OS iOS/iPadOS17.4+; reengagement link OS iOS18+ theo Apple.
- [ ] AAK click→install30d, view→install24h được hiểu **khác conversion-value windows**.
- [ ] Re-engagement postback Apple **click-only**, không đưa Android custom view logic sang.
- [ ] Đọc/hiểu conversion-value first-update windows install60d/reengagement2d, không gọi là ad lookback.
- [ ] Khi đo reengagement qua Universal Link, kiểm `AdAttributionKitReengagementOpen` và khả năng thiếu postback do limits.
- [ ] App cập nhật conversion values theo từng eligible window, không gắn user IDs vào postback.
- [ ] Windows 0–2/3–7/8–35 ngày và random postback delays được đưa vào reporting maturity.
- [ ] Nếu enable developer copies, cấu hình `AttributionCopyEndpoint` và ACL endpoint đúng.
- [ ] **Verify Apple JWS production key**, kiểm env, signed ID, expected app IDs.
- [ ] Không ghi credit cho JWS invalid; dev-mode/test postbacks phải bị chặn khỏi production.
- [ ] Dedup deliveries theo postback ID; phân biệt postback windows và conversion types.
- [ ] `did-win=false` lưu riêng, không cộng thành winning installs.
- [ ] `download`, `redownload`, `reengagement` có chỉ số riêng, không giả new users.
- [ ] Tier/crowd anonymity làm source fields bị rút hoặc ẩn; bucket `SUPPRESSED` vẫn giữ nguyên.
- [ ] Không cộng window2+3 làm new installs; không ghép postbacks thành user bằng IP/time/fingerprint.
- [ ] Apple Ads AdServices token/REST API có ACL riêng, không là identity matching key với AAK.
- [ ] Test Apple Developer Mode postbacks đúng key/env; không suy test latency là production delay.

### ATT, privacy và phân tích

- [ ] Nếu tracking theo định nghĩa Apple áp dụng, đã có ATT permission và app privacy disclosures đúng mục đích.
- [ ] Với ATT denied, **không** dùng hashed email/phone, IP, IDFV hoặc fingerprint để bypass.
- [ ] Không buộc user đồng ý tracking để mở chức năng không phụ thuộc tracking.
- [ ] Review privacy manifests và SDKs liên quan quảng cáo/analytics.
- [ ] Đối chiếu consent/diagnostic coverage, country/publisher/source redaction, aggregate tiers.
- [ ] Tránh source×country×date×device drill-down đủ chi tiết để suy một cá nhân.
- [ ] App Universal Links kiểm domain, app state, account authorization; URI không ghi token vào analytics.
- [ ] Không lấy Store downloads, AAK postbacks và AdServices attributions cộng làm unique new users.
- [ ] `as_of`, maturity và signed postback invalid/late rates có trên dashboard.
- [ ] Không gán 14 suppressed first-winning fields về organic hay bất kỳ campaign cụ thể nào.
- [ ] Thay đổi attribution mappings hoặc postback schema phải có version và canary tests.

## 52. Checklist dữ liệu, QA và vận hành báo cáo tăng trưởng

### Hợp đồng đo và kế toán số liệu

- [ ] Mỗi report có **metric name, event definition, unit, source, cohort, date basis, timezone, window policy, as_of**.
- [ ] `Android Store install`, `Android first_open`, `iOS AAK postback`, `backend signup`, `re-engagement` là metric namespaces khác nhau.
- [ ] Mỗi raw event có source trust level và event time, ingest time; không ghi đè timestamp lịch sử.
- [ ] Chỉ `JOIN` ở grain/identity scope được pháp luật, user consent và platform policy cho phép.
- [ ] Quyết định attribution được ghi cùng `policy_version`, tie-breaker và reason.
- [ ] Không dùng paid+unattributed=all organic+paid ở mọi nơi nếu missingness chưa quan sát.
- [ ] Hệ thống báo `data_suppressed`, `invalid`, `duplicate`, `future`, `expired`, `not_supported` riêng.
- [ ] Snapshot trước và sau late-event backfill được lưu cho audit.
- [ ] Có cutoff/watermark và maturity warning cho Apple postback windows; ngày hiện tại không được giả là final.
- [ ] CPI/CPA/ROAS denominator/cost currencies, refund/revenue definitions được chốt và review Finance.
- [ ] Chỉ dùng mô hình attribution để mô tả **observed credit**; causal incremental lift cần experiment/counterfactual.
- [ ] Không dùng một chỉ số unsupported/mixed-source để tự động cắt ngân sách lớn.
- [ ] Có người phê duyệt report hoặc thay đổi attribution rule, đặc biệt khi ảnh hưởng billing/incentives.

### Regression test tối thiểu

- [ ] A01–A12 ra đúng **5 clicks,2 views,5 uncredited** cuối khi rule v1.
- [ ] Provisional6/uncredited6, final7/uncredited5 do **A08 late click**; first_open12 không thay.
- [ ] E01–E08 ra đúng **3 clicks,2 views,3 uncredited**, không tăng install count.
- [ ] A02/A09 chỉ trở thành eligible khi **click window30d** trong giả định, không phải v1.
- [ ] Android spend/CPI: Search3/$30, Social2/$60, Video2/$40, aggregate7/$41,43.
- [ ] Apple first-window50 =36 win +9 nonwin +2 invalid +3 duplicates.
- [ ] Apple later-window29 =18+9 wins +2 duplicate deliveries.
- [ ] Apple raw79 =63 unique winning postbacks +9 unique nonwinning +2 invalid +5 duplicates.
- [ ] Apple first-win source suppressed14/36, visible22/36; không retro-fill source.
- [ ] `did-win=false` không tăng paid winning installs.
- [ ] Postback windows2/3 không cộng vào new installs.
- [ ] Invalid JWS không được ghi vào metric accepted.
- [ ] Test consent absent/ATT denied và privacy deletion workflow.
- [ ] Test Android Play Referrer no-Store/expired/permission/clock skew.
- [ ] Test reengagement link opens không có Apple postback do provider limits.
- [ ] Mọi case AT-xx chưa chạy trong hệ thống thực được ghi `NOT_RUN`.
- [ ] Phát hành dashboard thật cần QA policy/semantic/data privacy riêng; bài này **chỉ hoàn thành nội dung STEP4**, không chạy analytics queries trên dữ liệu người thật.

## 53. Phản mẫu khiến attribution sai hoặc vi phạm quyền riêng tư

| Phản mẫu | Vì sao sai | Cách sửa |
|---|---|---|
| “Store install = SDK first_open” | User chưa mở/SDK bị chặn | Tách nguồn/định nghĩa |
| “Mỗi first_open là một người mới” | Reinstall/data reset | Label app instance semantics |
| “Reengagement tăng số installs” | Existing app session khác acquisition | Hai conversion types |
| “Có referrer là paid install chắc chắn” | Referral string không xác minh billing/credit | Allowlist, policy, partner evidence |
| “Google Play Referrer lấy được cả iOS” | Platform-specific | Apple sources riêng |
| “Google Play Referrer là một ad click event stream” | Install-context API, 90d | Read once/retain scope |
| “Không có Play Referrer tức organic” | MDM/no Store/consent/data loss | UNKNOWN / unsupported |
| “GA4 default30d là rule custom7d” | Different source settings | Rule-version scope |
| “GA4 key event90d là lifetime Play referrer” | Different kinds of windows | Tách lookback/data TTL |
| “Click sau install vẫn được credit” | Impossible order | FUTURE_TOUCH |
| “7d+1m gần 7d nên nhận” | Boundary policy | Compare exact durations |
| “Qua ngày tính1d dù chỉ20min” | Calendar day vs elapsed | UTC instants |
| “Touch nhận muộn hết window” | Ingest time vs event time | Backfill event-time |
| “Report provisional phải chỉnh thẳng final không audit” | Lịch sử mất | `as_of` snapshots |
| “Window dài luôn tốt” | Lấy thêm non-incremental credit | Sensitivity/experiment |
| “Attribution = chứng minh quảng cáo tạo người dùng” | Correlation vs causal | Holdout/causal design |
| “Last click từ nguồn spam là thật” | Click flooding | Fraud defenses |
| “Một click/referrer có thể gán vô hạn conversions” | Semantics/limits | Conversion-scoped rule |
| “Mọi App Link open là paid reengagement” | App mở từ web/email/notification | Source context |
| “AAK hỗ trợ reengagement view-through” | Apple chỉ click | Framework-specific |
| “AAK 2-day first-update là 2-day click lookback” | Không phải loại window đó | Tách first-update vs touch |
| “AAK 3 windows nghĩa 3 installs” | Extra conversion-value postbacks | Count postbacks/window riêng |
| “63 winning postbacks =63 unique users” | Multi-window/mixed types/privacy | Report postback unit |
| “Nonwinning9 là 9 installs mới” | `did-win=false` | Not paid winning |
| “JWS invalid vẫn đếm vì HTTP200” | Có thể fake/replay | Verify before credit |
| “Duplicate delivery là conversion mới” | Retransmission | Idempotency |
| “Dev postback ký test key là production” | Environment mismatch | Separate keys |
| “Crowd anonymity ẩn source, suy campaign từ IP” | Privacy violation | Suppressed bucket |
| “Source missing = organic” | Redaction/eligibility/lag | Unknown source |
| “AdServices token là IDFA để join Apple” | Different API/privacy contract | Separate source |
| “ATT denied, dùng hashed email để match” | Bypass ATT tracking ban | Do not match |
| “IDFV có thể nối mọi hãng” | Limited vendor scope | Follow Apple rules |
| “Android Privacy Sandbox ARA chắc đang supported” | Google deprecated Oct2025 | Check current support |
| “Firebase Dynamic Links là mặc định cho dự án mới” | Deprecated/shutdown risk | App Links/Universal Links |
| “12 first_opens, Play15 =>3 organic” | Different metric/coverage | Investigation |
| “7 paid +5 reengagement =12 new installs” | Different cohorts | Separate rows |
| “79 HTTP transmissions=79 attributed downloads” | Signature/duplicates/windows | Ledger classification |
| “CPI $41,43 là cost mỗi incremental user” | Attribution not incrementality | Label modeled CPI |
| “Copy marketing campaign URL vào analytics log” | PII/tokens leak | Redact/allowlist |
| “Lưu referrer URL mãi vì lookback90d” | Window không cấp retention | Data governance |
| “Không có crash/telemetry = không có users” | Offline/consent/missingness | Coverage status |
| “Chỉ tính campaign nào đủ crowd threshold” | Missing-not-at-random bias | Report suppression share |
| “Để số khớp, tạo device graph từ postbacks” | Deliberate privacy limitation | Aggregate only |
| “Gộp installs iOS/Android trên row user ID tự tạo” | Cross-platform join unsupported | Platform-native grain |
| “Khóa dashboard khi chưa biết mọi nguồn” | Không cần perfect data | Publish provisional có caveats |

**Một attribution dashboard đáng tin cậy có thể chứa nhiều hàng `UNKNOWN`, nhưng không được chứa dữ kiện bịa ra để mọi tổng bằng nhau.**

## 54. Tài liệu tham khảo chính thức và giới hạn áp dụng

Các tài liệu dưới đây được đối chiếu theo nội dung hiện có **ngày 15/12/2026**. Cửa sổ, SDK, consent, product availability và attribution rules có thể thay đổi; trước vận hành thật phải kiểm **provider console/config, SDK version, quyền tài khoản, quốc gia và legal policy**. Số liệu GA-04 là fixture, không phải kết quả truy vấn.

### Android, Google Play, GA4 và Google Ads

- [Android Developers — Google Play Install Referrer](https://developer.android.com/google/play/installreferrer): referral string, click/install timestamps, Play Store requirements.
- [Android Developers — Play Install Referrer Client Library](https://developer.android.com/google/play/installreferrer/library): library version trong guide, `startConnection`, referrer details, dữ liệu90d và `endConnection`.
- [Android Developers — Android App Links](https://developer.android.com/training/app-links): domain/app link verification và deep link routing.
- [Google Analytics Help — Change key event lookback window](https://support.google.com/analytics/answer/16291704): `first_open`/`first_visit` mặc định30d, other key events90d, engaged-view3d.
- [Google Analytics Help — Select attribution settings](https://support.google.com/analytics/answer/10597962): attribution models, scopes, lookback.
- [Google Ads Help — About conversion windows](https://support.google.com/google-ads/answer/3123169/): click/view/engaged-view conversion windows.
- [Google Ads Help — About conversion windows for App campaigns](https://support.google.com/google-ads/answer/9829854): app-install, in-app action và re-engagement conversion windows.
- [Google Developers — Measure key events in mobile apps](https://developers.google.com/tag-platform/devguides/app-conversions): Google Analytics/Firebase and Google Ads mobile conversion measurement.
- [Google Analytics — Recommended events and campaign_details](https://developers.google.com/analytics/devguides/collection/protocol/ga4/reference/events): event parameters, campaign source/medium.
- [Google — Privacy Sandbox on Android](https://developers.google.com/admob/android/privacy/sandbox): tài liệu nêu **deprecated từ 17/10/2025**, không mặc định hỗ trợ xây mới.
- [Firebase — Dynamic Links Deprecation FAQ](https://firebase.google.com/support/dynamic-links-faq): service deprecated, migration; kiểm lại mốc sunset mới nhất vì trang bản địa hóa/SDK reference có thể khác.

### Apple: attribution, postbacks, re-engagement và quyền riêng tư

- [Apple Developer — AdAttributionKit](https://developer.apple.com/documentation/adattributionkit): overall framework, re-engagement và privacy-preserving attribution.
- [Apple — Receiving ad attributions and postbacks](https://developer.apple.com/documentation/adattributionkit/receiving-ad-attributions-and-postbacks): click30d/view24h, reengagement click-only, first-conversion update60d/2d, Universal Link iOS18+.
- [Apple — Receiving postbacks in multiple conversion windows](https://developer.apple.com/documentation/adattributionkit/receiving-postbacks-in-multiple-conversion-windows): 0–2/3–7/8–35, delay24–48h/24–144h, tier/lock.
- [Apple — Configuring an advertised app](https://developer.apple.com/documentation/adattributionkit/configuring-an-advertised-app): conversion value updates, `AttributionCopyEndpoint`.
- [Apple — Verifying a postback](https://developer.apple.com/documentation/adattributionkit/verifying-a-postback): Apple JWS signing env, unique postbacks, did-win.
- [Apple — Testing ad attributions with Developer Mode](https://developer.apple.com/documentation/adattributionkit/testing-ad-attributions-with-developer-mode): test delays và end-to-end postbacks.
- [Apple — Identifying conversion values with conversion tags](https://developer.apple.com/documentation/adattributionkit/conversion-tags): overlapping reengagement windows.
- [Apple Developer — SKAdNetwork](https://developer.apple.com/documentation/storekit/skadnetwork): legacy privacy-preserving install attribution.
- [Apple Developer — AdServices](https://developer.apple.com/documentation/adservices): Apple Ads token + server attribution data.
- [Apple Developer — App Tracking Transparency](https://developer.apple.com/documentation/apptrackingtransparency): tracking authorization.
- [Apple Developer — User Privacy and Data Use](https://developer.apple.com/support/user-privacy-and-data-use/): ATT IDFA rules, no hashed email/device fingerprint workaround.
- [Apple Developer — Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app): app/website routing and verification.

### Quy trình dữ liệu, đo tăng thêm và QA

- [Google Analytics Help — Attribution reports](https://support.google.com/analytics/answer/10596866): attribution credit, reports, conversion paths.
- [Google Ads Help — Optimizing conversion windows for App campaigns](https://support.google.com/google-ads/answer/9832641): dài/ngắn và nguy cơ credit organic conversions.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): storage/privacy/network security liên quan analytics SDK.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): kiểm SDK/logging, sensitive data.
- [Google SRE Workbook — Monitoring Distributed Systems](https://sre.google/workbook/monitoring/): chất lượng quan sát, delay và alerting.

**Giới hạn của tài liệu:** Các mã Kotlin, JUnit, SQL và bảng GA-04 chưa được chạy với Android, iOS hoặc Google/Apple provider. Phần kiểm thuật toán/structure là bài học STEP4, **chưa phải QA nội dung chuyên sâu STEP6 hay validation production**.

## 55. Kết luận

**Attribution trên di động là một hệ thống nhiều nguồn tín hiệu và nhiều mức quan sát, không phải một bảng cài đặt có thể ghép đủ thông tin từng người.** Khi thay đổi cửa sổ, mô hình credit hay nguồn dữ liệu, phải hiểu rõ mình đang đổi **cách quy công**, không tự tạo thêm người cài hoặc lượt quay lại.

Mười nguyên tắc cốt lõi:

1. **Tách Store install, SDK first_open, redownload, reengagement và key events** bằng định nghĩa/đơn vị.
2. **Dùng event time và đúng cửa sổ từng conversion type**, không dùng ingestion time để thay mốc eligibility.
3. **Gắn rule version, biên và priority rõ**; GA4/Ads/Apple không mặc nhiên dùng cùng custom model.
4. **Android Play Install Referrer có giá trị nhưng có giới hạn Store/90 ngày**, không chứng minh mọi paid conversion.
5. **Android App Links và Apple Universal Links định tuyến app**, không tự chứng minh paid ad reengagement.
6. **Apple AdAttributionKit có click/view install windows và reengagement click-only**, postbacks không phải user IDs.
7. **Apple windows 0–2/3–7/8–35 và random delivery delays** khiến báo cáo gần hiện tại chưa mature; postbacks2/3 không là installs mới.
8. **Xác minh JWS, `did-win`, duplicate và crowd-anonymity tiers**; bị ẩn thì ghi suppressed, không đoán.
9. **ATT và privacy policies cấm workaround fingerprint/hashed IDs**, và source coverage không thể ép thành 100%.
10. **Attribution credit khác incremental lift**; để quyết định ngân sách, kết hợp reporting quality với experiment/counterfactual phù hợp.

Trong **fixture GA-04**, 12 Android first_open có **7 paid credited (5 click +2 view)** và **5 unattributed** theo custom v1; spend290 USD cho **CPI modeled ≈41,43 USD/credited first_open**. Một A08 click tới muộn đã làm báo cáo từ **6 paid provisional lên7**, không làm tăng first_opens. Nhóm **8 existing-user reopens** độc lập có **5 credited reengagement**, **không được cộng vào cài mới**. Ở iOS, **79 raw postback transmissions** được đối soát thành **63 verified unique winning postbacks qua nhiều windows**, 9 unique nonwinning, 2 invalid và 5 duplicate deliveries; **14/36 winning first-postbacks không đủ source detail**, nên không phân bổ tự ý campaign hoặc suy 63 unique installs. Những kết quả này **chỉ thuộc dữ liệu đào tạo**, không là dashboard thật của Google hay Apple.

**Người phân tích đáng tin cậy không cố làm mọi con số khớp bằng cách đoán; họ có thể giải thích chính xác vì sao số khác, phần nào được quan sát, phần nào chưa thể biết và quyết định nào thật sự được phép rút ra.**







