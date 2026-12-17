# Sử dụng kiểu dữ liệu, điều kiện, vòng lặp và hàm trong script

> **Chương:** C# cho Unity  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject, prefab; lập trình hành vi bằng C# và `MonoBehaviour`, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

C# là ngôn ngữ dùng để mô tả **trạng thái** và **hành vi** của trò chơi Unity. Một nhân vật có máu và tốc độ; hệ thống tính điểm kiểm tra điều kiện thắng; một nhóm kẻ địch được duyệt bằng vòng lặp; các hành động lặp lại được đóng gói thành hàm. Những thao tác này sử dụng chính các thành phần nền tảng của C#: **kiểu dữ liệu, biến, toán tử, điều kiện, vòng lặp và phương thức**.

Bài học tập trung vào cách dùng chúng **bên trong script Unity**, với ví dụ có thể gắn lên GameObject và chạy trong Editor.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Chọn kiểu dữ liệu phù hợp để biểu diễn điểm, máu, thời gian, vị trí và tham chiếu đối tượng.
2. Khai báo biến, gán giá trị, tính toán và đọc/chỉnh một số trường trong Inspector.
3. Dùng `if`, `else`, `switch` và các toán tử logic để điều khiển nhánh xử lý.
4. Dùng `for`, `foreach`, `while` để duyệt dữ liệu; tránh vòng lặp vô hạn trong Unity.
5. Viết và gọi phương thức có tham số, kiểu trả về và câu lệnh `return`.
6. Kết hợp các kiến thức trên trong một `MonoBehaviour` di chuyển GameObject theo danh sách waypoint, rồi kiểm tra và sửa lỗi thường gặp.

## 2. C# chạy ở đâu trong Unity?

Một script Unity thông dụng là lớp C# kế thừa `MonoBehaviour`. Khi gắn script lên GameObject đang hoạt động, Unity có thể gọi những phương thức vòng đời như `Start` và `Update` của component đó.

Ví dụ, lưu nội dung dưới đây vào **`HelloScore.cs`** rồi gắn component lên một GameObject:

```csharp
using UnityEngine;

public class HelloScore : MonoBehaviour
{
    [SerializeField] private int startingScore = 10;
    private int score;

    private void Start()
    {
        score = startingScore;
        Debug.Log($"Điểm ban đầu: {score}");
    }

    private void Update()
    {
        // Được Unity gọi mỗi frame khi component đang hoạt động.
    }
}
```

Trong ví dụ:

- `using UnityEngine;` cho phép sử dụng những kiểu và API thuộc Unity, chẳng hạn `MonoBehaviour` và `Debug`.
- `class HelloScore : MonoBehaviour` định nghĩa một component có thể gắn vào GameObject.
- `startingScore` và `score` là **biến thành viên** (field), thuộc trạng thái của mỗi component.
- `[SerializeField]` cho phép Unity lưu và hiển thị trường `private` tương thích trong **Inspector**.
- `Start()` là phương thức Unity gọi trước lần `Update()` đầu tiên khi component được bật và thỏa điều kiện thực thi.
- `Update()` được gọi theo frame khi component đang hoạt động; tần suất phụ thuộc FPS, nên không được mặc định mỗi lần gọi tương ứng một giây.
- `Debug.Log` in thông báo ra **Console**.

**Lưu ý thực hành:** tên file `HelloScore.cs` phải khớp tên lớp `HelloScore` để Unity nhận diện và gắn component thuận tiện. Sau khi lưu file, đợi Unity biên dịch rồi kiểm tra Console trước khi chạy.

## 3. Kiểu dữ liệu và biến

### 3.1. Những kiểu thường gặp

| Kiểu | Ý nghĩa | Ví dụ trong game |
| --- | --- | --- |
| `int` | Số nguyên có dấu 32 bit | `int coins = 15;` — số xu, số mạng, số vòng. |
| `long` | Số nguyên có dấu 64 bit | `long totalExperience = 10000000000L;` — lượng lớn vượt phạm vi `int`. |
| `float` | Số thực dấu phẩy động 32 bit | `float speed = 3.5f;` — tốc độ, thời gian, tỷ lệ. |
| `double` | Số thực dấu phẩy động 64 bit | `double elapsed = 0.125;` — dữ liệu cần độ chính xác tính toán cao hơn. |
| `bool` | Đúng/sai | `bool isGameOver = false;` — trạng thái. |
| `string` | Chuỗi ký tự | `string playerName = "Mai";` — tên, thông báo. |
| `char` | Một ký tự | `char grade = 'A';` — ký hiệu ngắn. |
| `Vector2` | Hai thành phần số thực `x, y` của Unity | `Vector2 input = new Vector2(1f, 0f);` — hướng 2D. |
| `Vector3` | Ba thành phần số thực `x, y, z` của Unity | `Vector3 spawnPoint = new Vector3(0f, 1f, 0f);` — vị trí/hướng 3D. |
| `Transform` | Tham chiếu component vị trí, xoay và tỷ lệ | `Transform target;` — mục tiêu di chuyển. |
| `GameObject` | Tham chiếu đối tượng trong scene | `GameObject projectilePrefab;` — prefab để tạo đạn. |

