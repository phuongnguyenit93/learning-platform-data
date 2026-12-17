# Kết hợp prefab với object pool và tài nguyên tải theo nhu cầu trong Unity

Một trò chơi bắn súng có thể sinh hàng trăm viên đạn, hiệu ứng cháy nổ và vật phẩm trong vài phút. Nếu mỗi lần bắn đều tạo một bản sao prefab bằng `Instantiate` rồi hủy bằng `Destroy`, game có thể phải thực hiện nhiều thao tác cấp phát, khởi tạo component, tạo/hủy đối tượng vật lý và thu gom rác. Nhưng giữ sẵn **mọi** prefab và **mọi** instance trong bộ nhớ từ lúc mở ứng dụng cũng có thể gây tải chậm, chiếm RAM và làm lãng phí tài nguyên ở những màn chưa được chơi.

Hai kỹ thuật giải quyết những vấn đề khác nhau:

- **Object pooling:** tạo một số instance của prefab và **tái sử dụng** chúng thay vì liên tục tạo/hủy.
- **Tải theo nhu cầu (on-demand/lazy loading):** chỉ tải prefab asset và các tài nguyên phụ thuộc khi một hệ thống hoặc màn chơi sắp cần đến; giải phóng khi không còn ai sử dụng.

Trong module **GAME_UNITY** – phát triển và phát hành trò chơi bằng Unity – kết hợp hai kỹ thuật cần hiểu đúng vòng đời của `GameObject`, prefab, `MonoBehaviour`, vật lý, hình ảnh, âm thanh và cách đo hiệu năng trên thiết bị đích. **Pool giữ các instance để dùng lại; bộ tải tài nguyên quản lý asset tạo ra các instance đó. Hai loại vòng đời có liên quan nhưng không đồng nhất.**

Bài học thuộc chương **Prefab**. Ví dụ sử dụng C# và Unity Editor; API `UnityEngine.Pool` và Addressables cần được kiểm tra theo phiên bản Unity và package thực tế của dự án.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt **prefab asset**, **prefab instance**, **object pool** và **handle tải tài nguyên**.
2. Thiết kế luồng lấy/trả instance bằng `ObjectPool<T>` và hiểu các callback tạo, lấy, trả, hủy.
3. Reset Transform, vật lý, collider, animation, hiệu ứng, thời gian sống và trạng thái gameplay khi tái sử dụng.
4. Tải prefab theo nhu cầu bằng Addressables, giữ quyền sở hữu handle đúng thời gian và giải phóng sau khi các instance không còn cần asset.
5. Chọn chiến lược preload, prewarm và giới hạn kích thước pool phù hợp với mức sử dụng bộ nhớ.
6. Kiểm tra lỗi double release, tham chiếu scene cũ, tải bất đồng bộ và đo CPU, GC, bộ nhớ, thời gian khung hình trên thiết bị mục tiêu.

## 2. Phân biệt bốn đối tượng dễ bị nhầm

Giả sử dự án có prefab `Coin` chứa `SpriteRenderer`, `CircleCollider2D` và script `PooledCoin`. Khi người chơi vào màn, game tải prefab đó, tạo 10 Coin instance và giữ 6 instance trong pool ở trạng thái inactive.

| Khái niệm | Trong ví dụ | Vai trò và vòng đời |
| --- | --- | --- |
| **Prefab asset** | `Coin.prefab` và các texture, sprite, âm thanh mà prefab tham chiếu | Dữ liệu mẫu dùng để tạo bản sao; có thể được tải khi cần. |
| **Prefab instance** | Một `Coin` cụ thể đang xuất hiện trong scene | GameObject runtime có Transform, component và trạng thái riêng. |
| **Object pool** | Danh sách Coin inactive sẵn sàng được lấy lại | Quản lý cấp phát/tái sử dụng instance; thường có giới hạn số instance nhàn rỗi. |
| **Asset/Addressables handle** | Kết quả `LoadAssetAsync<GameObject>` | Đại diện quyền sử dụng asset đã tải; phải `Release` đúng lúc. |

Một pool có thể chứa 50 Coin instance nhưng **chỉ cần tải prefab mẫu một lần**. Khi trả một Coin vào pool, GameObject đó vẫn tồn tại, nên các component và trạng thái instance của nó cũng còn trừ khi bạn chủ động reset.

~~~mermaid
flowchart TD
    A[Người chơi cần Coin] --> B{Prefab đã được tải?}
    B -- Chưa --> C[Tải prefab asset bất đồng bộ]
    B -- Rồi --> D{Pool có instance nhàn rỗi?}
    C --> D
    D -- Có --> E[Lấy một instance]
    D -- Không --> F[Instantiate prefab mới]
    F --> E
    E --> G[Reset state, đặt vị trí, kích hoạt]
    G --> H[Coin hoạt động trong scene]
    H -->|Được nhặt| I[Tắt và trả về pool]
    I --> D
    D --> J{Rời màn/không còn nhu cầu?}
    J -- Có --> K[Dọn instance và pool]
    K --> L[Release asset handle khi an toàn]
~~~

Sơ đồ mô tả quan hệ sở hữu. Trong chương trình thực, bước quyết định “rời màn” thường do một hệ thống quản lý vòng đời scene hoặc tài nguyên điều phối, không phải callback mỗi lần `Get` của pool.

## 3. Khi nào dùng Instantiate/Destroy, khi nào dùng pool?

`Instantiate` tạo một bản sao mới của prefab hoặc GameObject mẫu. `Destroy` yêu cầu Unity loại bỏ GameObject/component, thông thường được xử lý sau vòng cập nhật hiện tại. Đây là hai API hoàn toàn phù hợp khi đối tượng xuất hiện ít hoặc không cần tái sử dụng.

Object pool đáng cân nhắc khi nhiều đối tượng **cùng kiểu** có vòng đời ngắn và xuất hiện thường xuyên, chẳng hạn đạn, hiệu ứng trúng đích, số sát thương bay lên, vật phẩm hoặc enemy spawn theo đợt.

| Tiêu chí | Instantiate/Destroy từng lần | Object pooling |
| --- | --- | --- |
| Khởi tạo | Tạo object và component mỗi lần cần | Tận dụng instance nhàn rỗi, chỉ tạo thêm khi pool thiếu |
| Kết thúc lượt dùng | Hủy object | Reset rồi đưa về trạng thái inactive |
| Chi phí lặp | Có thể có CPU spike, cấp phát, callback khởi tạo | Giảm việc tạo/hủy lặp lại nếu quản lý đúng |
| Chi phí bộ nhớ | Object ngừng tồn tại sau khi hủy | Giữ một số instance trong bộ nhớ dù chưa dùng |
| Độ phức tạp | Thường đơn giản hơn | Cần quản lý reset, double release và giới hạn pool |
| Tình huống phù hợp | Boss chỉ tạo một lần, bảng thông báo hiếm khi mở | Đạn liên tục, hiệu ứng va chạm, vật phẩm lặp lại |

