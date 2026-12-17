# Gọi API và tải dữ liệu bằng cơ chế mạng phù hợp trong Unity

Một trò chơi Unity cần lấy **danh mục vật phẩm, nhiệm vụ hằng ngày và cấu hình sự kiện** từ máy chủ; khi người chơi bấm nhận thưởng, game phải gửi yêu cầu lên dịch vụ, còn lúc vào màn mới có thể phải tải **ảnh, âm thanh hoặc nội dung Addressables**. Nếu dùng chung một cách tải cho mọi trường hợp, game dễ gặp các lỗi: chặn giao diện vì đợi mạng, tải file lớn vào RAM, gửi thao tác nhận thưởng hai lần sau retry, mất dữ liệu khi mất kết nối hoặc để lộ khóa bí mật trong bản Player.

Bài thuộc chương **Dịch vụ và tích hợp** của module **GAME_UNITY**: phát triển và phát hành trò chơi với Scene, GameObject/prefab, C#/MonoBehaviour, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta học cách **chọn cơ chế mạng phù hợp, xây yêu cầu HTTP/JSON không chặn vòng render, xác minh dữ liệu, xử lý lỗi và quản lý vòng đời request**. Ví dụ dùng `UnityWebRequest` và một API giả định; người học không cần tài khoản dịch vụ thật để hiểu hoặc viết kiểm thử.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn **HTTP API, tải file/texture, Addressables/CDN hoặc kết nối realtime** theo loại dữ liệu.
2. Hiểu request/response, các phương thức HTTP, status code, HTTPS, headers và cách định nghĩa hợp đồng JSON cho Unity.
3. Dùng `UnityWebRequest` với **coroutine** để chờ mạng mà không khóa main thread; phân biệt với `async/await`.
4. Phân biệt `DownloadHandlerBuffer`, `DownloadHandlerFile`, `DownloadHandlerTexture` và tải AssetBundle/Addressables.
5. Kiểm JSON đầu vào, không tin dữ liệu từ server một cách mù quáng và không coi dữ liệu client là nguồn quyền lực.
6. Xử lý **timeout, retry có giới hạn, hủy request, 401/403/404/429/5xx, offline và cache**.
7. Xác định các khác biệt **Android, iOS, WebGL và desktop** liên quan TLS, CORS, quyền mạng và vòng đời app.
8. Kiểm thử parser/retry policy bằng NUnit, kiểm lifecycle bằng PlayMode và kiểm Player trên mạng chập chờn.

## 2. Chọn đúng cơ chế theo công việc

| Nhu cầu | Cơ chế phù hợp | Không nên dùng |
| --- | --- | --- |
| Lấy cấu hình sự kiện/danh mục JSON nhỏ | **HTTPS GET + UnityWebRequest**, JSON DTO. | Đồng bộ HTTP trên main thread hoặc tạo kết nối socket riêng. |
| Gửi thay đổi hồ sơ, lưu tiến trình server | **HTTPS POST/PUT/PATCH** với authentication và quy tắc idempotency. | Retry POST mù quáng, coi giá trị gửi từ client là luôn đúng. |
| Tải ảnh nhỏ từ URL có kiểm soát | `UnityWebRequestTexture.GetTexture`, quản lý `Texture2D` sau tải. | Đọc toàn bộ ảnh như chuỗi JSON hoặc tải đi tải lại mỗi frame. |
| Tải file lớn để lưu cục bộ | `UnityWebRequest` + `DownloadHandlerFile`, kiểm hash/size/version. | `DownloadHandlerBuffer` cho file hàng trăm MB. |
| Tải prefab/Scene/AssetBundle có dependency | **Addressables** hoặc AssetBundle pipeline được quản lý. | Tải bytes tùy ý rồi cố biến thành prefab bằng `JsonUtility`. |
| Đồng bộ vị trí người chơi theo thời gian thực | Networking stack thích hợp (Netcode/transport/realtime protocol). | HTTP GET liên tục mỗi frame để đồng bộ gameplay. |
| Push notification/analytics/purchase | SDK được nền tảng hoặc backend hỗ trợ và đã QA. | Tự gắn URL bí mật vào client rồi phát sự kiện không kiểm chứng. |

**Quy tắc lựa chọn:** REST/HTTP phù hợp dữ liệu theo yêu cầu, ít thay đổi hoặc chấp nhận độ trễ; file handler phù hợp nội dung lớn; Addressables phù hợp asset Unity có dependency, version/catalog; networking realtime phù hợp trạng thái phiên multiplayer cần latency thấp. Một game có thể dùng **nhiều cơ chế cùng lúc**, miễn quyền sở hữu và policy tải rõ ràng.

### 2.1. Vì sao không lấy `HttpClient` làm mặc định cho mọi Unity target?

`System.Net.Http.HttpClient` có thể phù hợp trong những ứng dụng .NET/Unity có runtime và platform hỗ trợ, nhưng cấu hình TLS, proxy, WebGL/browser restrictions, lifecycle và cách tương tác Unity main thread cần kiểm riêng. `UnityWebRequest` cung cấp đường dùng phổ biến **tương thích hệ nền tảng của Unity** và các download handler sẵn có. Không có nghĩa `UnityWebRequest` tự giải quyết CORS, security hoặc mọi kiểu download.