C# phân biệt **số nguyên** và **số thực**. Khi viết hằng `float`, thêm hậu tố `f`: `2.5f`. Hằng `2.5` không có `f` được xem là `double`; C# thường không tự chuyển một giá trị `double` tùy ý sang `float`. Dùng `new Vector3(x, y, z)` để tạo giá trị vị trí/hướng, không phải để tạo GameObject trong scene.

Ví dụ các khai báo trong thân lớp `MonoBehaviour`:

```csharp
[SerializeField] private int maxHealth = 100;
[SerializeField] private float moveSpeed = 4f;
[SerializeField] private bool invincible = false;
[SerializeField] private Transform enemyTarget;

private int currentHealth;
private Vector3 spawnPosition;
private const int PointsPerCoin = 10;
```

`maxHealth`, `moveSpeed`, `invincible` và `enemyTarget` có thể được cấu hình ở Inspector; `currentHealth` và `spawnPosition` dùng nội bộ. `const` là hằng số tại thời điểm biên dịch, không thay đổi được bằng phép gán sau đó.

**Điểm dễ nhầm về Inspector:** khi component đã được gắn và lưu vào scene/prefab, Unity có thể dùng **giá trị đã serialize trong Inspector**, thay vì giá trị khởi tạo mới bạn vừa sửa ở mã nguồn. Muốn thay giá trị đã lưu, hãy chỉnh Inspector hoặc dùng cơ chế Reset phù hợp.

### 3.2. Giá trị, tham chiếu và phạm vi biến

- `int`, `float`, `bool` và `Vector3` là **value type**: khi gán cho biến khác, giá trị được sao chép.
- `string` và các tham chiếu như `Transform` hoặc `GameObject` là **reference type**: biến tham chiếu đến đối tượng; hai biến có thể trỏ tới cùng một đối tượng.
- Biến khai báo bên trong phương thức hoặc khối lệnh `{ ... }` là **biến cục bộ**, chỉ dùng trong phạm vi hợp lệ của nó.
- Biến thành viên của component có thể giữ trạng thái giữa các lần gọi `Update`, ví dụ điểm số hiện tại hoặc chỉ số waypoint.

Ví dụ với `Vector3`:

```csharp
Vector3 first = new Vector3(1f, 2f, 3f);
Vector3 second = first;
second.x = 9f;

// first.x vẫn là 1f, vì Vector3 là kiểu giá trị.
```

Với tham chiếu Unity, cần kiểm tra đối tượng trước khi sử dụng:

```csharp
if (enemyTarget != null)
{
    Debug.Log(enemyTarget.position);
}
```

Nếu chưa gán `enemyTarget` mà truy cập `enemyTarget.position`, script có thể phát sinh `NullReferenceException`. Đối tượng Unity đã bị hủy cũng thường so sánh bằng `null` qua toán tử của Unity, dù vẫn còn tham chiếu C# bên dưới; vì vậy nên dùng phép kiểm tra như trên trước khi truy cập component.

### 3.3. Mảng và danh sách

Khi có nhiều phần tử cùng loại, dùng **mảng** (`T[]`) hoặc **`List<T>`**:

```csharp
int[] coinValues = { 1, 5, 10 };
int firstCoinValue = coinValues[0]; // 1
int numberOfCoins = coinValues.Length; // 3
```

Chỉ số mảng bắt đầu từ **0**. Với mảng ba phần tử, các chỉ số hợp lệ là `0`, `1` và `2`; đọc `coinValues[3]` sẽ phát sinh `IndexOutOfRangeException`.

```csharp
using System.Collections.Generic;

// Đặt trong phương thức hoặc vị trí khai báo phù hợp:
List<string> inventory = new List<string>();
inventory.Add("Key");
inventory.Add("Potion");

int itemCount = inventory.Count; // 2
```

Mảng có độ dài cố định sau khi tạo; `List<T>` cho phép thêm/bớt phần tử và đọc số lượng bằng `Count`. Trong Unity, một mảng `Transform[]` hiển thị trong Inspector là cách đơn giản để gán nhiều điểm hoặc nhiều đối tượng từ scene.

## 4. Toán tử và biểu thức

### 4.1. Tính toán, so sánh và logic