**Không mặc định pooling làm game nhanh hơn.** Pool quá lớn có thể tăng RAM, thời gian khởi động và tải component. Một số prefab có quá nhiều logic `OnEnable`, animation hay particle system vẫn gây chi phí khi bật lại. Hãy đo trước/sau bằng Unity Profiler và bản build trên thiết bị mục tiêu.

### Pool có hai trạng thái dễ phân biệt

- **Đang sử dụng:** instance đã được lấy ra bằng `Get` và game đang sở hữu nó. Object thường active, nhưng trạng thái `activeSelf` không phải dấu hiệu duy nhất xác định quyền sở hữu.
- **Nhàn rỗi:** instance đã được `Release` về pool và chờ lần `Get` tiếp theo. Object thường inactive.

Một instance **không được trả hai lần**, không được trả vào pool khác và không được tự `Destroy` trong khi pool vẫn nghĩ nó đang có thể tái sử dụng.

## 4. Unity ObjectPool<T> và các callback

Các phiên bản Unity hỗ trợ `UnityEngine.Pool.ObjectPool<T>` cung cấp một cách quản lý pool chung cho các đối tượng C#. Với prefab, `T` thường là `GameObject` hoặc một component chuyên trách, ví dụ `PooledCoin`.

~~~csharp
using UnityEngine.Pool;

// Ý tưởng của bộ quản lý:
// ObjectPool<PooledCoin> pool = new ObjectPool<PooledCoin>(
//     createFunc: ...,
//     actionOnGet: ...,
//     actionOnRelease: ...,
//     actionOnDestroy: ...,
//     collectionCheck: true,
//     defaultCapacity: 4,
//     maxSize: 24
// );
~~~

| Thành phần | Chạy khi nào? | Trách nhiệm điển hình |
| --- | --- | --- |
| `createFunc` | `Get` cần object mới vì chưa có instance nhàn rỗi | `Instantiate` prefab, gắn chủ sở hữu hoặc callback trả về |
| `actionOnGet` | Pool cấp một instance cho gameplay | Đặt vị trí, reset state, bật object |
| `actionOnRelease` | Gameplay trả instance | Tắt object, dọn listener/hiệu ứng, đặt vào vị trí lưu trữ |
| `actionOnDestroy` | Pool loại bỏ instance dư hoặc được dọn | `Destroy` GameObject tương ứng |
| `collectionCheck` | Kiểm tra trong cấu hình hỗ trợ | Phát hiện một số trường hợp Release trùng; không thay thế logic sở hữu |
| `defaultCapacity` | Khi tạo cấu trúc dữ liệu pool | Sức chứa ban đầu của vùng lưu trữ, **không phải số prefab được tạo sẵn** |
| `maxSize` | Khi có instance nhàn rỗi được trả vào pool | Giới hạn số instance **inactive lưu lại**, **không phải giới hạn số object đang active** |

Ví dụ `maxSize = 24` không ngăn game tạo 100 instance nếu 100 lần `Get` xảy ra trước khi có object nào được trả. Nếu game cần giới hạn tổng số đạn đang hoạt động, hãy thêm một quy tắc giới hạn riêng ở spawner.

ObjectPool dựa trên một cấu trúc lưu trữ trong bộ nhớ; các callback `Get/Release` chạy ở thời điểm gọi, **không phải một hệ thống tải asset bất đồng bộ**. Nếu prefab chưa được tải, không nên cố thực hiện một lệnh tải dài trong `createFunc` rồi coi nó sẽ chờ hoàn thành.

## 5. Ví dụ triển khai: một Coin prefab có thể tái sử dụng

Tạo một prefab `Coin` trong Unity Editor:

~~~text
Coin (root, nên để inactive trong prefab của ví dụ)
├── Transform
├── SpriteRenderer
├── CircleCollider2D (Is Trigger = true)
└── PooledCoin.cs
~~~

Trong scene có một `Player` mang tag `Player`, `Collider2D` và `Rigidbody2D` thích hợp để trigger 2D hoạt động. Coin cần được nhặt một lần, trả về pool rồi có thể xuất hiện lại tại một điểm spawn mới.

### 5.1. Component PooledCoin

~~~csharp
using System;
using UnityEngine;

[RequireComponent(typeof(CircleCollider2D))]
public sealed class PooledCoin : MonoBehaviour
{
    private CircleCollider2D hitbox;
    private Action<PooledCoin> releaseToOwner;
    private bool collected;

    private void Awake()
    {
        hitbox = GetComponent<CircleCollider2D>();
    }

    public void Bind(Action<PooledCoin> releaseAction)
    {
        releaseToOwner = releaseAction;
    }

    public void ResetForReuse()
    {
        // Awake có thể chưa chạy nếu prefab root được tạo lúc inactive.
        if (hitbox == null)
            hitbox = GetComponent<CircleCollider2D>();

        collected = false;
        hitbox.enabled = true;
    }

    private void OnTriggerEnter2D(Collider2D other)
    {
        if (collected || !other.CompareTag("Player"))
            return;

        collected = true;
        hitbox.enabled = false;

        // Tích hợp cộng điểm/phát âm thanh chính xác một lần ở đây
        // trước khi trả object về pool, theo hệ thống gameplay của dự án.
        releaseToOwner?.Invoke(this);
    }
}
~~~

`Bind` cấp cho Coin một callback trả về nơi đã tạo nó. `ResetForReuse` làm mới cờ `collected` và collider trước khi Coin được bật. Kiểm tra `collected` trước khi xử lý trigger giúp tránh cộng điểm hai lần nếu có nhiều va chạm trong một khoảng thời gian ngắn.

**Lưu ý vòng đời:** Một instance tạo từ prefab **inactive** có thể chưa chạy `Awake` cho đến khi lần đầu được kích hoạt. Vì vậy `ResetForReuse` có bước lấy component dự phòng, tránh giả định cache từ `Awake` đã sẵn sàng. Đây là một ví dụ cho thấy quản lý pool cần hiểu callback của MonoBehaviour, không chỉ gọi `SetActive`.