Với WebGL, browser thường quản lý network stack và enforce **same-origin policy/CORS**. Một request hoạt động trong Editor không bảo đảm chạy được trên trang web khác origin. Cần cấu hình server (không tìm cách vô hiệu hóa CORS từ C# client).

## 3. Hợp đồng API: xác định dữ liệu trước khi viết request

Ví dụ backend giả định cung cấp:

~~~http
GET /v1/catalog HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Nếu thành công:

~~~json
{
  "schemaVersion": 1,
  "items": [
    { "id": "potion_small", "displayName": "Bình hồi phục", "priceCoins": 25 },
    { "id": "training_sword", "displayName": "Kiếm tập luyện", "priceCoins": 100 }
  ]
}
~~~

Đây là **hợp đồng mẫu**, không phải endpoint thực tế; `api.example.com` là tên dùng để minh họa. Bản sản phẩm phải dùng endpoint do đội backend sở hữu, có TLS hợp lệ, thông tin quyền truy cập và phiên bản schema rõ ràng.

| Trường | Quy tắc giả định của bài | Vì sao cần |
| --- | --- | --- |
| `schemaVersion` | Phải bằng **1**. | Client không tự áp schema mới chưa hỗ trợ. |
| `items` | Có **1–100** phần tử. | Tránh danh sách bất thường/JSON quá lớn trong demo. |
| `id` | Không rỗng, duy nhất theo so sánh Ordinal. | Khóa ổn định để UI và logic tìm item. |
| `displayName` | Không rỗng, tối đa 80 ký tự. | Giảm dữ liệu sai định dạng và lỗi hiển thị. |
| `priceCoins` | Số nguyên **0–1.000.000**. | Ngăn giá âm/giá vượt vùng hiển thị demo. |

**Phân biệt dữ liệu hiển thị và dữ liệu đáng tin:** `priceCoins` từ catalog có thể giúp hiện giá trong UI, nhưng **server vẫn phải xác thực giá, số dư, tồn kho và quyền mua khi xử lý giao dịch**. Người chơi có thể sửa bản client hoặc request; không kiểm tra quyền sở hữu bằng cách chỉ tin DTO Unity.

### 3.1. Các phương thức HTTP cần nhớ

| Method | Dùng phổ biến | Retry khi mất mạng |
| --- | --- | --- |
| **GET** | Lấy tài nguyên, không làm thay đổi dữ liệu server theo semantics. | Thường có thể thử lại nếu đã đặt giới hạn và backoff. |
| **HEAD** | Lấy metadata/headers, không tải body. | Thường có thể thử lại. |
| **POST** | Tạo resource hoặc thực hiện action như nhận thưởng. | **Không tự retry** nếu chưa có idempotency key/contract server. |
| **PUT** | Đặt/cập nhật resource với định danh cụ thể. | Về nguyên tắc idempotent, nhưng cần xem authentication và contract. |
| **PATCH** | Cập nhật một phần. | Không mặc định idempotent. |
| **DELETE** | Xóa resource. | Semantics idempotent nhưng cần kiểm quyền và retry policy cụ thể. |

Một kết nối bị ngắt **sau khi server đã xử lý POST nhưng trước lúc client nhận response** là tình huống nguy hiểm: nếu client tự gửi POST lần hai, người dùng có thể bị cộng thưởng/thu tiền hai lần. Với giao dịch, dùng **request ID/idempotency key** được server kiểm soát và truy vấn trạng thái thay vì suy rằng timeout = server chưa thực hiện.

### 3.2. Status code không đồng nghĩa một nhóm lỗi duy nhất

| Status/tình huống | Diễn giải | Phản ứng UI/logic |
| --- | --- | --- |
| `200 OK` | Có dữ liệu được trả. | Parse và validate, chỉ áp sau khi pass. |
| `201 Created` | Tài nguyên tạo thành công. | Cập nhật theo response và request ID. |
| `204 No Content` | Thành công nhưng body trống. | Không chạy JSON parser đòi body. |
| `304 Not Modified` | Cache conditional GET còn mới. | Sử dụng cache đã xác minh, không parse body trống. |
| `400/422` | Request không hợp lệ. | Sửa dữ liệu client/contract; không retry hàng loạt. |
| `401 Unauthorized` | Token thiếu/hết hạn/không hợp lệ. | Login/refresh theo luồng bảo mật; không lặp refresh vô hạn. |
| `403 Forbidden` | Không có quyền. | Thông báo; không cố gửi lại token cũ liên tục. |
| `404 Not Found` | Resource không tồn tại. | Hiển thị fallback hoặc trạng thái không có dữ liệu. |
| `408 Request Timeout` | Timeout do server/proxy. | Có thể retry GET có backoff. |
| `429 Too Many Requests` | Bị giới hạn tốc độ. | Tôn trọng `Retry-After` nếu có; giảm tần suất request. |
| `500/502/503/504` | Lỗi server/gateway có thể tạm thời. | Retry GET giới hạn; nếu vẫn lỗi dùng offline/fallback. |
| Lỗi DNS/TLS/mất mạng | Không nhận HTTP response hợp lệ. | Dừng/hủy hợp lý, đưa UI về trạng thái offline, không đoán code. |

**HTTP status và `UnityWebRequest.Result` là hai thông tin khác nhau**: request có thể hoàn thành ở mức transport nhưng nhận `404` (thường được phân loại `ProtocolError`); `ConnectionError` có thể không có `responseCode` hữu ích. `304` của conditional GET cũng không nên coi như payload JSON bình thường.

## 4. Quy trình tải dữ liệu không chặn game loop

~~~text
Menu / Gameplay yêu cầu tải catalog
                 |
                 v
Kiểm URL, trạng thái đang tải và cache đang có
                 |
                 v
UnityWebRequest.SendWebRequest()
                 |
          +------+------+
          |             |
        Thành công     Lỗi / timeout / cancel
          |             |
          v             v
   Validate JSON      Phân loại lỗi:
          |           retry GET có hạn,
          v           offline cache, login,
   Apply dữ liệu      thông báo hoặc dừng
    lên game/UI         |
          |             |
          +------+------+
                 |
                 v
       Hủy / dispose request, dọn state
~~~

Một **coroutine** với `yield return request.SendWebRequest()` cho Unity tiếp tục frame loop trong khi request bất đồng bộ. Coroutine **không có nghĩa tự tạo thread mới cho mọi đoạn C#**: JSON parsing, cập nhật UI và callback sau khi request xong vẫn có thể chạy trên **main thread**. Nếu JSON quá lớn, parse đồng bộ cũng có thể làm giật frame dù thời gian download được chờ không chặn.

### 4.1. Coroutine hay `async/await`?

- **Coroutine:** phù hợp MonoBehaviour lifecycle, `UnityWebRequestAsyncOperation`, thứ tự loading của Scene và các đoạn cần chuyển qua frame. Dễ nhìn quá trình `yield return` trong code Unity truyền thống.
- **`async/await`:** phù hợp SDK/API cung cấp `Task`, orchestration hoặc ứng dụng đã chọn mô hình async; cần cẩn thận **SynchronizationContext, cancellation, exception handling và version Unity**.
- **Không nên dùng `Task.Run`** để đưa `Transform`/`GameObject`/`UnityWebRequest` tùy ý sang worker thread. Hầu hết Unity Engine API cần main thread; nhiệm vụ CPU thuần có thể offload theo API hợp lệ nhưng phải đưa kết quả trở lại luồng Unity trước khi chạm Scene.

Chọn **một mô hình chủ đạo theo dự án** và có đường cancel/cleanup. Bài viết dùng coroutine để minh họa vì không cần package async bổ sung.

## 5. Kiểm JSON độc lập trước khi hiển thị

`JsonUtility` phù hợp DTO có **public fields** và root là **JSON object**, nhưng có giới hạn so với các thư viện JSON tổng quát: không parse trực tiếp root array thành `List<T>`, không xử lý dictionary tùy ý và không tự validate schema nghiệp vụ. Những trường thiếu có thể nhận giá trị mặc định của kiểu C#. Vì vậy phải có **DTO và validator** riêng.

Tạo `CatalogData.cs` trong runtime assembly:

~~~csharp
using System;
using System.Collections.Generic;
using UnityEngine;

[Serializable]
public sealed class CatalogItemDto
{
    public string id;
    public string displayName;
    public int priceCoins;
}

[Serializable]
public sealed class CatalogDto
{
    public int schemaVersion;
    public CatalogItemDto[] items;
}

public static class CatalogCodec
{
    public static bool TryParse(
        string json, out CatalogDto catalog, out string error)
    {
        catalog = null;
        error = "";

        if (string.IsNullOrWhiteSpace(json) || json.Length > 131072)
        {
            error = "JSON trống hoặc vượt giới hạn demo 128 Ki ký tự.";
            return false;
        }

        CatalogDto candidate;
        try
        {
            candidate = JsonUtility.FromJson<CatalogDto>(json);
        }
        catch (Exception)
        {
            error = "JSON không parse được.";
            return false;
        }

        if (candidate == null || candidate.schemaVersion != 1)
        {
            error = "Schema catalog không được hỗ trợ.";
            return false;
        }

        if (candidate.items == null ||
            candidate.items.Length < 1 || candidate.items.Length > 100)
        {
            error = "Số item ngoài giới hạn 1..100.";
            return false;
        }

        var ids = new HashSet<string>(StringComparer.Ordinal);
        foreach (CatalogItemDto item in candidate.items)
        {
            if (item == null ||
                string.IsNullOrWhiteSpace(item.id) ||
                item.id.Length > 64 ||
                !ids.Add(item.id))
            {
                error = "ID item trống, trùng hoặc quá dài.";
                return false;
            }

            if (string.IsNullOrWhiteSpace(item.displayName) ||
                item.displayName.Length > 80 ||
                item.priceCoins < 0 || item.priceCoins > 1000000)
            {
                error = "Tên/giá item không hợp lệ.";
                return false;
            }
        }

        catalog = candidate;
        return true;
    }
}
~~~

**Cách dùng:** parser trả `false` thì **giữ danh sách cũ** (nếu có) và báo trạng thái lỗi; không áp nửa danh sách rồi mới phát hiện ID trùng. Để tránh nội dung xấu trong UI, các trường text vẫn phải được **hiển thị như văn bản**, không tự diễn giải thành markup tùy ý/URL/script.

**Giới hạn quan trọng:** `json.Length` là số đơn vị ký tự UTF-16, **không phải giới hạn số byte nhận từ mạng**; kiểm này chạy **sau** khi `DownloadHandlerBuffer` đã giữ response trong RAM. Với payload không tin cậy hoặc lớn, giới hạn kích thước ở **server/proxy**, dùng streaming handler hoặc cơ chế bảo vệ kích thước ở download layer. `JsonUtility` không phải schema validator đầy đủ; nếu format thay đổi, cần nâng version và thêm test tương thích.

## 6. Chọn điều kiện retry: chỉ thử lại khi có cơ sở

Trong ví dụ này, chỉ áp retry tự động cho **GET catalog**. Hàm thuần giúp kiểm quy tắc trước khi gắn với UnityWebRequest.

Tạo `HttpGetRetryPolicy.cs`:

~~~csharp
using UnityEngine.Networking;

public static class HttpGetRetryPolicy
{
    // retriesDone là số lần thử lại đã thực hiện,
    // maxRetries = 2 nghĩa là tối đa 3 attempts.
    public static bool ShouldRetry(
        UnityWebRequest.Result result,
        long responseCode,
        int retriesDone,
        int maxRetries)
    {
        if (retriesDone < 0 || maxRetries < 0 ||
            retriesDone >= maxRetries)
            return false;

        if (result == UnityWebRequest.Result.Success)
            return false;

        // Giới hạn số lần thử vì lỗi transport có thể bao gồm
        // DNS, proxy hoặc TLS configuration không thể tự sửa.
        if (result == UnityWebRequest.Result.ConnectionError)
            return true;

        if (result != UnityWebRequest.Result.ProtocolError)
            return false;

        // Không retry 401, 403, 404, lỗi JSON hay 429 ở
        // demo này: 429 cần Retry-After/server rate policy riêng.
        return responseCode == 408 ||
               responseCode == 500 ||
               responseCode == 502 ||
               responseCode == 503 ||
               responseCode == 504;
    }
}
~~~

**Vì sao không tự retry 429?** Một dịch vụ có thể yêu cầu chờ qua header `Retry-After` (số giây hoặc HTTP date). Retry nhanh vài lần trái hướng dẫn của server có thể làm tình trạng rate limiting tệ hơn. Trong hệ thống thật, đọc header, giới hạn thời gian chờ, có **jitter** để nhiều client không dồn cùng nhịp và cho phép người chơi hủy. Với lỗi xác thực, cần luồng login/token refresh chứ không áp cùng bộ retry GET chung.

Ngay cả `ConnectionError` cũng có thể là **lỗi certificate/TLS không thể hồi phục**; demo chỉ thử lại **tối đa hai lần** rồi dừng. Ở sản phẩm, phân loại connection failure chi tiết và không retry liên tục trên certificate/host configuration sai.

## 7. C#: gọi GET bằng `UnityWebRequest` có timeout và hủy

Tạo `CatalogApiClient.cs` và gắn lên GameObject `NetworkServices` trong Scene menu hoặc một service có lifetime do dự án quản lý. Script có **một request đang chạy tại một thời điểm**, retry GET có giới hạn và hủy khi component bị vô hiệu hóa. URL chỉ là ví dụ; **không thể dùng `api.example.com` như backend thật**.

~~~csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;

public sealed class CatalogApiClient : MonoBehaviour
{
    [SerializeField] private string catalogUrl =
        "https://api.example.com/v1/catalog";
    [SerializeField, Min(1)] private int timeoutSeconds = 12;

    public event Action<CatalogDto> CatalogLoaded;
    public event Action<string> CatalogFailed;

    private UnityWebRequest activeRequest;
    private bool loading;
    private int generation;

    public bool IsLoading => loading;

    public void RefreshCatalog()
    {
        if (!isActiveAndEnabled || loading)
            return; // Không bắn request trùng do bấm liên tục.

        if (!Uri.TryCreate(
                catalogUrl, UriKind.Absolute, out Uri uri) ||
            uri.Scheme != Uri.UriSchemeHttps)
        {
            CatalogFailed?.Invoke("Chỉ cho phép URL HTTPS hợp lệ.");
            return;
        }

        loading = true;
        int thisRun = ++generation;
        StartCoroutine(Fetch(thisRun));
    }

    private IEnumerator Fetch(int thisRun)
    {
        string lastError = "Không tải được danh mục.";

        for (int attempt = 0; attempt < 3; attempt++)
        {
            bool retry;

            using (UnityWebRequest request =
                UnityWebRequest.Get(catalogUrl))
            {
                activeRequest = request;
                request.timeout = Mathf.Max(1, timeoutSeconds);
                request.SetRequestHeader("Accept", "application/json");

                yield return request.SendWebRequest();
                activeRequest = null;

                if (thisRun != generation || !isActiveAndEnabled)
                {
                    // Không xóa cờ của request mới nếu component
                    // vừa disable rồi enable lại rất nhanh.
                    if (thisRun == generation)
                        loading = false;
                    yield break; // Bị cancel/chuyển Scene.
                }

                if (request.result == UnityWebRequest.Result.Success &&
                    request.responseCode == 200)
                {
                    string json = request.downloadHandler.text;
                    bool valid = CatalogCodec.TryParse(
                        json, out CatalogDto data, out string error);

                    loading = false;
                    if (valid)
                        CatalogLoaded?.Invoke(data);
                    else
                        CatalogFailed?.Invoke(
                            "Dữ liệu danh mục không hợp lệ: " + error);

                    yield break; // Parse lỗi thì không retry GET liên tục.
                }

                retry = HttpGetRetryPolicy.ShouldRetry(
                    request.result, request.responseCode,
                    retriesDone: attempt, maxRetries: 2);

                // Không log response body vì có thể chứa dữ liệu
                // người dùng hoặc token. Ghi loại lỗi và status.
                lastError = "GET catalog lỗi: HTTP " +
                    request.responseCode + ", " + request.result;
            }

            if (!retry)
                break;

            // Backoff đơn giản trong demo: 1 giây, rồi 2 giây.
            // Production cần jitter và tôn trọng Retry-After.
            yield return new WaitForSecondsRealtime(
                attempt == 0 ? 1f : 2f);

            if (thisRun != generation || !isActiveAndEnabled)
            {
                if (thisRun == generation)
                    loading = false;
                yield break;
            }
        }

        loading = false;
        CatalogFailed?.Invoke(lastError);
    }

    private void OnDisable()
    {
        // Khi menu/service biến mất, kết quả cũ không được
        // quay lại cập nhật UI của Scene đã bị unload.
        generation++;
        if (activeRequest != null)
            activeRequest.Abort();
        activeRequest = null;
        loading = false;
    }
}
~~~

### 7.1. Đọc từng quyết định quan trọng

| Chi tiết | Lý do |
| --- | --- |
| `Uri.TryCreate` + `https` | Từ chối URL sai scheme trong demo. **Chưa** thay thế allowlist host. |
| `isActiveAndEnabled` + `loading` | Không gửi 10 GET giống nhau khi người chơi nhấn Refresh liên tục. |
| `request.timeout` | Không để trạng thái loading vô hạn khi mạng không đáp ứng; ý nghĩa timeout có thể khác theo platform. |
| `yield return SendWebRequest()` | Không chặn frame loop chỉ vì đang đợi response. |
| `request.result` + `responseCode` | Phân loại transport, protocol và status; không parse body của lỗi HTTP như catalog. |
| `CatalogCodec.TryParse` | Chỉ phát dữ liệu đã đạt schema/rules ra gameplay/UI. |
| `generation` | Bỏ qua kết quả của request thuộc vòng đời cũ sau khi disable/hủy. |
| `Abort` và `using` | Cắt yêu cầu đang chạy, dispose request/download handler đúng vòng đời. |
| Retry tối đa 2 lần | GET idempotent; hạn chế request gây tải thêm, không lặp vô tận. |

**Giới hạn của ví dụ:** khi GameObject bị disable, Unity có thể dừng coroutine theo lifecycle; `OnDisable` vẫn phát `Abort` và tăng generation. Không chuyển service sang `DontDestroyOnLoad` mà không thay đổi chính sách ownership/event unsubscribe. Nếu UI subscribe `CatalogLoaded`/`CatalogFailed`, **UI phải unsubscribe khi disable/destroy** để service sống lâu không giữ reference sang Scene cũ.

Với một API của công ty, thêm **allowlist hostname**, environment separation (staging/production), max payload bytes ở lớp mạng, correlation/request ID và xử lý kết quả 304/caching theo contract. Không dùng riêng `Uri.Scheme == https` để khẳng định URL hoàn toàn an toàn, vì URL có thể hướng tới host không được ủy quyền hoặc redirect ngoài dự kiến.

### 7.2. Hiển thị trạng thái mà không khóa gameplay

UI nên có ba trạng thái rõ: **Loading** (spinner/nút Refresh được disable hợp lý), **Ready** (dữ liệu hợp lệ), **Offline/Retry** (giữ cache hợp lệ nếu có). Không xóa toàn bộ item đang hiện ngay khi bắt đầu refresh; nếu GET lỗi, vẫn có thể hiển thị cache kèm ghi chú “dữ liệu có thể cũ”.

Nếu đây là màn mua vật phẩm, thông tin cache có thể chỉ dùng để **xem**; nút mua phải gọi server kiểm tra lại giá và quyền giao dịch. Không dựa vào data offline để quyết định giao dịch thật.

## 8. Gửi JSON bằng POST: giữ quyền xử lý ở server

Giả sử game cần nhận thưởng hoàn thành nhiệm vụ. Client gửi **ID yêu cầu duy nhất** và ID nhiệm vụ:

~~~json
{
  "requestId": "a9c02d1d-83c4-4d77-8fd8-6d10f0ed4318",
  "missionId": "daily_win_03"
}
~~~

Backend phải kiểm **đã hoàn thành nhiệm vụ chưa, có quyền nhận không, requestId này đã xử lý chưa** và ghi giao dịch theo cách nguyên tử. Không nhận số tiền/vật phẩm thưởng do client tự gửi làm kết quả đáng tin.

Ví dụ cú pháp Unity để gửi body JSON; phần `onResponse`/auth/token refresh là trách nhiệm của service tích hợp thật:

~~~csharp
using System;
using System.Collections;
using System.Text;
using UnityEngine;
using UnityEngine.Networking;

[Serializable]
public sealed class ClaimRewardRequest
{
    public string requestId;
    public string missionId;
}

public sealed class RewardSubmitter : MonoBehaviour
{
    // Được gọi từ UI/controller đã có phiên đăng nhập hợp lệ.
    // Chỉ cho phép endpoint do game/backend kiểm soát.
    public IEnumerator Claim(
        string endpointHttps, string missionId,
        string accessToken)
    {
        var body = new ClaimRewardRequest
        {
            requestId = Guid.NewGuid().ToString("D"),
            missionId = missionId
        };

        byte[] payload = Encoding.UTF8.GetBytes(
            JsonUtility.ToJson(body));

        using (var request = new UnityWebRequest(
            endpointHttps, UnityWebRequest.kHttpVerbPOST))
        {
            request.uploadHandler = new UploadHandlerRaw(payload);
            request.downloadHandler = new DownloadHandlerBuffer();
            request.timeout = 15;
            request.SetRequestHeader(
                "Content-Type", "application/json");
            request.SetRequestHeader(
                "Accept", "application/json");
            request.SetRequestHeader(
                "Authorization", "Bearer " + accessToken);

            yield return request.SendWebRequest();

            if (request.result != UnityWebRequest.Result.Success)
            {
                // Không tự POST lại khi timeout: server có thể
                // đã cấp thưởng nhưng response không tới client.
                Debug.LogWarning(
                    "Claim cần đối chiếu trạng thái: HTTP " +
                    request.responseCode);
                yield break;
            }

            // Product: parse/validate response từ server và
            // đồng bộ lại trạng thái ví/số dư authoritative.
            Debug.Log("Claim request đã nhận response thành công.");
        }
    }
}
~~~

**Không lưu access token trong PlayerPrefs, source code, log hoặc URL query string.** Đoạn trên nhận token từ hệ đăng nhập và truyền qua header HTTPS để mô tả cú pháp, **chưa triển khai auth service hoàn chỉnh**. Các SDK auth cần cách lưu trữ an toàn theo platform, token ngắn hạn, refresh/revocation và điều kiện bảo vệ dữ liệu người dùng.

**Không retry POST bằng `Guid.NewGuid()` lần nữa:** đó là một yêu cầu giao dịch **khác**. Nếu backend hỗ trợ idempotency key, tạo request ID **một lần cho logical operation**, giữ nó tới khi biết trạng thái, gửi lại cùng ID theo contract và giới hạn retry. Dùng API trạng thái giao dịch để kiểm “đã cấp thưởng hay chưa” trước khi cho người chơi bấm lần tiếp.

## 9. Chọn `DownloadHandler` theo kích thước và loại nội dung

Không phải response nào cũng là JSON. Handler quyết định Unity nhận và giữ body dưới dạng nào.

| Handler / cơ chế | Nên dùng khi | Điều cần quản lý |
| --- | --- | --- |
| `DownloadHandlerBuffer` | JSON/chuỗi/bytes tương đối nhỏ, cần parse trong bộ nhớ. | Body ở RAM; xác thực schema và hạn mức payload. |
| `DownloadHandlerTexture` | Tải ảnh từ URL thành Texture2D. | Decode, texture/native/GPU memory, quyền sở hữu và hủy texture khi hết dùng. |
| `DownloadHandlerFile` | Ghi file tương đối lớn xuống vùng lưu trữ phù hợp. | Quyền ghi, dung lượng đĩa, file tải dở, hash/version và commit an toàn. |
| `DownloadHandlerAssetBundle` | Tải AssetBundle theo pipeline Unity được thiết kế. | Bundle hash/CRC, dependency, lifecycle và asset release. |
| **Addressables** | Prefab/Scene/asset phụ thuộc theo catalog và key. | Catalog version, dependencies, handle reference counts và remote content. |
| `DownloadHandlerScript` | Cần xử lý stream chunks hoặc quy định giới hạn byte trước khi nhận toàn bộ. | Tự viết logic streaming/buffer limit; kiểm trên platform target. |

**Không dùng `DownloadHandlerBuffer` cho file lớn chỉ vì dễ gọi `downloadHandler.data`:** thao tác này có thể làm game tăng managed/native memory và peak load. Với file lớn, stream ra file trước, xác minh metadata rồi mới đưa vào kho nội dung chính.

### 9.1. Tải texture nhỏ, tránh giữ texture không giới hạn

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.Networking;
using UnityEngine.UI;

public sealed class RemotePortrait : MonoBehaviour
{
    [SerializeField] private RawImage target;
    [SerializeField] private string portraitUrl =
        "https://cdn.example.com/portraits/hero.png";

    private Texture2D ownedTexture;

    private IEnumerator Start()
    {
        using (UnityWebRequest request =
            UnityWebRequestTexture.GetTexture(portraitUrl))
        {
            request.timeout = 15;
            yield return request.SendWebRequest();
            if (request.result != UnityWebRequest.Result.Success)
                yield break;

            Texture2D texture =
                DownloadHandlerTexture.GetContent(request);

            if (target == null)
            {
                Destroy(texture);
                yield break;
            }

            // Bỏ tham chiếu ảnh cũ trước khi hủy bản thuộc owner.
            target.texture = texture;
            if (ownedTexture != null)
                Destroy(ownedTexture);

            ownedTexture = texture;
        }
    }

    private void OnDestroy()
    {
        if (target != null && target.texture == ownedTexture)
            target.texture = null;

        if (ownedTexture != null)
            Destroy(ownedTexture);
    }
}
~~~

Ví dụ này sở hữu texture được tạo từ network cho đúng một UI target. **Không dùng `Destroy` với texture asset dùng chung** hoặc đang thuộc Addressables manager. Nếu UI bị hủy trong khi request đang chạy, cần một vòng đời hủy/cancel rõ ràng tương tự `CatalogApiClient`; code ảnh ngắn trên chỉ minh họa lựa chọn `DownloadHandlerTexture`, **chưa phải downloader production có retry/cancel/cache/giới hạn kích thước**.

Các ảnh tải trực tiếp từ URL không nhất thiết đi qua import settings như texture đã nhập trong Project. Kiểm GPU compression/memory và giới hạn kích thước ảnh được backend/CDN cấp; tải 100 avatar 4K vào cùng một danh sách UI có thể phá ngân sách RAM dù mỗi GET thành công.

### 9.2. File lớn: ghi vào staging trước khi sử dụng

Một luồng an toàn hơn việc đọc bytes hết vào RAM:

~~~text
HTTPS GET /content/level-A.dat
          |
          v
DownloadHandlerFile -> level-A.part
          |
          +--> lỗi/timeout: không dùng .part, dọn theo policy
          |
          v
Kiểm size, version, checksum/hash từ manifest đáng tin
          |
          v
Commit thành file chính bằng chính sách backup/atomic của platform
          |
          v
Đưa path/file hợp lệ cho hệ tải dữ liệu
~~~

Ví dụ dưới đây **chỉ tải và xác minh file staging**, chưa tự ghi đè file chính để tránh mất bản hợp lệ khi app bị dừng giữa đường. Tạo `VerifiedFileStaging.cs`:

~~~csharp
using System;
using System.Collections;
using System.IO;
using System.Security.Cryptography;
using UnityEngine;
using UnityEngine.Networking;

public sealed class VerifiedFileStaging : MonoBehaviour
{
    public IEnumerator DownloadToStaging(
        string httpsUrl,
        string expectedSha256Hex,
        long maxBytes,
        Action<string> onVerified,
        Action<string> onError)
    {
        if (!Uri.TryCreate(
                httpsUrl, UriKind.Absolute, out Uri uri) ||
            uri.Scheme != Uri.UriSchemeHttps ||
            string.IsNullOrWhiteSpace(expectedSha256Hex) ||
            expectedSha256Hex.Length != 64 ||
            maxBytes <= 0)
        {
            onError?.Invoke("URL, hash hoặc giới hạn file sai.");
            yield break;
        }

        string part = Path.Combine(
            Application.persistentDataPath, "content-download.part");

        try
        {
            Directory.CreateDirectory(
                Application.persistentDataPath);
            if (File.Exists(part))
                File.Delete(part);
        }
        catch (Exception e)
        {
            onError?.Invoke(
                "Không chuẩn bị được chỗ lưu: " +
                e.GetType().Name);
            yield break;
        }

        bool downloaded;
        long status;

        using (var request = new UnityWebRequest(
            httpsUrl, UnityWebRequest.kHttpVerbGET))
        {
            request.downloadHandler =
                new DownloadHandlerFile(part);
            request.timeout = 60;

            yield return request.SendWebRequest();
            downloaded =
                request.result == UnityWebRequest.Result.Success &&
                request.responseCode == 200;
            status = request.responseCode;
        }

        // Handler đã dispose trước khi xóa file, tránh lock
        // trên một số filesystem.
        if (!downloaded)
        {
            TryDelete(part);
            onError?.Invoke("Download lỗi: HTTP " + status);
            yield break;
        }

        bool valid = false;
        try
        {
            var info = new FileInfo(part);
            if (info.Length > 0 && info.Length <= maxBytes)
            {
                using (FileStream stream = File.OpenRead(part))
                using (SHA256 sha = SHA256.Create())
                {
                    byte[] digest = sha.ComputeHash(stream);
                    string actualHex = BitConverter.ToString(digest)
                        .Replace("-", "");

                    valid = string.Equals(
                        actualHex, expectedSha256Hex,
                        StringComparison.OrdinalIgnoreCase);
                }
            }
        }
        catch (Exception)
        {
            valid = false;
        }

        if (!valid)
        {
            TryDelete(part);
            onError?.Invoke("File quá lớn, rỗng hoặc sai checksum.");
            yield break;
        }

        // Chưa phải file chính: caller quyết định commit/backup.
        onVerified?.Invoke(part);
    }

    private static void TryDelete(string path)
    {
        try
        {
            if (File.Exists(path))
                File.Delete(path);
        }
        catch (IOException)
        {
            // Ghi log có kiểm soát; dọn sau trong sandbox riêng.
        }
    }
}
~~~

**Điều kiện để dùng code này đúng:**

- `expectedSha256Hex` phải đến từ **manifest đáng tin**, tải qua kênh đã xác thực. Checksum phát hiện sai dữ liệu; nếu đối tượng tấn công tự sửa được **cả file lẫn hash**, SHA-256 đơn thuần **không xác thực nguồn phát hành**.
- Dùng một tên `content-download.part` trong demo chỉ hỗ trợ **một download ở một thời điểm**. Production phải có staging path riêng, chống ghi chồng, giới hạn tổng dung lượng, hủy request và quản lý stale files.
- `DownloadHandlerFile` ghi file khi nhận dữ liệu; `maxBytes` trong ví dụ được kiểm **sau khi tải xong**, nên **chưa ngăn file lớn lấp đầy ổ đĩa**. Sản phẩm cần chặn trước/trong khi tải bằng metadata và streaming policy, cùng quota do backend/client đặt.
- Trong phiên bản sản phẩm, kết thúc bằng một **quy trình commit có backup/rollback** phù hợp OS/filesystem; không xóa bản tốt rồi `File.Move` bừa. Không giả định `File.Replace` luôn có cùng hỗ trợ trên Android/iOS/WebGL.
- `SHA256.ComputeHash(stream)` trong ví dụ chạy **đồng bộ trên main thread** sau download. Với file lớn, việc hash có thể gây spike: production nên hash theo chunks có giới hạn thời gian hoặc xử lý CPU thuần trên luồng hỗ trợ, rồi quay về main thread trước khi chạm Unity objects; vẫn phải giữ đúng quyền sở hữu stream.
- Xác minh `DownloadHandlerFile` và quyền lưu trữ trên target; WebGL có storage model riêng và giới hạn browser. `Application.persistentDataPath` không cho phép ghi tùy ý ngoài sandbox ứng dụng.
- Với file chứa nội dung Unity (prefab, mesh, texture bundle), nên ưu tiên **Addressables/AssetBundle workflow** thay vì tự diễn giải bytes không rõ nguồn.

### 9.3. Addressables: asset là graph phụ thuộc, không phải JSON string

Khi cần tải một prefab/Scene từ server, Addressables giúp tìm theo key/catalog, xử lý dependency và quy tắc release theo handle. Ví dụ ý tưởng:

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class RemoteIconOwner : MonoBehaviour
{
    private AsyncOperationHandle<Sprite> handle;
    private bool hasHandle;
    private Sprite icon;

    public IEnumerator LoadIcon(string addressKey)
    {
        if (hasHandle)
            yield break;

        handle = Addressables.LoadAssetAsync<Sprite>(addressKey);
        hasHandle = true;
        yield return handle;

        if (handle.Status == AsyncOperationStatus.Succeeded)
            icon = handle.Result;
        else
            Debug.LogWarning("Không lấy được icon theo key.");
    }

    private void OnDestroy()
    {
        icon = null;
        if (hasHandle)
        {
            Addressables.Release(handle);
            hasHandle = false;
        }
    }
}
~~~

**Phạm vi mẫu:** sở hữu một handle của một Sprite trong suốt lifetime của component. Nếu một UI object khác vẫn đang hiển thị Sprite đó, phải quản lý **owner/reference count đúng**, không release handle sớm. Khi tạo instance qua `Addressables.InstantiateAsync`, sử dụng cơ chế `Addressables.ReleaseInstance` phù hợp thay vì tùy tiện `Destroy` rồi quên handle. Một catalog Addressables không có nghĩa data API JSON cũng tự được cache/verify cùng cách.

## 10. Offline, cache, version và dữ liệu nhất quán

Không phải lúc nào người chơi cũng có mạng ổn định. Game cần phân biệt **“mở được màn xem dữ liệu cũ”** với **“thực hiện thao tác server-authoritative”**.

| Loại dữ liệu | Cho phép dùng cache offline? | Quy tắc cần xác nhận |
| --- | --- | --- |
| Danh mục chỉ để xem | **Có thể** | Có `schemaVersion`, tuổi cache và nhãn dữ liệu cũ. |
| Thông tin sự kiện hết hạn | Hạn chế | Cần thời điểm server và thời hạn hợp lệ; không tự kéo dài event. |
| Ảnh avatar/trang trí | Có thể | Dùng cache key/TTL/size quota và fallback. |
| Số dư, vật phẩm mua, phần thưởng | **Không được quyết định giao dịch từ cache** | Server xác thực kết quả cuối cùng khi online. |
| Asset bundle của một bản game | Có thể cache theo hash/catalog | Không trộn bundle cũ với script/material/shader version mới. |
| Token hoặc thông tin nhạy cảm | Không cache như dữ liệu công khai | Cần lưu trữ bảo mật riêng và chính sách hết hạn/xóa. |

### 10.1. Conditional GET với `ETag`

Khi endpoint hỗ trợ:

~~~http
GET /v1/catalog HTTP/1.1
Host: api.example.com
If-None-Match: "catalog-version-42"
Accept: application/json
~~~

- `200 OK`: có body mới; parse/validate toàn bộ, rồi cập nhật **body và ETag cùng một phiên bản**.
- `304 Not Modified`: dùng **bản cache đã tồn tại và hợp lệ**. Không mong có JSON body.
- Lỗi mạng: chỉ dùng stale cache nếu đó là dữ liệu **được phép offline**; UI báo offline/stale.
- Cache trống nhưng nhận `304`: coi như trạng thái bất thường, **không** hiện danh sách rỗng như thành công; thử unconditional GET theo policy.

**UnityWebRequest** có thể phân loại HTTP 304 là `ProtocolError` dù đó là phản hồi hợp lệ cho conditional GET. Vì vậy code dùng ETag phải **kiểm `responseCode == 304` trước khi áp logic lỗi HTTP chung**, và xác minh bản cache khớp endpoint, tài khoản/region và schema. Ví dụ `CatalogApiClient` phía trên **chưa gửi If-None-Match**, nên chưa cần xử lý 304 như một response thành công.

### 10.2. Cache đúng phạm vi và commit an toàn

Một cache catalog offline cần metadata tối thiểu:

~~~json
{
  "cacheSchema": 1,
  "accountScope": "public",
  "catalogSchema": 1,
  "etag": "catalog-version-42",
  "savedUtc": "2026-10-01T08:00:00Z",
  "body": "{\"schemaVersion\":1,\"items\":[{\"id\":\"potion_small\",\"displayName\":\"Bình hồi phục\",\"priceCoins\":25}]}"
}
~~~

Đây là **minh họa cấu trúc**, không phải cách khuyến khích lưu token hoặc hồ sơ riêng tư thành JSON công khai. Nếu dữ liệu gắn với tài khoản, cache key phải **tách account/session và environment**; xóa/invalidates đúng lúc logout/chuyển tài khoản. Không cache response của người A rồi hiển thị cho người B trên cùng thiết bị.

Quy trình ghi cache: parse/validate bản mới → ghi **file staging riêng** → flush/đóng handle → commit theo cơ chế backup phù hợp platform → khi app khởi động lại chỉ đọc file **đã xác minh**. Không ghi trực tiếp đè lên cache tốt khi mạng còn đang tải hoặc ứng dụng có thể bị OS kill.

### 10.3. Đổi Scene khi còn request đang chạy

Giả sử người chơi rời Shop, vào Battle trong lúc GET catalog vẫn chưa xong:

1. Nếu request thuộc riêng màn Shop, **Abort/Stop** và bỏ callback qua generation token; không update Text/UI đã bị destroy.
2. Nếu request thuộc service toàn game, giữ service trong một lifetime rõ, nhưng **unsubscribe** màn Shop khi disable và không giữ reference tới GameObject cũ.
3. Với request quan trọng như đồng bộ save, xác định rõ có được phép hủy khi thoát Scene hay phải hoàn thành theo lifecycle toàn ứng dụng.
4. Khi app vào background, có thể bị suspend/kill; **không giả định callback luôn được gọi**. Các thao tác phải có recovery/idempotency khi khởi động lại.

Để tránh flicker khi hai lần tải cùng dữ liệu hoàn tất đảo thứ tự, sử dụng request generation hoặc version/timestamp **được backend định nghĩa**. Response cũ không được ghi đè catalog mới chỉ vì đến sau.

## 11. Bảo mật và giới hạn tin cậy

**Game client là môi trường người dùng kiểm soát**, không thể giữ bí mật tuyệt đối bằng cách giấu chuỗi trong mã C#/IL2CPP. Đừng để API key riêng của backend, signing secret hoặc database credential trong ứng dụng phát hành.

### 11.1. Các quy tắc bắt buộc

- **HTTPS/TLS hợp lệ**, xác minh host và certificate theo thư viện/nền tảng. Không viết `CertificateHandler.ValidateCertificate` luôn trả `true` để bỏ qua lỗi chứng chỉ.
- **Không hardcode secret** trong repo/game binary; nếu cần auth dùng token phạm vi hẹp, sống ngắn, được cấp sau đăng nhập và lưu bằng phương án an toàn theo platform.
- **Server là nguồn thẩm quyền** cho giao dịch, điểm số, currency và vật phẩm; client gửi intent và hiển thị kết quả server xác nhận.
- **Validate input/output**: schemaVersion, ID, số lượng, độ dài, bounds, format và kích thước payload; không để response điều khiển tùy ý path, command, scene name hoặc URL đích.
- **Giới hạn tần suất** phía client (debounce/coalescing) và **rate limiting phía server**; retry có hạn, backoff/jitter.
- **Không log token, Authorization header, PII, response body nhạy cảm**. Ghi endpoint name/status/request ID đã được làm sạch đủ để debug.
- **Kiểm redirect và allowlist host** nếu endpoint có thể bị cấu hình từ xa; HTTPS không đồng nghĩa host nào cũng được tin.
- **Không thực thi mã tải về** như assembly/script chưa được tin cậy và không coi checksum do client tự tạo là chữ ký từ nhà phát hành.

### 11.2. Những câu hỏi cần hỏi backend

| Câu hỏi | Câu trả lời phải có trước khi tích hợp |
| --- | --- |
| Endpoint có version/contract ra sao? | URL, method, body, response mẫu, enum/status lỗi, schema migrations. |
| Authentication thế nào? | Token issuer, expiry, refresh, quyền và cách thu hồi. |
| POST tạo giao dịch có idempotent không? | Idempotency key/request ID, TTL dedup và API truy vấn trạng thái. |
| Server trả `Retry-After` không? | Cách chờ khi 429/503, giới hạn retry/backoff. |
| Có cache/ETag/TTL không? | Quy tắc 304, phạm vi người dùng và invalidation. |
| Response có thể lớn bao nhiêu? | Giới hạn bytes, compression, pagination và streaming. |
| Có endpoint staging/test không? | Dữ liệu test riêng, không tiêu tốn vật phẩm/tiền thật. |
| Khi backend offline thì sao? | Fallback, trạng thái UI và dữ liệu nào còn đáng tin. |

Đừng viết client bằng cách đoán contract rồi phải sửa mọi Scene sau khi backend đổi. Tách **network transport, validation, cache/repository và presentation** để chỉ một lớp biết chi tiết JSON/API.

## 12. Những khác biệt theo hệ điều hành và Player build

| Target | Vấn đề thường gặp | Kiểm trong bản Player |
| --- | --- | --- |
| **Unity Editor** | Giao diện và domain reload khác Player; mạng PC nhanh, có proxy/dev cert riêng. | Chỉ dùng để debug luồng và test parser; không tuyên bố mobile/WebGL đã PASS. |
| **Android** | INTERNET permission, network security/cleartext policy, Wi-Fi/mobile data, timeout khi app vào background. | Kiểm HTTPS, app permissions, `logcat`, DNS, redirect và khi thay Wi-Fi ↔ cellular. |
| **iOS/iPadOS** | App Transport Security, TLS certificate, background suspension/termination, sandbox file paths. | Kiểm HTTPS/ATS, Xcode logs, chuyển nền/mở lại và storage. |
| **WebGL** | Browser-enforced **CORS**, cookies/credentials restrictions, WebGL storage/browser memory, không có API mạng tùy ý giống desktop. | Test ở **origin thật**, OPTIONS/preflight và response headers từ server/CDN, không chỉ Editor. |
| **Windows/macOS/Linux** | Firewall, proxy, DNS, certificate trust store, file permissions. | Test môi trường người dùng, không giả định máy QA có cùng proxy/ca cert. |
| **Console** | SDK, network permission, platform services/certification và sandbox riêng. | Theo tài liệu chính thức của nền tảng được cấp quyền. |

### 12.1. WebGL: CORS là trách nhiệm của server

Browser có thể gửi một **OPTIONS preflight** khi request có Authorization header, Content-Type không đơn giản hoặc method/header đặc biệt. Server/API gateway cần trả CORS headers thích hợp cho **origin chính xác** được cho phép. Lỗi `Access-Control-Allow-Origin` không thể sửa bằng cách thêm một header giả trong Unity client. Nếu cần cookies/cross-origin credentials, chính sách CORS và cookie phải được thiết kế cùng backend, không mở toàn bộ origin tùy tiện.

**Không coi request đi được bằng Postman hoặc Editor là bằng chứng WebGL hoạt động.** Postman không tuân đúng same-origin policy của browser. Chạy bản WebGL trên web server thực, dùng DevTools Network/Console kiểm preflight, response headers và lỗi TLS.

### 12.2. HTTPS trên Android/iOS

Một endpoint `http://` có thể bị chặn bởi chính sách cleartext/ATS của platform hoặc yêu cầu cấu hình ngoại lệ. **Không bật cleartext toàn ứng dụng để “sửa nhanh”** nếu dữ liệu có thể đi qua HTTPS. Với certificate tự ký trong môi trường test, dùng cấu hình trust/test environment phù hợp; không đưa code bỏ qua xác minh certificate vào release.

### 12.3. Vòng đời ứng dụng trên mobile

Hệ điều hành có thể đưa app vào background hoặc kill tiến trình mà không báo trước cho coroutine hoàn tất. Với request đọc catalog, có thể hủy và tải lại khi trở vào. Với request thay đổi dữ liệu quan trọng, dùng **idempotency + query server state + checkpoint local thích hợp** để phục hồi mà không thực hiện hai lần. `OnApplicationPause` và `OnApplicationFocus` giúp tổ chức luồng, **không bảo đảm** mọi request/network callback sẽ chạy đủ trước khi OS dừng app.

## 13. Hiệu năng: mạng không chặn vẫn có thể gây khựng

`yield return SendWebRequest` không khóa frame loop, nhưng những thao tác *sau khi* tải có thể:

- Parse một JSON vài MB bằng `JsonUtility` trên main thread.
- Tạo hàng nghìn UI GameObject cùng một frame từ DTO.
- Decode texture, tạo RenderTexture/sprite, upload GPU và tăng VRAM.
- Load/instantiate prefab, chạy Awake/OnEnable và warmup shader quá nhiều.
- Thực hiện disk I/O hoặc hash file lớn trong frame gameplay.
- Ghi `Debug.Log` cho từng item gây allocations và Console overhead.

### 13.1. Chia trách nhiệm và đo từng bước

~~~text
UnityWebRequest network wait
       |
       v
Validate header/status/size
       |
       v
Parse + domain validation  <-- có thể tốn CPU/managed allocations
       |
       v
Cache/version selection
       |
       v
Apply data lên UI/Scene   <-- Instantiate/layout/render có thể tạo spike
       |
       v
Release temporary buffers / handlers / handles khi hết owner
~~~

Dùng `Unity Profiler > CPU Usage/GC Alloc` quanh parse/Apply, Memory Profiler quanh texture/asset và **Player build** cho network behavior thực. Nếu danh sách lớn, chia UI creation thành batches theo frame, dùng virtualization/pooling item UI, nhưng đừng đánh đổi thứ tự/selection hoặc để UI hiện dữ liệu nửa hợp lệ.

### 13.2. Tiết kiệm bandwidth và tránh yêu cầu thừa

| Hướng tối ưu | Khi phù hợp | Cần tránh |
| --- | --- | --- |
| **ETag/If-None-Match** | Catalog đổi không thường xuyên. | Dùng 304 khi chưa có cache hợp lệ. |
| **Pagination** | Nhiều item/hồ sơ. | Tải tất cả khi chỉ xem trang đầu; đếm trùng khi sắp xếp thay đổi. |
| **Compression** | JSON/text trên HTTP server/CDN. | Giải nén payload vô hạn; phải giới hạn decompressed size. |
| **Coalescing request** | Nhiều UI cùng cần catalog. | Mỗi component tự GET giống nhau. |
| **Cache TTL** | Dữ liệu public có hạn sử dụng rõ. | Dùng dữ liệu giao dịch hết hạn làm nguồn sự thật. |
| **CDN/Addressables caching** | Asset lớn, nhiều người chơi. | Không version/hash dependencies và giữ cache không giới hạn. |
| **Backoff + jitter** | Lỗi tạm thời và server quá tải. | Retry liên tục mọi frame hoặc tạo “thundering herd”. |

**Đo đúng thời gian:** latency server, thời gian tải qua mạng, parse, instantiate và render là các phần khác nhau. Một spinner hiển thị 3 giây không có nghĩa request HTTP tốn trọn 3 giây; có thể đã tải xong và game đang dựng UI.

## 14. Kiểm thử EditMode: schema và retry không phụ thuộc server thật

Tạo `CatalogCodecTests.cs` trong EditMode Test Assembly; tham chiếu assembly chứa `CatalogCodec`. Không cần tài khoản, mạng hoặc một endpoint public để chạy:

~~~csharp
using NUnit.Framework;

public sealed class CatalogCodecTests
{
    private const string ValidJson =
        "{\"schemaVersion\":1,\"items\":[" +
        "{\"id\":\"potion_small\",\"displayName\":\"Bình hồi phục\"," +
        "\"priceCoins\":25}," +
        "{\"id\":\"training_sword\",\"displayName\":\"Kiếm\"," +
        "\"priceCoins\":100}]}";

    [Test]
    public void ValidCatalog_ParsesAllItems()
    {
        bool ok = CatalogCodec.TryParse(
            ValidJson, out CatalogDto catalog, out string error);

        Assert.IsTrue(ok, error);
        Assert.IsNotNull(catalog);
        Assert.AreEqual(1, catalog.schemaVersion);
        Assert.AreEqual(2, catalog.items.Length);
        Assert.AreEqual("potion_small", catalog.items[0].id);
        Assert.AreEqual(25, catalog.items[0].priceCoins);
    }

    [Test]
    public void UnsupportedSchema_IsRejected()
    {
        string json = ValidJson.Replace(
            "\"schemaVersion\":1", "\"schemaVersion\":2");

        Assert.IsFalse(CatalogCodec.TryParse(
            json, out CatalogDto catalog, out _));
        Assert.IsNull(catalog);
    }

    [Test]
    public void DuplicateIds_AreRejected()
    {
        string json = ValidJson.Replace(
            "\"training_sword\"", "\"potion_small\"");

        Assert.IsFalse(CatalogCodec.TryParse(
            json, out _, out string error));
        StringAssert.Contains("ID", error);
    }

    [Test]
    public void NegativePrice_IsRejected()
    {
        string json = ValidJson.Replace(
            "\"priceCoins\":100", "\"priceCoins\":-100");

        Assert.IsFalse(CatalogCodec.TryParse(
            json, out _, out _));
    }

    [Test]
    public void EmptyOrMalformedResponse_IsRejected()
    {
        Assert.IsFalse(CatalogCodec.TryParse(
            "", out _, out _));
        Assert.IsFalse(CatalogCodec.TryParse(
            "{ broken json", out _, out _));
    }
}
~~~

Tạo `HttpGetRetryPolicyTests.cs` để khóa các trường hợp retry/không retry:

~~~csharp
using NUnit.Framework;
using UnityEngine.Networking;

public sealed class HttpGetRetryPolicyTests
{
    [Test]
    public void TransientServerError_CanRetryWithinBudget()
    {
        Assert.IsTrue(HttpGetRetryPolicy.ShouldRetry(
            UnityWebRequest.Result.ProtocolError,
            503, retriesDone: 0, maxRetries: 2));
    }

    [Test]
    public void NotFound_IsNotRetried()
    {
        Assert.IsFalse(HttpGetRetryPolicy.ShouldRetry(
            UnityWebRequest.Result.ProtocolError,
            404, retriesDone: 0, maxRetries: 2));
    }

    [Test]
    public void RateLimit_RequiresSeparatePolicy()
    {
        Assert.IsFalse(HttpGetRetryPolicy.ShouldRetry(
            UnityWebRequest.Result.ProtocolError,
            429, retriesDone: 0, maxRetries: 2));
    }

    [Test]
    public void ConnectionError_IsBounded()
    {
        Assert.IsTrue(HttpGetRetryPolicy.ShouldRetry(
            UnityWebRequest.Result.ConnectionError,
            0, retriesDone: 1, maxRetries: 2));

        Assert.IsFalse(HttpGetRetryPolicy.ShouldRetry(
            UnityWebRequest.Result.ConnectionError,
            0, retriesDone: 2, maxRetries: 2));
    }

    [Test]
    public void AuthFailure_AndBadResponse_AreNotRetried()
    {
        Assert.IsFalse(HttpGetRetryPolicy.ShouldRetry(
            UnityWebRequest.Result.ProtocolError,
            401, retriesDone: 0, maxRetries: 2));
        Assert.IsFalse(HttpGetRetryPolicy.ShouldRetry(
            UnityWebRequest.Result.DataProcessingError,
            200, retriesDone: 0, maxRetries: 2));
    }
}
~~~

**NUnit chứng minh quy tắc nội bộ**, không chứng minh TLS, proxy, CORS, latency hoặc download file thật hoạt động. Nếu test parse fail, không sửa bằng cách xóa validation: cần đối chiếu contract backend và version schema.

### 14.1. PlayMode với mock server thay vì API production

Đối với đường request đầy đủ, dùng **mock/staging server do team kiểm soát** với các response có thể định trước. Không dùng tài khoản và giao dịch thật. Một bộ PlayMode/integration scenarios nên có:

| Response của mock server | Điều cần assert |
| --- | --- |
| `200` + ValidJson | Phát event thành công một lần, catalog có hai item, UI Ready. |
| `200` + schemaVersion=2 | Báo InvalidPayload; cache đang hiển thị **không** bị ghi đè. |
| `200` + ID trùng | Không phát event thành công, không tạo item UI nửa chừng. |
| `404` | Không tự retry; hiển thị lỗi/fallback đã định. |
| `503` rồi `200` | Tối đa ba attempts, có backoff, thành công sau thử lại. |
| `429` + `Retry-After` | Với demo, dừng và thông báo; production policy phải chờ đúng server. |
| Response delay vượt timeout | Request kết thúc/hủy đúng, spinner không kẹt vô hạn. |
| Đổi Scene khi đang chờ | UI đã unload không nhận callback và không bị sửa. |
| Ngắt mạng rồi nối lại | Không request storm, có nút Retry và trạng thái offline. |
| Download file sai SHA-256 | Xóa staging, **không thay thế bản content tốt**. |
| POST response mất sau khi backend xử lý | Không cấp thưởng hai lần, dùng request ID/query state. |

**Không có mock server chạy sẵn trong bài học**: người học cần tạo fixture/server riêng trong môi trường test được quản lý, cấu hình endpoint và test credentials phù hợp. Với WebGL, server fixture phải đáp ứng CORS hoặc chạy cùng origin; một URL `localhost` trong Editor không có nghĩa thiết bị mobile nhìn thấy máy phát triển đó.

### 14.2. Ma trận thử trên Player

| Môi trường | Ca cần chạy | Evidence |
| --- | --- | --- |
| Editor PlayMode | Parser, UI state, request cancel và local mock. | Test Runner, Console, frame timing. |
| Android Player | HTTPS, Wi-Fi ↔ cellular, app background/foreground, file path và memory. | `logcat`, Unity Profiler, mock endpoint logs. |
| iOS Player | ATS/TLS, pause/resume, quyền sandbox và download. | Xcode logs, device traces, test results. |
| WebGL build trên website | CORS/preflight, cache, origin, errors và browser storage. | DevTools Network/Console, server logs. |
| Desktop Player | Proxy, firewall, DNS, quyền ghi/không có mạng. | Player logs, test fixture responses. |

Với mỗi bản Player, ghi **revision, Unity version, platform, API URL environment, request ID, HTTP status, latency/size và kết quả UI**. Tránh ghi token hoặc body nhạy cảm. Test các trường hợp mất mạng bằng **mô phỏng có kiểm soát**; không cần cố tạo tình trạng mạng nguy hiểm hoặc quá tải hệ thống production.

## 15. Bài thực hành: Shop catalog và cập nhật từ server

### 15.1. Bối cảnh và dữ liệu

Game mẫu `ForestRunner` có một menu Shop, Scene `ForestCamp` và hai vật phẩm. Backend giả định:

~~~text
GET  https://api.example.com/v1/catalog
POST https://api.example.com/v1/rewards/claim
CDN  https://cdn.example.com/content/forest-camp.bundle
~~~

Catalog version 1 trả:

~~~json
{
  "schemaVersion": 1,
  "items": [
    { "id": "potion_small", "displayName": "Bình hồi phục", "priceCoins": 25 },
    { "id": "training_sword", "displayName": "Kiếm tập luyện", "priceCoins": 100 }
  ]
}
~~~

Dữ kiện giả định: GET trả trong **250 ms** khi mạng tốt; timeout client là **12 giây**; retry GET tối đa **2 lần** (tổng **3 attempts**) với backoff **1 giây rồi 2 giây**. API có thể trả `503` ở attempt đầu và `200` ở lần sau. Người chơi cũng có thể mất mạng khi đổi từ Shop sang Scene khác. Một ảnh banner **128 KiB** và nội dung Scene **50 MiB** có cùng host CDN nhưng **không nên dùng cùng download handler**.

### 15.2. Nhiệm vụ

1. Tạo DTO/parser `CatalogCodec` và chạy `CatalogCodecTests`. Kiểm schema, giới hạn số item, ID trùng và giá âm.
2. Gắn `CatalogApiClient` vào menu Shop; thay `api.example.com` bằng **mock endpoint HTTPS do bạn kiểm soát**. Subscribe/unsubscribe đúng theo vòng đời UI.
3. Hiển thị ba trạng thái **Loading / Ready / Offline**. Khi refresh lỗi, vẫn giữ cache catalog hợp lệ nếu chính sách offline cho phép.
4. Với mock response `503 → 200`, xác minh GET retry có giới hạn, không gọi liên tục mỗi frame. Với `404` hoặc `429`, xác minh demo **không retry**.
5. Trong lúc GET chờ, rời Shop sang `ForestCamp`. Kiểm request bị hủy hoặc callback cũ không cập nhật UI Scene đã unload.
6. Tải ảnh banner nhỏ bằng `UnityWebRequestTexture`, kiểm texture memory/ownership.
7. Với nội dung **50 MiB**, chọn `DownloadHandlerFile` để tải bytes lưu cục bộ **nếu đó là file dữ liệu chung**; nếu là **Unity AssetBundle/Scene có dependencies**, dùng Addressables/AssetBundle pipeline đúng catalog/version.
8. Mô phỏng một POST nhận thưởng mà response không tới, giải thích cần `requestId` và server query state để chống cấp thưởng hai lần.
9. Thử trên Player Android hoặc WebGL (nếu sản phẩm hỗ trợ), ghi sự khác nhau về TLS/CORS/file system và lưu log không chứa secret.
10. Lập báo cáo PASS/FAIL có bước tái hiện, trạng thái UI, status code, số attempts, build và nguyên nhân/owner.

### 15.3. Đáp án tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| GET 503 một lần rồi 200 có thể được tự retry không? | **Có**, policy demo retry GET với backoff và giới hạn. |
| Tối đa 2 retries nghĩa là bao nhiêu attempts? | **3 attempts** (lần đầu + 2 lần thử lại). |
| GET 404 có nên tự gửi lại ba lần? | **Không**; resource không tồn tại, cần fallback/sửa URL. |
| GET 429 có cần retry ngay lập tức? | **Không**; phải tôn trọng server `Retry-After`/rate policy. |
| JSON `schemaVersion=2` nhưng DTO dự án chỉ hỗ trợ 1? | **Từ chối**, giữ dữ liệu hợp lệ trước đó và cập nhật client theo contract. |
| ID `potion_small` xuất hiện hai lần? | **Từ chối toàn catalog** theo policy demo. |
| Catalog 250 ms có thể đọc bằng blocking HTTP trên main thread không? | **Không nên**; có thể làm treo nhiều frame; dùng coroutine/async. |
| Ảnh 128 KiB nên dùng handler nào? | **DownloadHandlerTexture** nếu cần Texture2D và backend kích thước ảnh tin cậy. |
| File data 50 MiB nên dùng `DownloadHandlerBuffer` không? | **Không nên**; dùng File/streaming, kiểm size/hash và commit. |
| Bundle chứa prefab/Scene 50 MiB nên dùng gì? | **Addressables/AssetBundle** với dependencies và release handles. |
| Timeout của POST thưởng có nghĩa server chưa cấp thưởng không? | **Không**; response có thể bị mất sau khi server đã xử lý. |
| Khi rời Shop trong lúc request đang chạy? | **Abort/ignore callback cũ**, không cập nhật UI đã hủy. |
| Header `If-None-Match` trả `304` có parse JSON body không? | **Không**; dùng cache đã xác minh. |
| WebGL bị CORS dù Editor GET thành công, lỗi ở đâu? | **Server/origin/preflight policy**, cần cấu hình đúng CORS từ backend. |
| Có thể lưu khóa bí mật của server trong `PlayerPrefs` không? | **Không**; client không phải nơi giữ secret backend. |

### 15.4. Tình huống mở rộng: người dùng bấm mua hai lần

Trong lúc request mua vật phẩm đang ở trạng thái pending, nút Purchase vẫn có thể được bấm. Hãy thêm **debounce/idempotency per logical operation**, UI chỉ cho một giao dịch chưa xác minh và API truy vấn kết quả sau timeout. Server phải quyết định lần giao dịch nào hợp lệ, trừ tiền và thêm vật phẩm **một cách nhất quán**. Một guard client như `loading == true` hữu ích cho UX nhưng **không thay thế dedup/transaction phía server**, vì người dùng có thể gọi API trực tiếp hoặc nhiều thiết bị cùng gửi.

## 16. Những lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân thường gặp | Cách kiểm/sửa |
| --- | --- | --- |
| Unity Editor GET được, WebGL không gọi được | CORS/preflight/credentials policy từ browser. | DevTools Network, kiểm OPTIONS và CORS headers trên server. |
| Android báo lỗi kết nối nhưng PC bình thường | TLS/certificate, quyền INTERNET, cleartext policy, DNS hoặc mạng di động. | Player log/`logcat`, kiểm URL HTTPS và network config target. |
| iOS request HTTP bị chặn | App Transport Security không cho cleartext. | Dùng HTTPS và certificate hợp lệ; chỉ cấu hình ngoại lệ nếu có lý do. |
| Request chạy nhưng UI đứng yên | Không yield operation, parse/render UI quá nặng, callback không được subscribe. | Profiler CPU, kiểm vòng đời event và loading state. |
| Refresh bấm nhiều lần sinh hàng chục GET | Không có `loading` guard hoặc request coalescing. | Một owner cho resource, debounce và cache. |
| Spinner không kết thúc khi mất mạng | Thiếu timeout/error/finally hoặc callback lifecycle không xử lý. | Kiểm `request.timeout`, `result` và đường cancel. |
| JSON trông đúng nhưng `JsonUtility` trả dữ liệu rỗng | Root array, field/property không phù hợp hoặc sai tên/case. | Dùng DTO với public fields, wrapper root object và schema tests. |
| Giá item âm/ID trùng lọt vào UI | Chỉ parse mà không validate domain. | `CatalogCodec.TryParse` trước khi apply. |
| GET 404 bị retry liên tục | Coi mọi lỗi là tạm thời. | Retry policy theo method/status có giới hạn. |
| Backend trả 429, client gửi lại ngay | Không đọc `Retry-After`, không có backoff. | Tôn trọng server rate policy; đừng retry storm. |
| Nhận thưởng hai lần sau timeout | Retry POST bằng request ID mới, thiếu server dedup. | Idempotency key và query trạng thái giao dịch. |
| Vừa đổi Scene, callback sửa UI đã hủy | Service giữ event/reference cũ hoặc thiếu cancellation. | `OnDisable` unsubscribe, `Abort`/generation token. |
| Response cũ ghi đè dữ liệu mới | Nhiều request đồng thời trả kết quả khác thứ tự. | Version/generation checks và một repository owner. |
| Mạng trả 304 nhưng parser báo dữ liệu lỗi | Cố parse body rỗng thay vì dùng validated cache. | Conditional GET path và cache consistency. |
| Tải ảnh nhiều khiến RAM tăng liên tục | Không hủy Texture2D do network tạo, không giới hạn ảnh/cache. | Ownership và Memory Profiler; cap kích thước và số texture. |
| File lớn làm memory spike | Dùng `DownloadHandlerBuffer`/`data` thay vì streaming. | `DownloadHandlerFile`, quota và hash/commit ở điểm an toàn. |
| File bị hỏng khi app bị kill | Ghi trực tiếp đè file tốt, không có staging/backup. | Download part → verify → commit an toàn, phục hồi bản cũ. |
| Addressables load asset nhưng memory không giảm | Chưa release handles/instances, dependency còn owner. | Kiểm `Addressables.Release`/`ReleaseInstance` và references còn sống. |
| Shader/prefab remote không hiện | Catalog/bundle/Player không cùng version hoặc thiếu variant/dependency. | Build Layout, remote content version và shader inclusion. |
| API key xuất hiện trong log hoặc client binary | Coi client là nơi lưu secret đáng tin. | Chuyển secret sang backend, thu hẹp token và xóa logging nhạy cảm. |
| Dev build ổn, Release/IL2CPP lỗi | Stripping, reflection/serialization, platform settings hoặc timing khác. | Test Player release target, schema và SDK tương thích. |

### 16.1. Mẫu báo lỗi có thể tái hiện

~~~text
Network issue: Catalog refresh failed after scene transition
Build         : Android ARM64 / revision demo-123
Unity version : <actual version>
Endpoint      : GET /v1/catalog (staging; no credentials in report)
Network       : Wi-Fi -> offline -> Wi-Fi
Attempts      : 3
Last status   : connection failure / no HTTP response
Expected      : Offline UI, cached catalog retained, no old Scene callback
Observed      : Shop spinner persists after leaving Scene
Profiler/log  : Player.log, request status, elapsed, Scene name
Owner         : CatalogApiClient / Shop UI lifecycle
Severity      : Blocks Shop flow, not core offline gameplay
~~~

Không gắn **Bearer token**, cookies, tên tài khoản hay response chứa dữ liệu cá nhân trong issue. Nếu server có correlation ID, dùng bản ID an toàn để backend truy tìm log.

## 17. Checklist nghiệm thu tích hợp mạng trước phát hành

- **Đã chọn cơ chế đúng:** JSON nhỏ qua HTTP/UnityWebRequest, file lớn qua streaming/file handler, prefab/Scene remote qua Addressables; không dùng request-per-frame cho multiplayer realtime.
- **Contract rõ ràng:** method, headers, schemaVersion, DTO, status lỗi, authentication, size limit, paging và tương thích version.
- **Không chặn game loop:** request bất đồng bộ, parse/Instantiate lớn được đo và chia việc phù hợp; UI có Loading/Ready/Offline.
- **Có lifecycle ownership:** request được dispose; Scene/UI cũ không nhận callback; texture và asset handles được release đúng thời điểm.
- **Có policy lỗi:** timeout, cancel, GET retry giới hạn, 429/Retry-After, 401/403, offline cache và fallback; không retry POST giao dịch tùy tiện.
- **Không tin client:** server giữ quyền xử lý số dư, nhận thưởng và giao dịch; data response được validate trước khi dùng.
- **Bảo mật đúng:** HTTPS/TLS, không bypass certificate, không nhúng backend secrets, không log token/PII.
- **Cache có phạm vi:** ETag/TTL, account/region/environment scope, staging và commit an toàn, quota cho nội dung lớn.
- **Nhiều nền tảng đã thử:** Android/iOS TLS + pause/resume, WebGL CORS/preflight, desktop proxy/file permissions; Player không chỉ Editor.
- **Kiểm thử nhiều lớp:** NUnit cho parser/retry, mock server cho HTTP status, PlayMode cho Scene/lifecycle, Player test cho mạng/hiệu năng thực.
- **Có bằng chứng:** build revision, endpoint environment, latency, request ID an toàn, status, log và người phụ trách lỗi.

## Ghi nhớ

**“Gọi API” trong Unity không phải chỉ lấy một chuỗi JSON rồi hiện lên màn hình.** Hãy chọn **UnityWebRequest và DownloadHandler phù hợp**, thiết kế **hợp đồng HTTP/JSON có version**, không khóa main thread, **validate dữ liệu trước khi áp**, quản lý timeout/cancel/retry và giữ **quyền sở hữu request, cache, texture và asset handles**. Với giao dịch, server phải xác thực và chống lặp bằng **idempotency**; với file lớn, tải theo streaming và kiểm tính toàn vẹn trước khi commit; với WebGL/mobile, kiểm đúng chính sách CORS/TLS và vòng đời Player. Một tích hợp đạt yêu cầu khi **mạng lỗi vẫn xử lý có kiểm soát, dữ liệu không bị nhân đôi hoặc mất, game không khựng vì tải và các nền tảng mục tiêu đều được kiểm chứng**.