| Nhóm | Toán tử tiêu biểu | Ví dụ |
| --- | --- | --- |
| Số học | `+`, `-`, `*`, `/`, `%` | `int remainder = 7 % 3;` → `1`. |
| Gán/cập nhật | `=`, `+=`, `-=`, `++`, `--` | `score += 10;` tương đương `score = score + 10;`. |
| So sánh | `==`, `!=`, `>`, `>=`, `<`, `<=` | `health <= 0` kiểm tra hết máu. |
| Logic | `&&` (và), `||` (hoặc), `!` (phủ định) | `hasKey && !doorOpen`. |

Ví dụ:

```csharp
int collectedCoins = 7;
int totalCoins = 10;
bool levelFinished = false;

bool mayOpenGate = collectedCoins >= 5 && !levelFinished;
float completionRatio = (float)collectedCoins / totalCoins;
```

Kết quả: `mayOpenGate` là `true` và `completionRatio` là `0.7f` (giá trị lưu thực tế có thể sai khác rất nhỏ do biểu diễn số thực).

**Phân biệt phép chia:** với `int / int`, phần thập phân bị loại bỏ. Ví dụ `7 / 10` cho `0`, nên phải chuyển ít nhất một toán hạng sang số thực: `(float)7 / 10` cho khoảng `0.7`. Luôn kiểm tra mẫu số khác `0` trước khi chia.

**Phân biệt `=` và `==`:** `score = 10;` là phép gán; `score == 10` là biểu thức so sánh. Dùng `==` khi muốn kiểm tra bằng nhau.

Với `float`, hạn chế kiểm tra tính bằng nhau tuyệt đối sau nhiều phép tính. Khi kiểm tra GameObject đã gần đích hay chưa, thường so sánh **khoảng cách với một ngưỡng nhỏ** thay vì đòi tọa độ trùng tuyệt đối.

### 4.2. Toán tử logic có đánh giá ngắn mạch

`&&` chỉ kiểm tra vế phải nếu vế trái là `true`; `||` chỉ kiểm tra vế phải nếu vế trái là `false`. Điều này hữu ích để bảo vệ phép truy cập đối tượng:

```csharp
if (enemyTarget != null && enemyTarget.gameObject.activeInHierarchy)
{
    Debug.Log("Mục tiêu hiện đang hoạt động trong hierarchy.");
}
```

Nếu `enemyTarget` bằng `null` thì Unity không thực hiện biểu thức phía sau `&&`. Tuy nhiên, một điều kiện an toàn vẫn cần xét tới ngữ cảnh sử dụng và trạng thái đối tượng có thể thay đổi.

## 5. Điều kiện: chọn hành động dựa trên trạng thái game

### 5.1. `if`, `else if` và `else`

```csharp
int currentHealth = 35;
int maxHealth = 100;

if (currentHealth <= 0)
{
    Debug.Log("Nhân vật đã bị hạ.");
}
else if (currentHealth < maxHealth / 2)
{
    Debug.Log("Máu thấp.");
}
else
{
    Debug.Log("Còn đủ máu.");
}
```

Ví dụ này in `Máu thấp.`. Các nhánh được kiểm tra từ trên xuống; chỉ một nhánh trong chuỗi `if – else if – else` được thực hiện.

Với trạng thái điều khiển, có thể kết hợp `bool`:

```csharp
bool isPaused = false;
bool isGameOver = false;

if (!isPaused && !isGameOver)
{
    // Tiếp tục xử lý gameplay.
}
```

Khi một điều kiện phải ngăn toàn bộ phần xử lý còn lại, dùng **guard clause** với `return`:

```csharp
private void Update()
{
    if (isGameOver)
    {
        return;
    }

    // Những thao tác trong frame chỉ chạy khi game chưa kết thúc.
}
```

Ở đây `isGameOver` là một field `bool` của lớp, đã được khai báo ở phần khác của script.

### 5.2. `switch` cho nhiều trạng thái

Khi một biến có nhiều giá trị rời rạc, `switch` có thể dễ đọc hơn chuỗi điều kiện dài. Ví dụ đặt kiểu `enum` và phương thức sau **bên trong lớp**:

```csharp
private enum RoundState
{
    Ready,
    Playing,
    Finished
}

private RoundState state = RoundState.Ready;

private void LogState()
{
    switch (state)
    {
        case RoundState.Ready:
            Debug.Log("Chuẩn bị.");
            break;
        case RoundState.Playing:
            Debug.Log("Đang chơi.");
            break;
        case RoundState.Finished:
            Debug.Log("Kết thúc.");
            break;
        default:
            Debug.LogWarning("Trạng thái chưa được xử lý.");
            break;
    }
}
```