Script trên chỉ xử lý **nhận diện được nhặt và trả Coin**. Bộ đếm điểm phải thuộc một hệ thống gameplay khác (ví dụ GameSession) và chỉ tăng một lần trước khi trả object; việc làm mới Coin không nên tự đặt lại tổng điểm của ván.

### 5.2. Component CoinPool

~~~csharp
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Pool;

public sealed class CoinPool : MonoBehaviour
{
    [SerializeField] private PooledCoin coinPrefab;
    [SerializeField] private Transform spawnPoint;
    [SerializeField, Min(1)] private int maxIdle = 24;

    private ObjectPool<PooledCoin> pool;
    private readonly HashSet<PooledCoin> inUse = new();
    private bool shuttingDown;

    private void Awake()
    {
        if (coinPrefab == null)
        {
            Debug.LogError("CoinPool chưa có Coin Prefab.", this);
            enabled = false;
            return;
        }

        pool = new ObjectPool<PooledCoin>(
            createFunc: CreateCoin,
            actionOnGet: OnGet,
            actionOnRelease: OnRelease,
            actionOnDestroy: DestroyCoin,
            collectionCheck: true,
            defaultCapacity: 4,
            maxSize: maxIdle
        );
    }

    private PooledCoin CreateCoin()
    {
        PooledCoin coin = Instantiate(coinPrefab, transform);
        coin.gameObject.SetActive(false);
        coin.Bind(ReturnCoin);
        return coin;
    }

    private void OnGet(PooledCoin coin)
    {
        inUse.Add(coin);
        coin.transform.SetParent(null, true);
        coin.transform.SetPositionAndRotation(
            spawnPoint.position, spawnPoint.rotation
        );
        coin.ResetForReuse();
        coin.gameObject.SetActive(true);
    }

    private void OnRelease(PooledCoin coin)
    {
        inUse.Remove(coin);
        coin.gameObject.SetActive(false);
        coin.transform.SetParent(transform, false);
    }

    private void DestroyCoin(PooledCoin coin)
    {
        if (coin != null)
            Destroy(coin.gameObject);
    }

    public void Spawn()
    {
        if (shuttingDown || pool == null || spawnPoint == null)
            return;

        pool.Get();
    }

    private void ReturnCoin(PooledCoin coin)
    {
        // Ngăn trường hợp callback cũ gọi Release thêm một lần.
        if (shuttingDown || pool == null || !inUse.Contains(coin))
            return;

        pool.Release(coin);
    }

    private void OnDestroy()
    {
        shuttingDown = true;

        // Pool chỉ nắm các instance nhàn rỗi; xử lý cả object đã lấy ra.
        foreach (PooledCoin coin in inUse)
        {
            if (coin != null)
                Destroy(coin.gameObject);
        }
        inUse.Clear();

        pool?.Dispose();
        pool = null;
    }
}
~~~

**Cách chạy ví dụ:**

1. Đảm bảo phiên bản Unity hỗ trợ namespace `UnityEngine.Pool`, tạo hai script `PooledCoin` và `CoinPool`.
2. Tạo Coin prefab và gắn `PooledCoin`, `CircleCollider2D` có `Is Trigger`. Để root Coin inactive trước khi lưu prefab, để dữ liệu có thể được gán trước lần `OnEnable` đầu.
3. Tạo GameObject `CoinPoolOwner` đang active trong scene, thêm `CoinPool` và một GameObject `SpawnPoint`.
4. Kéo Coin prefab vào `Coin Prefab`, kéo SpawnPoint vào `Spawn Point` trong Inspector.
5. Dùng nút UI hoặc một script điều phối gọi `CoinPool.Spawn()`; Player đi qua Coin để trả object về pool.
6. Quan sát Hierarchy: instance được vô hiệu hóa và đặt trở lại dưới `CoinPoolOwner`; lần Spawn tiếp theo có thể dùng lại chính instance đó.

#### Vì sao theo dõi tập inUse?

`ObjectPool<T>` quản lý các đối tượng **đã trả**, còn game cũng phải biết những object **đang được thuê**. `HashSet<PooledCoin> inUse` giúp chặn double release và hủy các instance còn active khi scene sở hữu pool được unload.

Code mẫu giả định mọi instance chỉ được trả về thông qua `ReturnCoin` và không bị hệ thống khác tự `Destroy`. Trong dự án thật, cần quy định chủ sở hữu rõ: một viên đạn/vật phẩm chỉ được gọi cơ chế trả về **một lần**, không bị hủy trực tiếp bởi script khác khi pool vẫn đang theo dõi.

`OnRelease` cố ý dùng `SetActive(false)` thay cho `Destroy`; `DestroyCoin` chỉ được dùng khi pool phải loại bỏ instance dư hoặc bị dispose. `maxIdle` giới hạn instance **nhàn rỗi**; muốn giới hạn số Coin hiện ra cùng lúc, thêm điều kiện kiểm tra `inUse.Count` trong `Spawn`.

### 5.3. Khi cần tạo trước một số instance (prewarm)

`defaultCapacity` không tự tạo GameObject. Để giảm chi phí tạo lần đầu giữa gameplay, có thể chủ động tạo một số instance trong lúc tải màn rồi trả chúng vào pool:

~~~csharp
// Ví dụ đặt trong CoinPool, sau khi pool đã được tạo
// và trước khi gameplay bắt đầu.
public void Prewarm(int amount)
{
    if (pool == null)
        return;

    int count = Mathf.Clamp(amount, 0, maxIdle);
    for (int i = 0; i < count; i++)
    {
        PooledCoin coin = CreateCoin();
        pool.Release(coin);
    }
}
~~~

Mẫu này phù hợp khi prewarm **một lần trên pool còn trống**. Nếu gọi lặp nhiều lần, nó có thể tạo object thừa và lập tức hủy khi vượt `maxSize`; một hệ thống sản xuất nên theo dõi số instance đã tạo và số instance cần làm nóng thực sự. Prewarm nên diễn ra trong loading screen hoặc được chia nhỏ qua nhiều frame khi prefab có chi phí khởi tạo cao.

## 6. Reset trạng thái: phần quan trọng nhất của tái sử dụng

Với object mới, nhiều giá trị thường bắt đầu từ dữ liệu prefab. Với object lấy từ pool, các component **giữ lại state sau lần sử dụng trước**. Trước khi kích hoạt, cần quyết định rõ mỗi trường nào sẽ được reset.

| Nhóm state | Ví dụ rủi ro | Hành động khi Get/Release |
| --- | --- | --- |
| Transform | Đạn xuất hiện tại vị trí trúng đích cũ | Đặt lại position, rotation, scale theo spawn mới |
| Vật lý 2D/3D | Vận tốc/quay hoặc lực của lượt trước còn ảnh hưởng | Reset velocity/angular velocity và trạng thái physics theo API Unity đang dùng |
| Collider | Đã bị tắt khi trúng mục tiêu | Bật lại collider, đặt lại layer/collision state nếu thay đổi |
| Gameplay | `collected`, HP, target, chủ sở hữu cũ | Reset cờ, máu, target và trạng thái tương tác |
| Thời gian sống | Timer đạn đã về 0, vừa bật đã tự tắt | Khởi tạo lại timer ở đầu mỗi lượt dùng |
| Animation/Particle | Hiệu ứng đang ở frame cũ hoặc đã kết thúc | Stop/Clear/Play hoặc reset Animator theo thiết kế |
| Audio | Tiếng từ lượt cũ vẫn đang phát | Stop hoặc tiếp tục có chủ ý, kiểm tra AudioSource và AudioMixer |
| Sự kiện | Callback từ một scene khác vẫn được đăng ký | Hủy listener cũ, đăng ký listener mới một lần |
| Coroutine/Tween | Coroutine cũ trả object khi đang dùng lượt mới | Dừng/reset lịch chạy ở thời điểm phù hợp |

### Một thứ tự an toàn để lấy object từ pool

~~~text
Lấy instance nhàn rỗi
       ↓
Gán parent, vị trí, hướng quay
       ↓
Reset gameplay/physics/animation/timer
       ↓
Gán dependency của lượt dùng mới
       ↓
SetActive(true)
       ↓
Gameplay bắt đầu
~~~

Trong ví dụ `CoinPool`, `ResetForReuse` được gọi trước `SetActive(true)`. Điều này quan trọng nếu `OnEnable` hoặc trigger của object sử dụng các trường trạng thái ngay khi bật.

### OnEnable không phải lần spawn duy nhất

Khi pool tái sử dụng GameObject, `Awake` thường không chạy lại ở mỗi lượt `Get`: nó dành cho quá trình khởi tạo component. `OnEnable` có thể được gọi mỗi lần kích hoạt; `OnDisable` thường chạy khi trả object về trạng thái inactive. Vì thế:

- Cache component nội bộ ổn định ở `Awake` hoặc bằng truy cập có kiểm soát khi cần.
- Đặt lại dữ liệu **mỗi lần thuê object** tại một phương thức tường minh như `ResetForReuse`, đặc biệt nếu dữ liệu phải có trước `OnEnable`.
- Đăng ký/hủy sự kiện đối xứng, tránh gọi `+=` nhiều lần vào event tồn tại lâu.
- Không dựa vào `Start` như cơ chế reset cho mỗi lượt spawn: `Start` không tự chạy lại mỗi lần GameObject được tắt rồi bật.

Một object có thể cần reset thêm hiệu ứng đặc thù. Với `ParticleSystem`, thường phải cân nhắc gọi `Stop`, `Clear` và `Play` theo luồng tái sử dụng; với `Rigidbody2D`, tên API vận tốc có thể khác giữa các phiên bản Unity. Hãy kiểm tra tài liệu phiên bản và xác minh hành vi trong bản build.

## 7. Tải prefab theo nhu cầu giải quyết vấn đề gì?

Pooling giúp giảm việc **tạo/hủy instance**, nhưng không tự giảm chi phí khi game cần tải asset ban đầu. Nếu mọi scene đều tham chiếu trực tiếp đến hàng trăm prefab khác nhau, tài nguyên có thể được giữ trong bộ nhớ lâu hơn mong muốn, kể cả khi chỉ vài prefab được sử dụng.

**On-demand loading** nghĩa là game tổ chức việc nạp tài nguyên gần thời điểm sử dụng:

- Chỉ tải enemy prefab của khu vực băng khi người chơi sắp vào khu vực băng.
- Nạp trước hiệu ứng boss trong loading screen hoặc lúc boss gần xuất hiện.
- Giữ một pool nhỏ cho vật phẩm phổ biến, nhưng dọn prefab/pool của màn cũ sau khi chuyển màn.
- Tải asset từ các nhóm hoặc gói có thể được quản lý độc lập theo kiến trúc của dự án.

Các lựa chọn thường gặp:

| Cách cấp prefab | Đặc điểm | Lưu ý |
| --- | --- | --- |
| `[SerializeField]` tham chiếu prefab trực tiếp | Dễ thiết lập; phù hợp game nhỏ và prefab luôn cần | Không phải cơ chế tải theo nhu cầu có quản lý handle riêng |
| `Resources.Load<T>` | Nạp asset từ thư mục Resources bằng đường dẫn | Dễ bắt đầu nhưng khó quản lý dependency, phạm vi đóng gói và dỡ tài nguyên cho dự án lớn |
| **Addressables** | Gán address/key, tải bất đồng bộ và quản lý reference count bằng operation handle | Cần cài và cấu hình package; phải Release handle đúng vòng đời |
| Scene theo `LoadSceneAsync` | Tải nội dung theo scene, có thể kết hợp quản lý scene Additive | Không thay thế việc theo dõi các asset được Addressables tải riêng |

**Không có một phương án tối ưu cho mọi dự án.** Với một puzzle game có 10 prefab nhỏ và luôn dùng trong một scene, tham chiếu Inspector có thể đủ tốt. Với game có nhiều khu vực và prefab lớn, Addressables thường giúp tổ chức việc tải và giải phóng tài nguyên rõ hơn.

### “Tải theo nhu cầu” không có nghĩa “tải vào đúng frame đang đánh nhau”

Tải asset và tạo nhiều instance trong cùng một frame có thể gây khựng hình. Nên xác định điểm chuẩn bị: trước khi vào level, trong màn loading, trước đợt spawn dự kiến hoặc trong những frame có ngân sách thời gian phù hợp. **Lazy loading** là quản lý thời điểm nạp theo nhu cầu; không phải trì hoãn bất chấp trải nghiệm người chơi.

## 8. Addressables: tải prefab bất đồng bộ và giữ handle

Addressables là package tùy chọn của Unity, cung cấp API `UnityEngine.AddressableAssets`. Để dùng ví dụ, dự án cần cài Addressables và đánh dấu Coin prefab là addressable trong hệ quản lý Addressables, sau đó cấu hình group/catalog theo yêu cầu build.