`enum` thể hiện rõ các trạng thái hợp lệ và giảm nhầm lẫn do chuỗi ký tự nhập sai. Trong dạng `switch` này, `break` kết thúc một nhánh. `default` dùng khi không nhánh nào khớp. Để gọi thử phương thức, có thể thêm `LogState();` vào `Start()` của cùng lớp.

## 6. Vòng lặp: xử lý nhiều dữ liệu

Vòng lặp thích hợp khi cần duyệt mảng waypoint, kiểm tra một danh sách vật phẩm, cộng điểm của nhiều phần tử hoặc chuẩn bị một số lượng đối tượng hữu hạn. Trong Unity, cần đặc biệt chú ý thời gian thực thi: **một vòng lặp trong `Update()` vẫn thực hiện trọn vòng ngay trong frame hiện tại**, không tự trải đều qua nhiều frame.

### 6.1. `for` — khi cần chỉ số

```csharp
int[] coinValues = { 1, 5, 10 };
int total = 0;

for (int i = 0; i < coinValues.Length; i++)
{
    total += coinValues[i];
}

Debug.Log(total); // 16
```

Giải thích: bắt đầu ở `i = 0`; tiếp tục khi `i < coinValues.Length`; sau mỗi lượt tăng `i` thêm 1. Điều kiện `<` giúp không truy cập vượt độ dài mảng. `for` là lựa chọn tốt khi cần số thứ tự phần tử hoặc muốn chỉnh phần tử theo chỉ số.

### 6.2. `foreach` — khi chỉ cần từng phần tử

```csharp
int[] rewards = { 2, 4, 6 };
int totalReward = 0;

foreach (int reward in rewards)
{
    totalReward += reward;
}

Debug.Log(totalReward); // 12
```

`foreach` rõ nghĩa khi không cần chỉ số. Nó cũng có thể duyệt `List<T>`, nhưng không nên tự ý thêm/bớt phần tử của cùng `List<T>` ngay trong lúc đang `foreach` vì bộ duyệt có thể bị vô hiệu hóa.

### 6.3. `while` — khi số lượt phụ thuộc điều kiện

```csharp
int attempt = 0;
const int MaxAttempts = 3;

while (attempt < MaxAttempts)
{
    attempt++;
    Debug.Log($"Lần thử {attempt}");
}
```

Vòng lặp kết thúc sau ba lượt vì `attempt` thay đổi theo mỗi lượt. Khi dùng `while`, phải bảo đảm có một đường đi làm điều kiện trở thành `false` hoặc thoát bằng `break`.

**Không dùng `while` để chờ thời gian trôi trong `Update`**, ví dụ `while (Time.time < targetTime) { }`. Vòng lặp bận sẽ chiếm luồng chính, Unity không có cơ hội cập nhật frame hoặc thời gian như mong muốn, và Editor có thể treo. Để đếm thời gian, sử dụng `Time.deltaTime` trong `Update` hoặc coroutine/timer phù hợp.

### 6.4. `break` và `continue`

```csharp
int[] damages = { 4, 0, 8, -1, 20 };
int totalDamage = 0;

foreach (int damage in damages)
{
    if (damage < 0)
    {
        break; // Gặp giá trị đánh dấu kết thúc: dừng vòng lặp.
    }

    if (damage == 0)
    {
        continue; // Bỏ qua phần tử này.
    }

    totalDamage += damage;
}

Debug.Log(totalDamage); // 12
```

`break` thoát khỏi vòng lặp gần nhất; `continue` bỏ phần còn lại của **lượt hiện tại** và chuyển sang lượt kế tiếp. Hãy dùng chúng khi điều kiện dừng hoặc bỏ qua thực sự rõ ràng.

## 7. Hàm/phương thức: đặt tên cho hành vi

Trong C#, hàm được khai báo bên trong lớp thường được gọi là **phương thức** (method). Phương thức giúp gom một công việc có ý nghĩa, tránh chép lặp logic và giúp dễ kiểm tra.

Cấu trúc cơ bản:

```csharp
private int CalculateDamage(int baseDamage, float multiplier)
{
    if (baseDamage <= 0)
    {
        return 0;
    }

    float safeMultiplier = Mathf.Max(0f, multiplier);
    return Mathf.RoundToInt(baseDamage * safeMultiplier);
}
```

- `private`: mức truy cập, chỉ dùng được từ bên trong lớp này (trừ các cơ chế đặc biệt của runtime).
- `int` trước tên hàm: **kiểu trả về**.
- `CalculateDamage`: tên phương thức, nên gợi rõ việc nó thực hiện.
- `int baseDamage` và `float multiplier`: **tham số** kèm kiểu.
- `return`: kết thúc phương thức và trả về kết quả cho nơi gọi.
- `Mathf.Max` và `Mathf.RoundToInt`: hàm tiện ích của Unity để giới hạn và làm tròn số thực.