Một luồng tải mẫu:

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class OnDemandCoinPrefab : MonoBehaviour
{
    [SerializeField] private AssetReferenceGameObject coinReference;

    private AsyncOperationHandle<GameObject> loadHandle;
    private bool ownsHandle;
    private bool loading;

    public GameObject LoadedPrefab { get; private set; }

    public IEnumerator LoadWhenNeeded()
    {
        if (LoadedPrefab != null || loading)
            yield break;

        if (coinReference == null || !coinReference.RuntimeKeyIsValid())
        {
            Debug.LogError("Chưa gán Addressable Coin.", this);
            yield break;
        }

        loading = true;
        loadHandle = Addressables.LoadAssetAsync<GameObject>(
            coinReference
        );
        ownsHandle = true;
        yield return loadHandle;
        loading = false;

        if (loadHandle.Status == AsyncOperationStatus.Succeeded)
        {
            LoadedPrefab = loadHandle.Result;
        }
        else
        {
            Debug.LogError("Không tải được Coin prefab.", this);
            Addressables.Release(loadHandle);
            ownsHandle = false;
        }
    }

    // Chỉ gọi khi đã dừng cấp object, xử lý xong tất cả instance,
    // dọn pool và các hệ thống khác không còn cần prefab này.
    public void ReleaseAfterPoolIsGone()
    {
        if (!ownsHandle || loading)
            return;

        LoadedPrefab = null;
        Addressables.Release(loadHandle);
        ownsHandle = false;
    }
}
~~~

Ví dụ tập trung vào **tải asset và giữ handle**. Một controller có thể gọi `StartCoroutine(loader.LoadWhenNeeded())` ở thời điểm chuẩn bị màn; sau khi coroutine hoàn tất, kiểm tra `loader.LoadedPrefab != null`, lấy component `PooledCoin` trên prefab rồi **khởi tạo pool từ prefab đã tải**. Nếu muốn sử dụng trực tiếp lớp `CoinPool` ở mục 5, cần bổ sung một phương thức cấu hình prefab lúc runtime và tạo pool **sau khi** `LoadWhenNeeded` thành công. Không thể chỉ bỏ trống trường `coinPrefab` trong ví dụ mục 5 rồi mong `CoinPool.Awake` tự chờ Addressables.

### Vòng đời handle

`Addressables.LoadAssetAsync<GameObject>` trả về một `AsyncOperationHandle<GameObject>`. Giữ handle này trong suốt thời gian hệ thống đang cần prefab và những instance phụ thuộc. Khi không còn cần tài nguyên:

1. Ngừng spawn object mới.
2. Thu hồi hoặc hủy tất cả instance đang hoạt động.
3. Dọn các instance nhàn rỗi trong pool và hoàn tất công việc hủy liên quan.
4. Đảm bảo không còn hệ thống khác đang sử dụng prefab hoặc dependency phải được giữ qua handle này.
5. Gọi `Addressables.Release(loadHandle)` **một lần cho lần Load tương ứng**.

Code ví dụ cố ý đặt việc Release thành một **phương thức gọi chủ động khi dọn pool**. Người điều phối phải thực hiện nó vào đúng thời điểm; nếu bỏ quên, tài nguyên có thể bị giữ không cần thiết. Nếu GameObject mang `OnDemandCoinPrefab` có khả năng bị hủy giữa quá trình tải hoặc khi còn giữ handle, cần bổ sung một quy trình hủy an toàn xử lý operation đang chạy và quyền sở hữu handle; không để chỉ có luồng dọn thủ công mà không ai gọi. Khi hủy các GameObject bằng `Destroy`, hãy xét thời điểm Unity thực sự hoàn tất hủy trước khi giải phóng những tài nguyên phụ thuộc.

**Lưu ý quan trọng:** `Addressables.Release` giảm số tham chiếu mà Addressables theo dõi; không có nghĩa hệ điều hành lập tức trả mọi byte RAM về mức cũ. Asset có thể còn được các handle khác tham chiếu, chung AssetBundle với asset khác, hoặc đang được engine/cache sử dụng. Dùng Profiler để xác minh.

### Load một lần, nhiều instance

Một phương án phù hợp cho pooling là:

~~~text
Addressables.LoadAssetAsync<GameObject>(CoinKey)
                      │
                      ▼
            Giữ handle + prefab asset
                      │
                      ▼
              Tạo ObjectPool
                      │
          ┌───────────┼───────────┐
          ▼           ▼           ▼
     Coin instance 1  Coin 2     Coin 3  ... (Instantiate từ prefab)
          │           │           │
          └───────────┴───────────┘
                      ▼
              Tái sử dụng Get/Release
                      │
                      ▼
         Kết thúc vòng đời pool + instance
                      │
                      ▼
             Addressables.Release(handle)
~~~

Đây là **một handle sở hữu prefab asset** và nhiều instance được tạo bằng `UnityEngine.Object.Instantiate` từ asset đó. Vì những instance này được tạo bằng `Object.Instantiate`, chúng phải được dọn bằng cơ chế pool và `Destroy` phù hợp; không tự giả định `Addressables.ReleaseInstance` có thể quản lý chúng như thể chúng được tạo bởi `Addressables.InstantiateAsync`.

## 9. Hai cách kết hợp Addressables với instance: không trộn vòng đời

Addressables cung cấp hai cách sử dụng phổ biến cần phân biệt:

| Quy trình | Tạo instance | Giải phóng instance | Quản lý tài nguyên mẫu |
| --- | --- | --- | --- |
| **Tải prefab rồi dùng pool** | `Addressables.LoadAssetAsync<GameObject>`, sau đó `Object.Instantiate(prefab)` khi pool cần | Pool gọi `Release` nội bộ; object dư bị `Destroy` | Giữ handle tải prefab đến khi **mọi** instance/pool không còn cần asset, rồi `Addressables.Release(handle)` |
| **Để Addressables tạo từng instance** | `Addressables.InstantiateAsync(key)` | `Addressables.ReleaseInstance(instance)` hoặc release theo operation handle tương ứng | Addressables theo dõi thao tác tạo instance và dependency theo cơ chế của nó |

### Lựa chọn cho object pool

Với pool dùng `ObjectPool<T>` có `createFunc` **đồng bộ**, cách đầu thường dễ tích hợp:

1. Nạp prefab một lần **bất đồng bộ trước khi tạo pool**.
2. Sau khi nạp thành công, cấp prefab cho pool.
3. `createFunc` gọi `Object.Instantiate` để tạo instance mới nếu pool hết object.
4. Các lần `Get`/`Release` tiếp theo không phải tải lại prefab.
5. Khi dọn pool, hủy hết instance rồi giải phóng handle tải prefab.