Có thể gọi trong một phương thức khác của cùng lớp:

```csharp
int damage = CalculateDamage(10, 1.5f);
Debug.Log(damage); // 15
```

Phương thức **`void`** thực hiện công việc mà không trả kết quả:

```csharp
private int score = 0;

private void AddScore(int amount)
{
    if (amount <= 0)
    {
        return; // Thoát sớm; không cần giá trị trả về.
    }

    score += amount;
    Debug.Log($"Điểm hiện tại: {score}");
}
```

Trong một phương thức khác có thể gọi `AddScore(10);`. Phương thức có thể là `public` nếu thực sự cần script khác gọi, nhưng không nên đưa toàn bộ field và method ra công khai chỉ vì muốn thấy chúng trên Inspector.

### 7.1. Phương thức do bạn gọi và phương thức do Unity gọi

| Phương thức | Ai/khi nào gọi | Ứng dụng |
| --- | --- | --- |
| `Awake()` | Unity gọi khi component được nạp/khởi tạo theo vòng đời của nó. | Khởi tạo tham chiếu nội bộ. |
| `Start()` | Unity gọi một lần trước `Update()` đầu tiên khi component được bật. | Thiết lập trạng thái ban đầu, kiểm tra cấu hình. |
| `Update()` | Unity gọi theo từng frame khi component đang hoạt động. | Đọc trạng thái, cập nhật chuyển động thường không dựa trên vật lý. |
| `FixedUpdate()` | Unity gọi theo bước thời gian vật lý cố định, có thể 0/nhiều lần giữa các frame. | Logic tương tác với hệ thống vật lý và Rigidbody. |
| `AddScore(int amount)` | Do mã của bạn gọi tại vị trí muốn cộng điểm. | Tái sử dụng nghiệp vụ tính điểm. |

Tên phương thức Unity phân biệt chữ hoa/chữ thường; viết `update()` thay cho `Update()` sẽ không tạo ra lời gọi vòng đời chuẩn. Không cần tự gọi `Update()`: Unity tự quản lý. Với GameObject sử dụng **Rigidbody** làm nguồn chuyển động vật lý, nên nghiên cứu cách thao tác lực/vận tốc/`MovePosition` trong vòng đời vật lý thay vì liên tục sửa `transform.position` trong `Update()`.

### 7.2. Tham số và giá trị trả về giúp gì?

Giả sử game có nhiều vật phẩm có điểm khác nhau. Viết một hàm `AddScore(int amount)` giúp cùng một logic kiểm tra hợp lệ và cập nhật điểm được dùng ở nhiều nơi. Hàm `CalculateDamage(int, float)` trả số damage để bộ phận khác quyết định trừ máu hay hiển thị UI.

Khi thiết kế hàm, hãy tự hỏi: **đầu vào là gì, kết quả là gì, và hàm có thay đổi trạng thái nào?** Hàm tính toán thuần túy dễ kiểm tra; phương thức làm thay đổi `Transform`, điểm số hoặc bật/tắt GameObject cần tên thể hiện hành động.

## 8. Thực hành hoàn chỉnh: di chuyển Cube qua nhiều waypoint

### 8.1. Yêu cầu

Tạo một GameObject tên **Mover** di chuyển lần lượt tới ba waypoint. Tốc độ nhập ở Inspector. Khi đến waypoint cuối, hệ thống ghi nhận số lượt; người học có thể chọn **lặp tuyến** hoặc **dừng lại**. Tình huống này sử dụng:

- `float` cho tốc độ, `Transform[]` cho danh sách đích;
- `int` cho chỉ số hiện tại và số lượt hoàn tất;
- `bool` cho lựa chọn lặp lại và trạng thái dừng;
- `for` để kiểm tra từng waypoint lúc bắt đầu;
- `if` để chuyển trạng thái khi tới đích;
- `Start`, `Update` và các phương thức tự viết để chia nhỏ hành vi.

Đây là ví dụ chuyển động **không dùng Rigidbody** nhằm tập trung vào cú pháp C# và `MonoBehaviour`. Nếu game dùng va chạm vật lý hoặc động lực học thật, cần thiết kế chuyển động theo hệ thống vật lý riêng.

### 8.2. Chuẩn bị scene trong Unity Editor

1. Tạo scene mới và lưu tên `Main.unity` dưới `Assets/Scenes`.
2. Trong **Hierarchy**, tạo **3D Object → Cube**, đổi tên thành `Mover`, đặt **Position = (-2, 0.5, 0)**.
3. Tạo ba **Create Empty GameObject** và đổi tên `PointA`, `PointB`, `PointC` với vị trí lần lượt **(0, 0.5, 0)**, **(4, 0.5, 0)** và **(4, 0.5, 4)**.
4. Đặt camera ở vị trí nhìn thấy các điểm, hoặc quan sát Mover trong cửa sổ **Scene**. Có thể bật gizmo/biểu tượng của các Empty GameObject để dễ nhận diện.
5. Trong `Assets/Scripts`, tạo script **`WaypointMover.cs`**.

### 8.3. Mã nguồn `WaypointMover.cs`

```csharp
using UnityEngine;

public class WaypointMover : MonoBehaviour
{
    [Header("Cau hinh di chuyen")]
    [SerializeField, Min(0f)] private float speed = 2f;
    [SerializeField] private Transform[] waypoints;
    [SerializeField] private bool repeatRoute = true;

    private int nextWaypointIndex = 0;
    private int completedRoutes = 0;
    private bool stopped = false;

    private void Start()
    {
        // Danh sách rỗng sẽ khiến việc đọc waypoints[0] bị lỗi.
        if (waypoints == null || waypoints.Length == 0)
        {
            Debug.LogError("Hay gan it nhat mot waypoint.", this);
            enabled = false;
            return;
        }

        // for: kiểm tra mọi phần tử trước khi Update sử dụng.
        for (int i = 0; i < waypoints.Length; i++)
        {
            if (waypoints[i] == null)
            {
                Debug.LogError(
                    $"Waypoint o chi so {i} chua duoc gan.", this
                );
                enabled = false;
                return;
            }
        }
    }

    private void Update()
    {
        if (stopped)
        {
            return;
        }

        Transform target = waypoints[nextWaypointIndex];
        float step = speed * Time.deltaTime;

        // Di chuyển tối đa 'step' đơn vị trong frame này.
        transform.position = Vector3.MoveTowards(
            transform.position,
            target.position,
            step
        );

        // Dùng một ngưỡng nhỏ để kiểm tra đã đến đích.
        if (Vector3.Distance(transform.position, target.position) <= 0.01f)
        {
            AdvanceWaypoint();
        }
    }

    private void AdvanceWaypoint()
    {
        nextWaypointIndex++;

        // Chưa duyệt hết mảng: Update tiếp tục hướng tới điểm kế.
        if (nextWaypointIndex < waypoints.Length)
        {
            return;
        }

        completedRoutes++;
        Debug.Log($"Da den waypoint cuoi lan {completedRoutes}.", this);

        // Đã qua điểm cuối của lượt duyệt danh sách.
        if (repeatRoute)
        {
            nextWaypointIndex = 0;
        }
        else
        {
            stopped = true;
        }
    }

    public void SetSpeed(float newSpeed)
    {
        speed = Mathf.Max(0f, newSpeed);
    }

    public int GetCompletedRoutes()
    {
        return completedRoutes;
    }
}
```

Ghi chú: chuỗi log trong code được viết không dấu để tránh rắc rối với cấu hình encoding của một số IDE; phần giải thích vẫn dùng tiếng Việt có dấu. File nên lưu bằng **UTF-8**.

### 8.4. Gắn script và chạy

1. Chọn `Mover`, thêm component **WaypointMover** (kéo script vào Inspector hoặc chọn **Add Component**).
2. Đặt `Speed = 2`, `Repeat Route = true`, `Waypoints Size = 3`.
3. Kéo `PointA`, `PointB`, `PointC` từ Hierarchy vào phần tử **Element 0, 1, 2** theo thứ tự.
4. Lưu scene rồi nhấn **Play**. Quan sát Cube di chuyển từ vị trí khởi đầu tới A → B → C → A…
5. Mở **Console**: mỗi khi đến C, script in số lượt đã tới waypoint cuối.
6. Tắt Play, bỏ chọn **Repeat Route**, chạy lại: Cube dừng ở C sau một lượt.
7. Thử để trống một phần tử trong mảng: `Start` phải báo lỗi ở Console và tắt component thay vì cố truy cập một `Transform` không tồn tại. Gán lại phần tử trước khi thử tiếp.

Với tốc độ 2 đơn vị/giây, Cube đi từ điểm đầu `(-2, 0.5, 0)` tới A mất khoảng 1 giây; từ A tới B khoảng 2 giây; từ B tới C khoảng 2 giây. Thời điểm quan sát có thể khác đôi chút do nhịp frame. Khi lặp, đoạn từ C về A cũng được di chuyển bằng `MoveTowards`, không dịch chuyển tức thì.

**Cách đếm lượt trong script:** `completedRoutes` tăng khi Mover **đến waypoint cuối (C)**. Đây là số lần hoàn tất việc duyệt danh sách A–B–C; nó không đợi Mover quay lại A mới tăng.

### 8.5. Đọc luồng xử lý trong code