`Addressables.InstantiateAsync` có tính bất đồng bộ, nên không thể đặt trực tiếp vào một `createFunc` đang yêu cầu trả về `GameObject` ngay tức thì mà không thiết kế thêm pha chờ. Nếu dùng cách Addressables tạo từng instance rồi giữ trong pool, hệ thống cần quản lý đúng **handle của từng instance** và chỉ gọi `ReleaseInstance` khi instance thực sự bị loại khỏi pool; **không gọi ReleaseInstance mỗi lần chỉ tạm tắt object**.

Việc giữ một `GameObject` reference trong C# không thay thế quy tắc reference counting của Addressables. Tương tự, `SetActive(false)` không làm giảm ref count của asset và không giải phóng chi phí bộ nhớ của pool.

## 10. Quản lý vòng đời qua scene và tải chồng lệnh

Tài nguyên tải theo nhu cầu thường gắn với một scene hoặc một khu vực gameplay. Ví dụ khi rời màn sa mạc để vào màn băng, game cần dừng spawn enemy sa mạc, dọn pool của màn cũ và sau đó giải phóng handle prefab chỉ được dùng cho sa mạc.

~~~mermaid
sequenceDiagram
    participant G as Gameplay/SceneController
    participant L as AssetLoader
    participant P as Pool
    G->>L: Yêu cầu tải prefab cho màn
    L-->>G: Tải thành công, trả tham chiếu prefab và giữ handle
    G->>P: Tạo pool và chuẩn bị một số instance
    G->>P: Get khi gameplay cần
    P-->>G: Instance đã reset và active
    G->>P: Release khi instance hết lượt
    G->>P: Ngừng spawn, dọn active và inactive instance
    P-->>G: Không còn instance dùng asset
    G->>L: Release handle
~~~

### 10.1. Tránh đua trạng thái khi người chơi đổi scene nhanh

Giả sử người chơi chuyển từ Level01 sang Menu trước khi `LoadWhenNeeded` hoàn tất:

- Một operation có thể vẫn đang chạy dù hệ thống gọi không còn cần kết quả.
- Nếu callback tiếp tục tạo pool sau khi scene đã unload, prefab hoặc GameObject có thể xuất hiện sai scene, hoặc trở thành object không ai sở hữu.
- Nếu release handle nhiều lần vì vừa callback thất bại vừa `OnDestroy`, reference count có thể bị xử lý sai.

Một giải pháp là hệ thống điều phối giữ **trạng thái yêu cầu**: `NotRequested`, `Loading`, `Ready`, `Unloading` và `Disposed`. Kết quả chỉ được dùng khi chủ sở hữu scene vẫn hợp lệ. Nếu không còn cần, quản lý handle tải đang chạy và release theo quy tắc của Addressables. Không coi `StopCoroutine` tự động hủy hoàn toàn operation tải của Addressables.

### 10.2. Chia sẻ cùng prefab giữa nhiều hệ thống

Nếu cả EnemySpawner và một màn thử nghiệm cần cùng prefab, không được cho một bên tự do `Release` handle đang thuộc sở hữu bên kia. Các cách rõ ràng:

- Mỗi bên giữ operation handle của chính mình và giải phóng khi kết thúc nhu cầu; Addressables quản lý tham chiếu tới asset chung.
- Một **AssetProvider** tập trung làm chủ handle và cấp quyền sử dụng cho các hệ thống; provider chỉ release khi mọi người dùng đã trả lại quyền sử dụng.
- Một scene hoặc gameplay service duy nhất sở hữu prefab và pool, các spawner con yêu cầu object từ dịch vụ này.

Chọn một mô hình sở hữu nhất quán. Dùng một biến static lưu `LoadedPrefab` mà không có quy tắc handle/ref count là nguồn lỗi bộ nhớ và vòng đời khó phát hiện.

### 10.3. Pool của scene hay pool xuyên scene?

- **Pool thuộc scene:** thuận tiện với enemy, đạn và hiệu ứng riêng của màn. Khi scene kết thúc, dọn pool, active instances và handle phụ thuộc.
- **Pool tồn tại qua nhiều scene:** phù hợp với một số hiệu ứng UI/âm thanh dùng chung nếu thật sự cần. Chủ sở hữu phải xử lý mục tiêu, Canvas, camera và các tham chiếu scene mới.
- **Pool dùng chung cho nhiều loại object:** có thể quản lý nhiều pool con theo asset key. Mỗi pool cần chính sách giới hạn và giải phóng độc lập.

Không dùng `DontDestroyOnLoad` cho mọi pool chỉ để tránh thời gian tải lại; việc giữ hàng nghìn instance của các màn đã rời có thể khiến game tiêu tốn RAM hơn nhiều so với lợi ích.

## 11. Preload, prewarm và ngân sách hiệu năng

Ba khái niệm bổ trợ nhau:

- **Preload:** tải asset prefab/dependency trước khi player cần tới nó, ví dụ trong loading screen.
- **Prewarm:** tạo một số instance và đưa vào pool trước khi gameplay cần tới số lượng lớn.
- **On-demand growth:** nếu đã hết instance nhàn rỗi, pool tạo thêm từ prefab đã tải khi cần.

Ví dụ dự án dự kiến có tối đa 30 viên đạn cùng lúc trong một màn; thay vì luôn tạo 30 instance lúc mở menu, nhóm có thể tải prefab lúc vào màn, prewarm 10 viên trong loading screen, rồi cho pool tạo thêm khi cần. Các số **30** và **10** là giả định minh họa, không phải ngưỡng mặc định của Unity.

| Chiến lược | Lợi thế | Đổi lại |
| --- | --- | --- |
| Load và prewarm toàn bộ lúc Boot | Gameplay sau đó ít chờ hơn | Boot lâu, bộ nhớ cao ngay từ đầu |
| Load khi vào level, prewarm một phần | Cân bằng giữa màn loading và gameplay | Phải tổ chức luồng tải, có thể vẫn tạo thêm giữa trận |
| Load khi spawn lần đầu | Tránh giữ asset không dùng | Người chơi có thể thấy độ trễ nếu không có dự phòng |
| Dọn pool/asset khi kết thúc level | Giảm tài nguyên giữ lại | Có thể tốn thời gian tải lại khi quay về |
| Giữ một cache có giới hạn giữa các level | Chuyển lại khu vực nhanh hơn | Bộ nhớ tồn tại lâu hơn; cần chính sách loại bỏ |

### Cách đo thực tế

Với cùng một scene và cùng hành vi spawn, đo:

1. **Thời gian mở màn:** từ yêu cầu chuyển scene đến lúc game nhận input.
2. **Frame time CPU/GPU:** đặc biệt tại thời điểm spawn đợt đầu và đợt lớn nhất.
3. **GC Alloc và garbage collection:** có giảm hoạt động cấp phát/thu gom do tạo hủy object không?
4. **RAM/asset residency:** pool và dependency giữ lại bao nhiêu bộ nhớ sau khi scene được unload?
5. **Số instance:** số active, số inactive, số đã tạo mới, số bị loại vì vượt giới hạn.
6. **Thiết bị thật:** điện thoại cấu hình thấp, PC hoặc thiết bị hỗ trợ chính thức của game; Unity Editor có thể không phản ánh chính xác tải GPU, bộ nhớ và I/O trên thiết bị.

Unity Profiler, Memory Profiler, Addressables Event Viewer hoặc các công cụ chẩn đoán tương ứng với package/phiên bản có thể giúp quan sát. Đo nhiều lượt với điều kiện giống nhau và phân biệt khung hình bị khựng vì **tải asset** với khựng vì **khởi tạo instance**.

## 12. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| Vật phẩm xuất hiện ở vị trí cũ | Pool không reset Transform | Đặt lại position/rotation/parent khi `Get` |
| Viên đạn vừa lấy đã biến mất | Timer hoặc coroutine lượt trước chưa reset | Reset timer, dừng lịch chạy cũ; không dùng `Destroy` delay của object dùng lại |
| Nhặt một coin cộng điểm hai lần | Trigger callback xảy ra trước khi tắt collider/trả pool | Cờ `collected`, tắt collider và xử lý điểm một lần |
| `OnEnable` báo null target | Object được bật trước khi gán dependency | Gán target và reset state trước `SetActive(true)` |
| Pool trả object nhưng vẫn phát âm thanh | AudioSource hoặc callback ngoài object chưa dừng | Dọn đúng AudioSource/event khi trả pool |
| Unity báo Release trùng | Một instance được trả nhiều lần | Dùng cờ trạng thái/tập `inUse` và chỉ một chủ sở hữu |
| RAM tăng sau khi rời level | Pool/handle/collection hoặc asset dependency vẫn được giữ | Dọn instance và pool; kiểm tra mọi handle cần `Release` |
| Prefab vừa tải nhưng không sinh được object | Spawn chạy trước khi tải thành công | Chỉ xây pool sau khi operation hoàn tất và trạng thái `Succeeded` |
| Dùng `ReleaseInstance` không có hiệu lực như mong đợi | Instance được tạo bằng `Object.Instantiate` từ prefab đã LoadAsset | Dùng `Destroy` cho clone và `Addressables.Release` cho handle prefab |
| Prefab tự biến mất hoặc thiếu texture khi unload | Handle asset bị release quá sớm khi instance còn cần | Giữ handle cho đến lúc dọn xong mọi instance và dependency |
| Scene thay đổi lúc operation tải còn chạy | Kết quả được dùng sau khi owner đã unload | Theo dõi trạng thái yêu cầu, dọn handle khi không còn nhu cầu |
| Game bị giật dù đã có pool | Pool không giúp giảm chi phí rendering/physics/shader hoặc tạo thêm quá nhiều | Profile nút thắt; điều chỉnh số đối tượng, hiệu ứng, physics, warmup |

### Những bẫy kỹ thuật cần tránh

**1. Dùng `Destroy(gameObject, 3f)` trong prefab được pool quản lý.** Lệnh hủy có hẹn giờ không tự biến mất chỉ vì GameObject bị tắt rồi bật lại. Một instance có thể bị hủy đúng lúc đang được dùng cho lượt tiếp theo. Hãy tự quản lý lifetime và gọi `Release` khi hết thời gian.

**2. Gọi `Release` của Addressables mỗi khi chỉ tắt Coin.** Tắt GameObject không có nghĩa game đã bỏ nhu cầu dùng prefab hoặc dependency; pool vẫn giữ instance.

**3. Dùng `defaultCapacity` để kỳ vọng đã có sẵn object.** Đây chỉ là sức chứa ban đầu của bộ lưu trữ, không gọi `Instantiate` để tạo số lượng prefab tương ứng.

**4. Chỉ dọn object inactive mà quên object active.** Pool thường chỉ biết các object đã được trả; phải có cách thu hồi/hủy object đang được thuê trước khi giải phóng asset.

**5. Trộn hai kiểu tạo instance của Addressables.** Với `Addressables.InstantiateAsync`, cần dùng cơ chế release instance theo Addressables. Với `LoadAssetAsync` rồi `Object.Instantiate`, phải quản lý clone và handle riêng.

**6. Giữ tham chiếu scene cũ qua pool xuyên scene.** Object có thể còn giữ `Transform target`, Camera, Canvas, AudioSource hoặc callback từ scene đã unload; cần reset và bind lại ở scene mới.

## 13. Bài thực hành xuyên suốt: Coin pool tải theo nhu cầu

**Bối cảnh:** game 2D có scene `MainMenu` và `Level01`. Trong Level01, người chơi di chuyển qua các vật phẩm Coin để cộng điểm. Scene cần tạo nhiều Coin theo đợt nhưng không cần tải prefab Coin từ lúc đang ở menu.

### Dữ kiện của bài tập

- Player có tag `Player`, Collider2D và Rigidbody2D thích hợp cho trigger.
- Prefab Coin có SpriteRenderer, CircleCollider2D bật Is Trigger và `PooledCoin`.
- Mỗi đợt spawn **5 Coin** tại năm vị trí do người học tự chọn trong Level01.
- Lượt chơi bắt đầu ở **0 điểm**; mỗi Coin khác nhau được nhặt tăng đúng **1 điểm**.
- Khi Coin được nhặt, nó inactive và được trả về pool; có thể được dùng lại trong đợt sau.
- Pool giữ tối đa **10 Coin inactive**. Số 10 là yêu cầu bài tập minh họa, không phải mức khuyên dùng cho mọi trò chơi.
- Prefab Coin được tải **khi Level01 chuẩn bị chạy**, giữ suốt màn và được giải phóng sau khi dọn pool lúc rời Level01.

### Các bước thực hiện