```mermaid
flowchart TD
    A["Start: kiểm tra mảng waypoint"] --> B{"Mảng hợp lệ?"}
    B -- "Không" --> C["Ghi lỗi, tắt component"]
    B -- "Có" --> D["Update theo từng frame"]
    D --> E{"Đã dừng?"}
    E -- "Có" --> F["return"]
    E -- "Chưa" --> G["MoveTowards với speed × deltaTime"]
    G --> H{"Đã gần waypoint?"}
    H -- "Chưa" --> D
    H -- "Rồi" --> I["Tăng chỉ số"]
    I --> J{"Còn waypoint khác?"}
    J -- "Có" --> D
    J -- "Không" --> K["Tăng số lượt"]
    K --> L{"Repeat Route?"}
    L -- "Có" --> M["Đặt chỉ số về 0"]
    L -- "Không" --> N["Đánh dấu stopped"]
    M --> D
    N --> F
```

Sơ đồ mô tả **luồng logic qua nhiều lần Unity gọi `Update`**, không phải một vòng lặp C# chạy liên tục bên trong cùng frame. Mỗi lần `Update` chỉ di chuyển một bước dựa trên `Time.deltaTime` rồi trả quyền điều khiển về Unity.

### 8.6. Vì sao ví dụ dùng những cấu trúc này?

| Thành phần code | Kiến thức C# | Tác dụng trong Unity |
| --- | --- | --- |
| `float speed` | Kiểu dữ liệu số thực | Điều khiển tốc độ chuyển động. |
| `Transform[] waypoints` | Mảng tham chiếu | Cho phép cấu hình đường đi từ Inspector. |
| `bool repeatRoute` | Giá trị đúng/sai | Chọn lặp hay dừng sau waypoint cuối. |
| `for (int i = 0; ...)` | Vòng lặp có chỉ số | Kiểm tra từng phần tử đã được gán. |
| `if (stopped) return;` | Điều kiện và thoát sớm | Không thực hiện di chuyển sau khi dừng. |
| `AdvanceWaypoint()` | Phương thức tự viết | Chuyển đích và cập nhật lượt duyệt. |
| `SetSpeed(float newSpeed)` | Tham số và `void` | Cho script khác thay đổi tốc độ sau khi kiểm tra. |
| `GetCompletedRoutes()` | Phương thức trả `int` | Cho logic khác đọc số lượt đã hoàn tất. |
| `speed * Time.deltaTime` | Phép nhân, đơn vị thời gian | Di chuyển theo tốc độ tính bằng đơn vị/giây thay vì đơn vị/frame. |

## 9. Các lỗi C# hay gặp trong script Unity

| Triệu chứng | Lý do thường gặp | Hướng xử lý |
| --- | --- | --- |
| Console báo `CS1002: ; expected` | Thiếu dấu `;` ở câu lệnh. | Kiểm tra dòng được báo và các dòng ngay trước đó. |
| `The name '...' does not exist in the current context` | Sai tên biến hoặc biến nằm ngoài phạm vi. | Kiểm tra chữ hoa/thường, tên field, dấu `{ }` và phạm vi khai báo. |
| `Cannot implicitly convert type 'double' to 'float'` | Viết hằng `1.5` thay vì `1.5f` hoặc trả về sai kiểu. | Kiểm tra kiểu; thêm `f` khi phù hợp hoặc chuyển kiểu có chủ đích. |
| `NullReferenceException` | Truy cập đối tượng chưa gán hoặc đối tượng đã mất hiệu lực. | Kiểm tra field Inspector, gán tham chiếu và chặn bằng điều kiện phù hợp. |
| `IndexOutOfRangeException` | Chỉ số nhỏ hơn 0 hoặc lớn hơn/chạm độ dài mảng. | Duyệt từ 0 với `i < array.Length`; kiểm tra mảng không rỗng. |
| Cube không di chuyển | `speed = 0`, script/component tắt, thiếu waypoint hoặc chưa nhấn Play. | Kiểm tra Inspector, thứ tự mảng, Console và trạng thái component. |
| Script không hiện trong Add Component | Tên lớp khác tên file, không kế thừa `MonoBehaviour` hoặc project còn lỗi biên dịch. | Sửa lỗi Console, thống nhất tên `WaypointMover.cs` và lớp `WaypointMover`. |
| Editor bị treo khi Play | Vòng `while` không có điều kiện kết thúc hoặc công việc quá nặng trong một frame. | Đảm bảo biến điều khiển thay đổi; chuyển xử lý theo frame/coroutine hoặc chia nhỏ công việc. |
| Cập nhật cùng một lượng mỗi frame nhưng tốc độ khác nhau theo máy | Không nhân thời gian frame vào phép dịch chuyển. | Với chuyển động thường trong `Update`, dùng `speed * Time.deltaTime`. |
| Sửa giá trị mặc định trong code nhưng Inspector vẫn giữ giá trị cũ | Giá trị field đã serialize trong scene/prefab. | Kiểm tra và điều chỉnh field trong Inspector; tránh ghi đè asset ngoài ý muốn. |