1. Dựng MainMenu và Level01; kiểm tra danh sách scene dùng cho build.
2. Tạo Coin prefab, gắn collider dạng trigger và `PooledCoin` ở mục 5; cấu hình Player có điều kiện nhận `OnTriggerEnter2D` hợp lệ.
3. Trước tiên dùng tham chiếu prefab trực tiếp và `CoinPool` để thử `Get`/`Release`. Quan sát Hierarchy: sau nhặt, instance vẫn tồn tại nhưng inactive.
4. Tạo GameSession hoặc một bộ đếm điểm scene-local. Tích hợp sự kiện nhặt **một lần** trước khi Coin được trả về pool. Bảo đảm sau năm Coin là 5 điểm.
5. Đặt `maxIdle = 10`. Thử hai đợt spawn năm Coin, nhặt hết đợt đầu rồi sinh đợt hai; xác nhận có instance được tái sử dụng.
6. Thêm Addressables, gán Coin prefab là addressable và tạo loader tương tự `OnDemandCoinPrefab`. Chuyển trách nhiệm cung cấp prefab vào loader: **tải xong mới cấu hình và tạo pool**, sau đó mới cho gameplay bắt đầu.
7. Rời Level01: ngừng spawn, dọn Coin đang dùng, pool và handle đúng thứ tự. Quay lại Level01 để xem tải mới có hoạt động và có leak không.
8. Ghi thời gian vào màn, lượng CPU/GC ở thời điểm sinh Coin và memory trước/sau khi unload. Nếu không có thiết bị thật, ghi rõ kết quả chỉ đo trong Editor.
9. Thêm một tình huống chuyển scene ngay khi prefab còn đang tải để xác minh loader không tạo object vào scene đã đóng.

### Bảng quan sát

| Ca kiểm tra | Kết quả mong đợi | Kết quả thực tế |
| --- | --- | --- |
| Vào MainMenu | Chưa cần nạp/sinh Coin cho Level01 | … |
| Tải prefab khi vào Level01 | Operation thành công trước khi tạo pool | … |
| Spawn đợt 1 | 5 Coin active đúng vị trí | … |
| Nhặt hết đợt 1 | 5 điểm, Coin được trả inactive | … |
| Spawn đợt 2 | Tái sử dụng instance; điểm tiếp tục theo luật game | … |
| Nhặt một Coin | Điểm tăng đúng một lần dù có nhiều va chạm | … |
| Rời Level01 | Không còn Coin active/pool không cần dùng; handle được release | … |
| Quay lại Level01 | Tải và tạo pool bình thường, không dùng handle cũ | … |
| Chuyển scene lúc đang tải | Không spawn vào scene đã unload, handle được quản lý | … |
| Build trên thiết bị đích | Không crash, frame time và bộ nhớ trong mục tiêu dự án | … |

### Gợi ý mở rộng

Đổi Coin thành `Projectile` có Rigidbody2D và hiệu ứng trúng mục tiêu. Khi trả đạn về pool, reset vận tốc và góc quay, chủ sở hữu, đối tượng mục tiêu, thời gian sống, trail renderer và ParticleSystem. So sánh hai thiết kế: dùng `Destroy` sau mỗi lần bắn, hoặc dùng pool và trả đạn. Nêu cả **điều kiện thử nghiệm** lẫn **số liệu đo được**, tránh kết luận từ cảm giác.

## 14. Checklist áp dụng vào dự án thực tế

- [ ] Mỗi prefab có vòng đời sử dụng rõ: lúc nào cần, lúc nào ngừng cần.
- [ ] Phân biệt prefab asset được tải và các instance do pool tạo.
- [ ] Pool chỉ trả một instance cho một owner tại một thời điểm; không double release.
- [ ] Reset đúng Transform, collider, vật lý, event, animation, timer và gameplay state.
- [ ] Không dùng lệnh Destroy có delay chưa quản lý cho object sẽ tái sử dụng.
- [ ] Tải Addressables trước khi xây pool; xử lý kết quả `Succeeded` và thất bại.
- [ ] Quản lý quyền sở hữu handle rõ ràng; không release khi instance còn cần asset.
- [ ] Khi rời scene, dọn cả object inactive trong pool và object active đã lấy ra.
- [ ] Tách các công việc preload/prewarm khỏi những frame gameplay nhạy cảm.
- [ ] Có giới hạn số instance nhàn rỗi và một chính sách riêng nếu phải giới hạn số active.
- [ ] Thử chuyển scene khi tải chưa xong và khi vẫn còn object active.
- [ ] Đo CPU, GC, thời gian tải, frame time và RAM trên thiết bị mục tiêu.

## 15. Câu hỏi tự kiểm tra

**Câu hỏi 1.** Vì sao gọi `SetActive(false)` với một Coin trong pool không đồng nghĩa giải phóng texture và prefab asset mà Coin đang sử dụng?

**Câu hỏi 2.** `maxSize` và `defaultCapacity` trong `ObjectPool<T>` khác nhau ra sao? Chúng có giới hạn số Coin active hay tự tạo sẵn object không?

**Câu hỏi 3.** Một projectile dùng pool nhưng tự hủy sau `Destroy(gameObject, 2f)`. Vì sao lỗi có thể xuất hiện ở lần tái sử dụng thứ hai, và bạn sẽ thiết kế lại thời gian sống thế nào?

**Câu hỏi 4.** Khi dùng `Addressables.LoadAssetAsync<GameObject>` để lấy prefab rồi `Object.Instantiate` nhiều instance, thứ tự dọn pool và handle nên như thế nào?

**Câu hỏi 5.** Trong cùng một frame, 200 enemy cần spawn từ prefab chỉ vừa bắt đầu tải. Làm thế nào để tổ chức preload, prewarm và loading screen để không gây khựng hình bất ngờ?

**Câu hỏi 6.** Vì sao một pool bị unload khi vẫn còn 3 object đang được sử dụng có thể không dọn hết tài nguyên, dù pool đã dọn các object inactive?

**Bài tập vận dụng:** Xây dựng scene với 5 Coin mỗi đợt như mục 13. Chạy thử ba phương án: (a) Instantiate/Destroy mỗi lần, (b) pool từ prefab gán trực tiếp, (c) Addressables tải prefab khi vào màn rồi sử dụng pool. Ghi lại chi phí tải màn, frame time khi spawn, số lần tạo mới và số object giữ lại. Đánh giá cả hiệu năng lẫn độ phức tạp quản lý vòng đời.

**Tự đối chiếu:** Một giải pháp tốt phải tạo đúng số object theo luật chơi, dùng lại được instance mà không mang trạng thái cũ, không trả object trùng, không giải phóng asset sớm và không giữ tài nguyên vô thời hạn sau khi rời màn. Pooling và tải theo nhu cầu chỉ đạt mục tiêu khi quy trình được kiểm chứng **trên bản build của thiết bị đích**, bằng số liệu thay vì suy đoán.