**Khi sửa lỗi:** xem lỗi **đầu tiên** trong Console, mở file và dòng liên quan, sửa rồi chờ Unity biên dịch lại. Một dấu ngoặc hoặc một lỗi kiểu dữ liệu có thể kéo theo nhiều thông báo phía sau. Không cần nhấn Play liên tục khi còn compilation error.

## 10. Thực hành tự làm

Hãy thực hiện các yêu cầu sau trên `WaypointMover.cs`, rồi tự đối chiếu kết quả:

1. **Dừng ở C:** đặt `Repeat Route = false`. Dự đoán số lần thông báo hoàn tất trước khi Cube dừng ở waypoint cuối.
2. **Thay tốc độ:** đặt `Speed = 4`. Dự đoán thời gian di chuyển đoạn A → B (dài 4 đơn vị), so với khi `Speed = 2`.
3. **Giới hạn lượt:** thêm field `[SerializeField, Min(1)] private int maxRoutes = 2;`. Khi `Repeat Route = true`, cho phép hoàn thành tối đa hai lượt A–B–C rồi dừng.
4. **Bảo vệ dữ liệu:** để trống `Element 1` trong Inspector. Giải thích vì sao kiểm tra trong `Start` ngăn được lỗi khi `Update` truy cập danh sách.
5. **Đọc mã:** giải thích vì sao `for` phù hợp với kiểm tra mảng waypoint, còn `while` không nên dùng để di chuyển liên tục theo thời gian trong một frame.

### Gợi ý tự đối chiếu

- **Bài 1:** `completedRoutes` tăng lên 1 khi đến C, rồi `stopped = true`; sau đó không tăng thêm.
- **Bài 2:** với tốc độ 4 đơn vị/giây, đoạn dài 4 đơn vị mất khoảng **1 giây**, thay vì **2 giây** ở tốc độ 2, nếu không tạm dừng và không có yếu tố khác tác động.
- **Bài 3:** sau `completedRoutes++;`, thay nhánh cuối `AdvanceWaypoint()` thành:

  ```csharp
  if (repeatRoute && completedRoutes < maxRoutes)
  {
      nextWaypointIndex = 0;
  }
  else
  {
      stopped = true;
  }
  ```

  `maxRoutes` phải được khai báo trong lớp như yêu cầu và có giá trị từ 1 trở lên. Trường hợp người dùng bật chế độ lặp và đặt `maxRoutes = 2`, lần thứ hai đến C sẽ dừng.
- **Bài 4:** `for` phát hiện phần tử `null` và tắt component ngay trong `Start`, trước khi `Update` dùng nó làm `target`.
- **Bài 5:** `for` phù hợp khi cần biết **vị trí** của phần tử để ghi lỗi; việc di chuyển được chia theo mỗi lần Unity gọi `Update`, sử dụng `Time.deltaTime` để tính bước đi.

## 11. Ghi nhớ khi chuyển sang dự án thật

- Đặt **đúng kiểu** cho dữ liệu. Số lượng thường dùng `int`; tốc độ/thời gian thường dùng `float`; vị trí Unity 3D dùng `Vector3`; tham chiếu scene dùng `Transform` hoặc loại component thích hợp.
- Dùng **điều kiện** để bảo vệ tham chiếu, giới hạn trạng thái và chặn xử lý không hợp lệ.
- Dùng **vòng lặp** cho công việc có điểm dừng rõ ràng; tránh chạy vòng lặp nặng trên luồng chính mỗi frame.
- Chia logic thành **phương thức nhỏ** với tên rõ nghĩa, đầu vào và kết quả hợp lý.
- Phân biệt **cú pháp C#** với **vòng đời Unity**: bạn viết `if`, `for` và phương thức; Unity quyết định thời điểm gọi `Start`, `Update`, `FixedUpdate`.
- Kiểm tra kết quả trong **Inspector**, **Console**, **Scene/Game view** và trên **thiết bị đích** khi cần. Tốc độ di chuyển, thời gian frame, va chạm, hiệu năng và cách nhập liệu có thể khác giữa Editor và bản build.

**Kết quả của bài:** người học có thể đọc và viết script Unity cơ bản, lưu trạng thái bằng biến có kiểu, ra quyết định bằng điều kiện, duyệt dữ liệu có kiểm soát và tách hành vi thành phương thức. Đây là nền tảng để tiếp tục xây cơ chế tương tác, quản lý prefab/asset, dùng vật lý và tối ưu game ở các bài tiếp theo.
